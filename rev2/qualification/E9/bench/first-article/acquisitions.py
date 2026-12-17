"""Bind measured traveler rows to originals and catch retest replay.

Quality keeps the independently issued capture receipts. These checks can
detect reuse and contradictions, never authenticate a physical observation.
"""
import csv
import datetime
from decimal import Decimal, InvalidOperation
import hashlib
import json
import re

from strict_records import loads, unique


# First key is the acquisition bearing the row's instrument or custody ID.
# All keys in each tuple are required citations. A failed step requires new
# originals for each dynamic capture, including the typed primary.
SOURCES = {
    'I01': ('lot_review',),
    'I02': ('receiving','assembly'),
    'I03': ('continuity','assembly'),
    'I04': ('rails','branch_currents'),
    'I05': ('station','power_cycle'),
    'I06': ('qualification',),
    'I07': ('reviewer',),
    'A01': ('reset_and_bulk','scope_power','startup_uart'),
    'A02': ('first','cold_recovery'),
    'A03': ('retained','leakage','repeated_crank','pps'),
    'A04': ('interface_review','tdr_both_usb','scope_spi'),
    'A05': ('can_review','canalyzer'),
    'A06': ('issued_presentation','issued_display_wire','issued_bus_turns','issued_analyzer',
            'issued_camera','issued_recovery','issued_outages','display_runs','presentation','display_wire',
            'bus_turns','receiver','analyzer','camera','trace_binary','trace_wire','trace_oil'),
    'A07': ('loom','pressure','phase','reference'),
    'A08': ('interruption_review','power_cuts','restart_timeline'),
}

# These observations complement the originals when no quantitative decoder
# exists for the complete operation. Conclusions still belong to quality.
TOPICS = {
    'I01': 'allocation stack stencil funding split',
    'I02': 'markings orientation joints exposed_pads connectors probe_access',
    'I03': 'R122 R123 continuity isolation harness',
    'I04': 'input rails ripple reset interlocks C407',
    'I06': 'scope matrix deviations disposition',
    'I07': 'custody yield exceptions disposition',
    'A04': 'usb_both_orientations tdr host_only spi',
    'A05': 'peer passive_can1 can2 recovery filtering',
    'A08': 'mount write sync rollover ble loss',
}

# Ignore free labels, formatting, absolute trigger offsets and added columns.
# Only measured channels and relative timing establish a different trace.
SIGNALS = {
    'reset_and_bulk': 't_us sense reset_n worker detect sd io_seen write card_ready recording_ready '
                      'bleed_mA leak_mA residual_mA total_mA F1_lower_V D101_upper_V U121_lower_V ignition gate',
    'first': 'start_s end_s vin_min_V vin_max_V backup_min_V backup_max_V',
    'presentation': 't_us glyph_psi',
    'loom': 't_us board_V remote_V supply_mV return_mV load_mA board_sig_V remote_sig_V '
            'reference_psi temp_C signal_adc_V exc_adc_V logger_ratio indicated_psi',
    'branch_currents': 't_us main_A screen_A',
    'display_wire': 't_us pressure_Pa source_us validity quality',
    'bus_turns': 't_us start_us end_us resume_us',
    'receiver': 't_us pressure_Pa accepted validity quality age_us oil_gap_upper_us',
}
SIGNALS['retained'] = SIGNALS['first']
for name in ('presentation','bus_turns','display_wire'):
    SIGNALS['issued_'+name]=SIGNALS[name]


def check(condition, message):
    if not condition:
        raise ValueError(message)


def number(value):
    n = Decimal(str(value))
    check(n.is_finite(), 'nonfinite acquisition')
    return n


def canonical(value):
    """Stable numerical and textual values without floating point rounding."""
    if isinstance(value, dict):
        return {k:canonical(v) for k,v in value.items()}
    if isinstance(value, (list,tuple)):
        return [canonical(v) for v in value]
    if isinstance(value, str):
        value=' '.join(value.split()).casefold()
        try:
            value=Decimal(value)
        except InvalidOperation:
            return value
    if type(value) in (Decimal,int,float):
        n=number(value)
        if not n:
            return '0'
        sign,digits,power=n.as_tuple()
        text=''.join(map(str,digits))
        core=text.rstrip('0')
        return ('-' if sign else '')+core+'e'+str(power+len(text)-len(core))
    return value


