"""First-article SD isolation proof. Read only, with independent scope objects."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat

from rails import CUTS

TIMES=('core_ns clear_ns q_ns on_ns sel1_ns sel4_ns sel10_ns bus_open_ns '
       'last_pass_ns').split()
ANALOG=("logic_valid_ns arm_ns tap_abs_uv pwm_late_uv pwm_early_uv rail_err_uv "
        "diff_a_uv diff_b_uv diff_err_uv c810_ff ref_extra_ff ref_cap_err_ff "
        "tau_low_ns tau_high_ns tau_err_ns c811_ff mon_ff mon_err_ff "
        "input_mid_ff ref_mid_ff return_ff mid_err_ff").split()
MEASURE=(*TIMES,*ANALOG,*('od15_ns trigger_err_uv slew_floor_uv_us '
                 'start_ns edge_err_ns origin_err_ns skew_ns through_ns valid_to_ns '
                 'logic_min_uv logic_max_uv level_err_uv on_max_uv sel_max_uv '
                 'clear_low_uv u803_low_uv gpio_offset_ps gpio_err_ps tx_busy_ns lost slips '
                 'rearm credited open_before_q clk_open_high host_rises socket_extra socket_unresolved').split())
SPEEDS=(10000,20000)
SLOPE={'020':20000,'100':100000,'20225':202250,'250':250000,'plateau':250000,'pg':0}
STIMULI=tuple(SLOPE)
R812_NV=6780109980
REQUESTS=('held','release')
MATRIX=[(clk,stim,req) for clk in SPEEDS for stim in STIMULI for req in REQUESTS]
BIND='serial lot unit board_sha logger_sha design_sha256 instrument_record'.split()
MAX_JSON=8*1024*1024


def check(ok,why):
    if not ok:
        raise ValueError('interlock '+why)


def unique(pairs):
    d=dict(pairs)
    check(len(d)==len(pairs),'duplicate property')
    return d


def digest(v):
    return type(v) is str and re.fullmatch('[0-9a-f]{64}',v) and int(v,16)


def identify(meta,acquisition,phase):
    return dict({k:meta[k] for k in BIND},phase=phase,acquisition_id=acquisition,step='A08')


def vault(folder):
    path=Path(os.environ.get('GR86_A08_RAW',''))
    other=Path(os.environ.get('GR86_I05_CUSTODY','')).resolve()
    check(not path.is_relative_to(other) and not other.is_relative_to(path)
          and path.is_absolute() and path.is_dir() and path.resolve()==path
          and not path.is_relative_to(Path(__file__).resolve().parents[4])
          and not path.is_relative_to(folder) and not folder.is_relative_to(path),
          'independent waveform vault required')
    return path


def read(root,name,expect=None,binary=False):
    """Stream actual scope bytes on every verification, including replays."""
    path=root/name
    check(path.is_file() and not path.is_symlink(),'raw file missing or linked')
    data=bytearray()
    h=sha256()
    with path.open('rb') as fp:
        before=os.fstat(fp.fileno())
        check(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size>0,
              'empty or linked raw data')
        check(binary or before.st_size<=MAX_JSON,'oversize index')
        while block:=fp.read(1024*1024):
            h.update(block)
            if not binary:
                check(len(data)+len(block)<=MAX_JSON,'oversize index')
                data.extend(block)
        after=os.fstat(fp.fileno())
    key=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    check(key(before)==key(after)==key(path.stat(follow_symlinks=False)),'capture changed')
    if expect:
        check(h.hexdigest()==expect,'waveform digest' if binary else 'index digest')
    if not binary:
        return json.loads(data.decode('utf-8'),object_pairs_hook=unique)


def trial(event,mode,stimulus):
    check(type(event) is dict and event.keys()==set(MEASURE) and all(
        type(x) is int and abs(x)<=10**12 for x in event.values()),'event fields')
    d=event
    u=d['level_err_uv']
    check(u>0 and 3116050+u<d['logic_min_uv']<=d['logic_max_uv']<=3460000-u,
          'monitor supply')
    check(0<=d['clear_low_uv']<=800000-u and 0<=d['on_max_uv']<=350000-u and 0<=d['u803_low_uv']<=350000-u and
          0<=d['sel_max_uv']<=450000-u,'disable levels')
    edge,origin,skew=(d[k] for k in ('edge_err_ns','origin_err_ns','skew_ns'))
    check(min(edge,origin,skew)>0,'timing uncertainty')
    if stimulus=='pg':
        check(d['od15_ns']==d['trigger_err_uv']==d['slew_floor_uv_us']==0,'false PG voltage origin')
    else:
        slope=d['slew_floor_uv_us']
        check(0<slope<=SLOPE.get(stimulus,250000) and d['trigger_err_uv']>0
              and origin*slope>=1000*d['trigger_err_uv'],'trigger uncertainty')
        check(d['start_ns']+2*(edge+skew)<=d['od15_ns']<=d['through_ns']-2*(edge+skew),
              'comparator coverage')
    # The earliest threshold crossing can precede our recorded origin.
    # The last forwarded bit is a separate gate, even if an OFF pin is
    # already low. Card-internal busy time earns no completion credit.
    check(d['start_ns']+2*(edge+skew)+origin<=min([0]+[d[k] for k in TIMES]),
          'prehistory')
    end=max(d[k] for k in TIMES)
    limit=1300 if mode=='held' else 2200
    check(end+edge+origin+skew<=limit,'isolation deadline')
    check(end+2*(edge+skew)<d['valid_to_ns']<=d['through_ns']
          and d['through_ns']>=3000+edge+origin+skew,'nonpositive rail slack')
    # Raw scope times share one trigger. Oppose the uncertainty of
    # both the final opening and last observed sample. Clock ringing
    # or a host edge leaking through the disabled mux counts separately
    # from the last intentional transfer. Keep the early 3 us guard too.
    check(d['through_ns']-d['bus_open_ns']>=10000+2*(edge+skew),'short clock tail')
    check(d['clk_open_high'] in (0,1) and d['host_rises']>=0 and
          d['socket_extra']==d['socket_unresolved']==0,'late socket clock')
    # Permit isolation before the conservative low-voltage crossing.
    # A later transfer, even after allowing opposing metrology error,
    # contradicts the reported physical instant of bus isolation.
    check(d['last_pass_ns']<=d['bus_open_ns']+2*(edge+skew),
          'transfer after isolation')
    check(not any(d[k] for k in ('lost','slips','rearm','credited')) and
          0<=d['tx_busy_ns']<=d['through_ns']-origin-edge-skew,'capture loss, rearm or credit')
    off,e=d['gpio_offset_ps'],d['gpio_err_ps']
    check(e>0 and d['open_before_q'] in (0,1),'GPIO42 uncertainty')
    check(1000*(d['start_ns']-d['q_ns']+edge+skew)<=off-e and
          off+e<=1000*(d['through_ns']-d['q_ns']-edge-skew),'request trace span')
    if mode=='held':
        check(not d['open_before_q'] and
              off-e>1000*(end-d['q_ns']+2*(edge+skew)),'early request withdrawal')
    else:
        check(not d['open_before_q'] or off+e<0,'inconsistent open control')
    # First valid logic until the real arm, all times in ns on one clock.
    span=2*(edge+skew)
    check(d['start_ns']+edge+skew<=d['logic_valid_ns'] and
          d['logic_valid_ns']+20000000+span<=d['arm_ns'] and
          d['arm_ns']+span<=min([0]+[d[k] for k in TIMES]),'logic dwell')
    # Report magnitudes independently. The early and late PWM limits apply
    # in input-voltage units after removing the measured DC tap.
    rail=d['rail_err_uv']
    check(rail>0 and 0<=d['tap_abs_uv']<=8000-rail and
          0<=d['pwm_late_uv']<=40000-rail and 0<=d['pwm_early_uv']<=42000-rail,'rail distortion')
    err=d['diff_err_uv']
    check(err>0 and 0<=d['diff_a_uv']<=5000-err and 0<=d['diff_b_uv']<=5000-err,'comparator margins')
    ref=d['ref_cap_err_ff']
    check(ref>0 and 446500+ref<=d['c810_ff']<=493500-ref and
          5000+ref<=d['ref_extra_ff']<=25000-ref,'reference capacitance')
    t=d['tau_err_ns']
    check(t>0 and 3600+t<=d['tau_low_ns']<=d['tau_high_ns']<=4250-t,'reference pole')
    mon=d['mon_err_ff']
    check(mon>0 and 15680+mon<=d['c811_ff']<=16320-mon and
          max(16000+mon,d['c811_ff']+2*mon)<=d['mon_ff']<=25000-mon,'loaded input capacitance')
    mid=d['mid_err_ff']
    check(mid>0 and 0<=d['return_ff']<=1500-mid and
          all(300+mid<=d[k]<=1500-mid for k in ('input_mid_ff','ref_mid_ff')),'divider capacitance')
    return off,e


def measure(case):
    mode,stim=case['mode'],case['stimulus']
    check(case['trigger_nv']==(0 if stim=='pg' else R812_NV),'late trigger')
    rows=case['events']
    check(type(rows) is list and rows,'missing events')
    if mode=='held':
        check(len(rows)==1,'held event count')
        trial(rows[0],mode,stim)
    else:
        check(mode=='release' and len(rows)>=3,'missing release sweep')
        low,e=trial(rows[0],mode,stim)
        check(rows[0]['open_before_q']==1 and low+e<0,'fully open control')
        first,u=trial(rows[1],mode,stim)
        check(first+u<=-100000,'early sweep coverage')
        check(low+e<first-u,'open control overlaps sweep')
        prev=first
        for row in rows[2:]:
            val,v=trial(row,mode,stim)
            # Opposite uncertainty signs for both a skipped interval
            # and a duplicate / unresolved release setting.
            check(val-prev>u+v and val-prev+u+v<=5000,'phase gap or duplicate')
            prev,u=val,v
        check(prev-u>=100000,'late sweep coverage')


def bundle(root,identity,index,seen):
    check(digest(index),'index identity')
    doc=read(root,index+'.json',index)
    check(type(doc) is dict and doc.keys()=={'identity','cases'} and
          doc['identity']==identity,'unit or acquisition')
    cases=doc['cases']
    full=identity['phase']==CUTS[0]
    check(type(cases) is list and len(cases)==2+(len(MATRIX) if full else 0),
          'capture count')
    busy=set()
    clocks=set()
    for i,c in enumerate(cases):
        check(type(c) is dict and c.keys()=={'speed_khz','stimulus','mode','trigger_nv','raw_sha256','events'}
              and type(c['trigger_nv']) is int and type(c['speed_khz']) is int and c['speed_khz'] in SPEEDS,'scope fields')
        expected=MATRIX[i-2] if i>=2 else (cases[0]['speed_khz'],'actual',REQUESTS[i])
        check((c['speed_khz'],c['stimulus'],c['mode'])==expected,'case order')
        raw=c['raw_sha256']
        check(digest(raw) and raw not in seen,'missing or repeated waveform')
        seen.add(raw)
        measure(c)
        # Count only certain host-side rises fully inside the ten
        # microsecond interval from CLK opening. A natural abort may
        # stop the host. Each rate and request also needs a separate
        # high-CLK opening while the host continues at the tested rate.
        low,high=(99,101) if c['speed_khz']==10000 else (198,201)
        check(all(r['host_rises']<=high for r in c['events']),'host clock count')
        if i>=2 and any(r['clk_open_high']==1 and r['host_rises']>=low for r in c['events']):
            clocks.add((c['speed_khz'],c['mode']))
        if i>=2 and any(r['tx_busy_ns'] for r in c['events']):
            busy.add((c['speed_khz'],c['mode']))
        # A waveform has only one independent index and one case within
        # it. Rebinding a waveform also invalidates its earlier evidence.
        owner=read(root,raw+'.owner.json')
        check(type(owner) is dict and owner.keys()=={'index','slot'} and
              type(owner['slot']) is int and owner==dict(index=index,slot=i),'scope owner')
        read(root,raw+'.scope',raw,binary=True)
    if full:
        check(clocks=={(s,m)for s in SPEEDS for m in REQUESTS},'no high clock opening under drive')
        check(busy=={(s,m)for s in SPEEDS for m in REQUESTS},'no pending busy coverage')


def verify(meta,folder,rows):
    root=vault(folder.resolve())
    token=meta['artifacts']['interruption_review']['acquisition_id']
    seen=set()
    observed=[]
    for r in rows:
        cell=r.get('interlock_index')
        if r['t_us']=='0':
            observed.append(r['phase'])
            check(observed==CUTS[:len(observed)],'phase order')
            bundle(root,identify(meta,token,r['phase']),cell,seen)
        else:
            check(cell=='','misplaced acquisition')
    check(observed==CUTS and len(seen)==len(MATRIX)+2*len(CUTS),'phase coverage')