def fingerprint(obj):
    raw=json.dumps(canonical(obj),sort_keys=True,separators=(',',':'),allow_nan=False)
    return hashlib.sha256(raw.encode()).digest()


def typed_capture(path, step, item, meta, row):
    obj=loads(path.read_bytes())
    why='observation record '+step
    fields={'step','lot','serial','acquisition_id','observations','result'}
    if step in ('I06','I07'):
        fields.update(('run_id','unit','recorder','captured_utc','evidence_sha256'))
    check(set(obj)==fields and
          obj['step']==step and obj['lot']==meta['lot'] and obj['serial']==meta['serial']
          and obj['acquisition_id']==item['acquisition_id'] and obj['result']==row['result'],why)
    fields=obj['observations']
    check(isinstance(fields,dict) and set(fields)==set(TOPICS[step].split()),why)
    for v in fields.values():
        check(isinstance(v,str) and v.strip() and not v.lstrip().startswith('<')
              and v.strip().casefold() not in ('pass','fail','n/a','pending','unknown'),why)


def validate(meta, rows, paths):
    ids=set()
    times={}
    for row in rows:
        step=row['test_id']
        if row['result'] not in ('PASS','FAIL'):
            continue
        key=SOURCES[step][0]
        token=row['acquisition_id']
        check(re.fullmatch('[a-f0-9]{32}',token) and int(token,16) and token not in ids
              and row['recorder'].strip() and not row['recorder'].lstrip().startswith('<'),
              'missing or duplicate acquisition identity '+step)
        ids.add(token)
        stamp=row['captured_utc']
        check(re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?Z',stamp),
              'capture UTC '+step)
        when=datetime.datetime.fromisoformat(stamp.replace('Z','+00:00'))
        day=datetime.date.fromisoformat(row['sign_date'] if step in ('I06','I07') and row['sign_date'] else meta['utc_date'])
        # A failed midnight acquisition retains its real stop timestamp.
        rollover=(meta.get('partial')=='FAIL' and step==meta.get('stop_step') and
                  when.date()==day+datetime.timedelta(days=1))
        check(when.date()==day or (step=='I01' and when.date()<=day) or rollover,'capture date '+step)
        times[step]=when
        # A stop can predate production of a complete waveform. Keep every
        # available file and the failure observation even in that case.
        if row['result']=='FAIL':
            continue
        cites=row['evidence'].split()
        check(set(SOURCES[step])<=set(cites) and len(cites)==len(set(cites)),
              'missing step evidence '+step)
        item=meta['artifacts'][key]
        check(item.get('acquisition_id')==token,'acquisition identity '+step)
        if step in TOPICS:
            typed_capture(paths[key],step,item,meta,row)
    observer=meta['artifacts'].get('presentation',{}).get('acquisition_id')
    if observer or any(row['test_id']=='A06' and row['result']=='PASS' for row in rows):
        check(isinstance(observer,str) and observer not in ids and re.fullmatch('[a-f0-9]{32}',observer) and int(observer,16),
              'duplicate or missing observer receipt')
    ids.update(a.get('acquisition_id') for a in meta['artifacts'].values() if a.get('acquisition_id'))
    return ids,times


def trace_keys(table, keys):
    """Project recognized rows in a table independent of the serialization."""
    if not table or not isinstance(table[0],dict):
        return set()
    heading={str(k).strip().casefold():k for k in table[0]}
    found=set()
    for fields in {SIGNALS[k] for k in keys & SIGNALS.keys()}:
        columns=fields.casefold().split()
        if not set(columns)<=heading.keys():
            continue
        try:
            samples=[tuple(number(r[heading[k]]) for k in columns) for r in table]
            if len(samples)<2:
                continue
            baseline=min(v[0] for v in samples)
            clocks={'t_us','start_us','end_us','resume_us','source_us','start_s','end_s'}
            data=sorted(fingerprint(tuple(v-baseline if k in clocks else v
                                          for k,v in zip(columns,row))).hex() for row in samples)
            found.add(fingerprint([fields,data]))
        except (KeyError,TypeError,ValueError,InvalidOperation):
            # A different projection can still contain valid evidence.
            continue
    if found:
        return found
    # Unknown instrument channel names. Preserve their field association,
    # even when the display order, quoting or delimiter changes.
    if (heading and len(heading)==len(table[0]) and
            all(isinstance(row,dict) and row.keys()==table[0].keys() and
                all(not isinstance(v,(dict,list)) for v in row.values()) for row in table)):
        names=sorted(heading)
        rows=sorted(fingerprint([row[heading[k]] for k in names]).hex() for row in table)
        found.add(fingerprint([names,rows]))
    return found


def json_keys(obj,keys):
    # Instruments can nest a channel table under arbitrary metadata.
    found=set()
    if isinstance(obj,dict):
        for k,item in obj.items():
            if k in ('observations','readings'):
                found.add(fingerprint(item))
            if isinstance(item,(dict,list)):
                found.update(json_keys(item,keys))
    elif isinstance(obj,list):
        found.update(trace_keys(obj,keys))
        if not found:
            for record in obj:
                if isinstance(record,(dict,list)):
                    found.update(json_keys(record,keys))
    return found


def measurements(path, keys):
    """Recognize old captures by content, including under unrelated keys.

    Binary originals have an independent exact byte check. Their decoded or
    human-observed companion supplies the typed, format-independent check.
    """
    with path.open('rb') as source:
        prefix=source.read(4096)
    encoding='utf-16' if prefix[:2] in (b'\xff\xfe',b'\xfe\xff') else 'utf-8-sig'
    if not prefix or (encoding!='utf-16' and b'\x00' in prefix):
        return set()
    try:
        first=prefix.decode(encoding,errors='replace').lstrip()
        if first.startswith(('{','[')):
            with path.open(encoding=encoding) as stream:
                obj=json.load(stream,parse_float=Decimal,object_pairs_hook=unique)
            return {fingerprint(obj)} | json_keys(obj,keys)
        with path.open(encoding=encoding,newline='') as stream:
            header=first.splitlines()[0]
            delimiter=max((',', '\t',';'),key=header.count)
            table=csv.DictReader(stream,strict=True,delimiter=delimiter)
            if len(table.fieldnames or [])>1:
                projected=trace_keys(list(table),keys)
                if projected:
                    return projected
            # Normalize text-only exports, including uncited originals.
            stream.seek(0)
            rows=csv.reader(stream,strict=True,delimiter=delimiter)
            data=sorted(fingerprint(r).hex() for r in rows if any(c.strip() for c in r))
            return {fingerprint(data)} if data else set()
    except (UnicodeError,csv.Error,InvalidOperation,StopIteration,ValueError,KeyError,IndexError):
        # Unrecognized native format. Exact byte checks still apply.
        return set()


def history(generations):
    """Validate every transition chronologically, including failed grandparents."""
    prior_ids=set()
    prior_hashes=set()
    prior_measurements=set()
    prior_times={}
    failed=set()
    keys={key for _,rows,_ in generations for r in rows if r['result']=='FAIL'
          for key in SOURCES[r['test_id']]}
    for i,(meta,rows,paths) in enumerate(reversed(generations)):
        ids,times=validate(meta,rows,paths)
        current={}
        def contents(key):
            if key not in current:
                current[key]=measurements(paths[key],keys)
            return current[key]
        for row in rows:
            step=row['test_id']
            if step not in failed or row['result']!='PASS':
                continue
            why='reused failed evidence '+step
            check(row['acquisition_id'] not in prior_ids and times[step]>prior_times[step],why)
            for key in SOURCES[step]:
                check(meta['artifacts'][key]['sha256'] not in prior_hashes,why)
                signatures=contents(key)
                if key in SIGNALS or key==SOURCES[step][0]:
                    check(signatures,'unrecognized retest acquisition '+step)
                check(not signatures.intersection(prior_measurements),why)
        prior_ids.update(ids)
        for step,when in times.items():
            prior_times[step]=max(when,prior_times.get(step,when))
        failed.update(r['test_id'] for r in rows if r['result']=='FAIL')
        if keys and i+1<len(generations):
            prior_hashes.update(a['sha256'] for a in meta['artifacts'].values())
            for key in paths:
                if key!='record.csv':
                    prior_measurements.update(contents(key))
