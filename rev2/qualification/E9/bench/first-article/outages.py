"""Issued BOX interruption captures. Retain originals and replay every derived decision."""
import hashlib
import json
from pathlib import Path
import struct
import tempfile
import zipfile

from inspect_run import D, check, digest, loads, root
from rs485 import decode, pressure

MODES=('retained','power','traffic')
PHASES=('at_hello','after_hello')
CHANNELS=('scope','camera','analyzer','logger')
INVALID=('STALE','SENSOR FAULT','NO PRESSURE DATA','UNCALIBRATED')
KEY='issued_outages'


def bindings(plan,clock):
    """Print these before the run. Each instrument export must echo its own binding."""
    issued=plan['issued']
    check(plan['schema']=='GR86-BOX-2' and issued['role']=='issued' and
          issued['image_sha256']==digest(root/'checks/images/dash.ino.bin') and
          isinstance(clock,str) and clock.strip(),'outage image or clock')
    for mode in MODES:
        for phase in PHASES:
            setup=dict(schema='GR86-OUTAGE-1',identity=plan['identity'],mode=mode,case=phase,
                       clock=clock,role='issued',capture_id=issued['capture_id'],image_sha256=issued['image_sha256'])
            key=json.dumps(setup,sort_keys=True,separators=(',',':')).encode()
            yield mode+'-'+phase,dict(setup,cycle_id=hashlib.sha256(key).hexdigest()[:32])


def members():
    for mode in MODES:
        for phase in PHASES:
            for channel in CHANNELS:
                for ext in ('json','bin'):
                    yield f'{mode}-{phase}/{channel}.{ext}'


def pack(location,output):
    """Store native originals uncompressed. Never extract submitted paths."""
    check(location.is_dir() and not location.is_symlink(),'outage input directory')
    with zipfile.ZipFile(output,'x',compression=zipfile.ZIP_STORED) as z:
        for name in members():
            path=location/name
            check(not path.parent.is_symlink() and not path.is_symlink() and path.is_file()
                  and path.stat().st_size>0,'missing outage channel '+name)
            z.write(path,name)


def bundle(path):
    try:
        with zipfile.ZipFile(path) as z:
            check(sorted(z.namelist())==sorted(members()),'missing or repeated outage channel')
            for i in z.infolist():
                check(i.file_size>0 and i.compress_type==zipfile.ZIP_STORED and not i.flag_bits&1 and
                      (not i.filename.endswith('.json') or i.file_size<=16000000),'outage member format')
            for name in members():
                if not name.endswith('.json'):continue
                record=loads(z.read(name))
                with z.open(name[:-4]+'bin') as raw:
                    signature=hashlib.file_digest(raw,'sha256').hexdigest()
                check(record['raw_sha256']==signature,'outage original mismatch')
                yield name,record
    except (zipfile.BadZipFile,EOFError,RuntimeError,NotImplementedError) as error:
        raise ValueError('damaged outage archive') from error


def times(values):
    check(all(type(v) is int for v in values),'outage time must be integer us')
    return values


def rails(scope,mode,start,end,skew):
    """Continuous min/max envelopes and digital intervals on one trigger."""
    err=D(scope['voltage_error_v'])
    check(0<err<=D('.1'),'rail uncertainty')
    def spans(key,levels,volts=None):
        cursor=start
        states=[]
        edges=[]
        for row in scope[key]:
            a,b=times(row[:2])
            check(a==cursor and b-a>skew,'power or reset coverage '+key)
            if volts is None:
                _,_,level=row
                check(type(level) is int and level in (0,1),'unobserved reset or link')
            else:
                _,_,lo,hi=row
                lo,hi=D(lo),D(hi)
                check(-err<=lo<=hi and hi+err<=D(volts[1]),'voltage range '+key)
                if lo-err>=D(volts[0]):level=1
                elif hi+err<=D('.25'):level=0
                else:level=-1
            if not states or states[-1]!=level:
                states.append(level)
                edges.append(a)
            cursor=b
        check(cursor==end,'power or reset coverage '+key)
        # Explicit ramp intervals can bridge fully observed high/off states.
        # Never turn an indeterminate plateau alone into evidence of loss.
        if volts and (1,0,1) in levels and tuple(states) in (
                (1,-1,0,1),(1,0,-1,1),(1,-1,0,-1,1)):
            if key=='f1':
                # Cut starts at the first drop. Recovery starts at F1 good.
                return [edges[1],edges[-1]]
            return [edges[states.index(0)],edges[-1]]
        check(tuple(states) in levels,'ambiguous rail or reset history '+key)
        return edges[1:]
    on=((1,),)
    off=((1,0,1),)
    lost=mode=='power'
    reboot=mode!='traffic'
    f1=spans('f1',off if reboot else on,(12,16))
    j=spans('j705',off if lost else on+off if reboot else on,(7,16))
    rail=spans('box_3v3',off if lost else on,(3,'3.6'))
    cpu=spans('logger_reset_n',off if reboot else on)
    box=spans('box_reset_n',off if lost else on)
    link=spans('link_enabled',on if reboot else off)
    check(spans('manual_control',((0,),))==[],'manual control')
    cut,good=f1 or link
    if reboot:
        check(cut-skew<=cpu[0]<good-skew and good+skew<=cpu[1],'logger reset relative to F1')
    if j:
        check(cut-skew<=j[0]<good-skew and good-skew<=j[1],'J705 relative to F1')
    if lost:
        check(j[0]-skew<=rail[0]<good-skew and j[1]-skew<=rail[1] and
              j[0]-skew<=box[0]<good-skew and rail[1]-skew<=box[1],
              'BOX supply and reset order')
    return cut,good,cpu,box,rail,j


def handshake(p):
    check(p.direction=='logger' and p.kind==1 and not p.flags and len(p.payload)==16,
          'issued restart frames')
    boot,schema,rev,_=struct.unpack('<QIHH',p.payload)
    check(boot and (schema,rev)==(0x8601,1),'issued HELLO identity')
    return f'{boot:016X}'


def aligned(packet,origin,edge):
    check(0<packet.stamp<=packet.start+origin+edge and
          packet.start+origin-packet.stamp<=25000,'outage logger clock or stale wire packet')


def evidence(wire,log,case,previous,epochs,cut,good,cpu,box,start,end,skew,edge):
    """Decode selected wire events, verify their order against the complete gap trace."""
    def packet(key):
        p=decode(wire[key],edge,external=True)
        check(p.direction=='logger' and start<=p.start<p.end<=end,'outage wire coverage')
        return p
    prior,old,hello,sample=map(packet,('previous_hello','old_sample','hello','sample'))
    check(prior.end<=cut and old.end+edge<cut and
          (abs(cut-prior.end)<=skew if case=='at_hello' else edge<cut-prior.end<1800000-edge),
          'issued reset timing')
    check(old.kind==sample.kind==3 and (old.end+edge<=prior.start or prior.end+edge<=old.start),
          'outage sample order')
    check(handshake(prior)==previous==log['previous_boot'],'outage prior boot')
    epoch,origin=times((log['previous_epoch_us'],log['logger_epoch_us']))
    check(epochs[previous]==epoch,'outage changed clock origin')
    for p in (old,prior):aligned(p,epoch,edge)
    check((old.stamp<prior.stamp)==(old.end<prior.start) and old.stamp!=prior.stamp,'outage pre-cut clock')
    before,after=(old,prior) if old.end<prior.start else (prior,old)
    check(0<(after.seq-before.seq)%2**32<2**31,'outage pre-cut sequence')
    # Quiet means no traffic at the BOX connector, including undecodable edges.
    a,b=times(wire['silent_us'])
    check(a<=cut+skew and a>=after.end-edge and b>=good-skew and
          b<=min(hello.start,sample.start)+edge and type(wire['gap_edges']) is int and wire['gap_edges']==0,'outage silence or crossed traffic')
    boot=handshake(hello)
    check(boot==log['logger_boot'] and min(hello.start,sample.start)>good+edge,
          'outage return or boot')
    if cpu:
        check(boot not in epochs and good+skew<=-origin and cpu[1]-skew<=-origin and
              hello.start>max(cpu[1],box[1] if box else good)+edge and hello.end+edge<sample.start,
              'issued reboot identity or reset')
        epochs[boot]=origin
    else:
        check(boot==previous and origin==epoch,'traffic interruption requires same boot')
        first=min((sample,hello),key=lambda p:p.start)
        check(first.stamp>after.stamp and 0<(first.seq-after.seq)%2**32<2**31,
              'traffic replayed pre-cut frame')
        if first is sample:
            check(sample.end-prior.end+edge<=1800000,'traffic sample before valid HELLO')
    for p in (hello,sample):aligned(p,origin,edge)
    first,last=sorted((hello,sample),key=lambda p:p.start)
    check(first.end+edge<last.start and first.stamp<last.stamp and
          0<(last.seq-first.seq)%2**32<2**31,'outage return order')
    _,old_pa,age,old_upper=pressure(old)
    _,new_pa,fresh,new_upper=pressure(sample)
    old_source,source=times((log['old_source_us'],log['source_us']))
    check(old_source+skew<old.start and abs(old_source+epoch-(old.stamp-age))<=skew and
          good+skew<source and source+skew<sample.start and
          abs(source+origin-(sample.stamp-fresh))<=skew and
          max(old_upper,new_upper)<=106000,'issued recovery source or replay')
    changes=log['clean']
    conversions=[]
    native_times=[]
    for tick,native,flags in changes:
        times((tick,native,flags))
        check(flags==0 and native>0 and abs(native-(tick+origin))<=skew,
              'issued recovery source or conversions')
        conversions.append(tick)
        native_times.append(native)
    check(len(conversions)==(3 if cpu else 1) and
          conversions[0]>max(-origin,good)+skew and
          all(b-a>skew for a,b in zip(conversions,conversions[1:])) and
          all(b>a for a,b in zip(native_times,native_times[1:])) and
          abs(native_times[-1]-(sample.stamp-fresh))<=skew and conversions[-1]==source,'issued recovery source or conversions')
    old_glyph,new_glyph=(f'{v/6894.757:.1f}' for v in (old_pa,new_pa))
    check(old_glyph!=new_glyph,'use distinct pressures across the gap')
    return prior,old,hello,sample,boot,old_source,source,old_glyph,new_glyph,conversions


def optics(frames,edges,signals,window,skew,edge):
    cut,good,cpu,box,rail,j=edges
    prior,old,hello,sample,boot,old_source,source,old_glyph,new_glyph,conversions=signals
    start,end=window
    last=invalid=fresh=dark=reason=None
    prev=index=None
    visible=0
    any_visible=False
    for frame,t,glyph,low in frames:
        times((frame,t))
        check(frame>=0 and start<=t<=end and (prev is None or
              (frame==index+1 and skew<t-prev and t-prev+skew<=5000)),
              'camera gap, order or uncertainty')
        check(low is False,'old LOW or missing advisory observation')
        if prev is None:
            check(old.end+edge<=t<cut-skew and glyph==old_glyph,'missing pre-cut optical pressure')
        index,prev=frame,t
        if glyph==old_glyph:
            check(not invalid and t-old_source+skew<=250000,'issued stale display or redisplay')
            last=t
        elif glyph==new_glyph:
            check(invalid and sample.end+edge<=t and t-source+skew<=250000,
                  'issued automatic display rejoin or stale sample')
            if fresh is None:fresh=t
            visible+=1
        else:
            check(glyph in INVALID or glyph=='DARK' or t<sample.end+edge,
                  'issued automatic display rejoin glyph')
            check(last is not None and not fresh and (glyph in INVALID or glyph=='DARK'),
                  'ambiguous or substituted camera glyph')
            if glyph=='DARK':
                check(box and rail and j,'powered darkness')
                if dark is None:
                    check(max(j[0],rail[0],box[0])+skew<=t<min(j[1],rail[1],box[1])-skew,
                          'darkness without confirmed power loss')
                    dark=t
                else:
                    check(not any_visible,'darkness after powered startup')
                any_visible=False
            elif box:
                if dark is not None:
                    check(t>=max(rail[1],box[1])+skew,'illuminated while BOX off')
                    any_visible=True
                else:
                    check(t<max(rail[0],box[0])+skew,'illuminated while BOX off')
            if glyph!='DARK':
                # A valid number aging in silence cannot turn into a new
                # sensor or calibration fault. A reset can clear all data.
                check(glyph=='STALE' or (box and dark is not None and glyph=='NO PRESSURE DATA'),
                      'unexpected outage message')
            if invalid is None:
                check(cut+skew<t<good-skew and t-old_source+skew<=250000,
                      'issued stale display or missing expiry')
                invalid,reason=t,glyph
    check(last is not None and invalid and fresh and visible>=2 and prev-fresh>=32000+skew and
          (not box or dark is not None and dark-old_source+skew<=250000),
          'issued stale display or missing expiry')
    check(fresh-(hello.end if cpu else good)+edge<=1800000 and
          (not box or fresh>box[1]+skew),'issued automatic display rejoin')
    return dict(last_live_us=last,expired_us=invalid,expired_glyph=reason,dark_us=dark,
                fresh_visible_us=fresh,glyph_psi=new_glyph,expiry_upper_us=float(invalid-old_source+skew),
                previous_hello_us=int(prior.end),old_source_us=old_source,cut_us=cut,good_us=good,
                clean_us=conversions,source_us=source,first_data_us=int(sample.end),hello_us=int(hello.end),
                boot=boot,automatic=True)


def derive(plan,path,meta):
    """Derive optical and return times from six original, nonoverlapping captures."""
    issued=plan['issued']
    common=D(issued['time_error_us'])
    bus=D(issued['bus_edge_error_us'])
    check(0<common<=bus<=1000,'issued timing uncertainty')
    skew,edge=2*common,2*bus
    previous=issued['logger_boot']
    epochs={previous:issued['display_epoch_us']}
    latest=issued['window_us'][1]
    cycles=[]
    originals=set()
    by_name=dict(bundle(path))
    for label,setup in bindings(plan,meta['channels']['analyzer']):
        channels={}
        bounds=set()
        hashes={}
        for key in CHANNELS:
            record=by_name[f'{label}/{key}.json']
            check(record['binding']==setup and record['channel']==key and
                  type(record['lost']) is int and record['lost']==0,'outage binding or loss')
            check(0<D(record['error_us'])<=(bus if key=='analyzer' else common),
                  'outage uncertainty')
            bounds.add(tuple(times(record['window_us'])))
            h=record['raw_sha256']
            check(h not in originals,'substituted outage original')
            originals.add(h)
            hashes[key]=h
            channels[key]=record['data']
        check(len(bounds)==1,'outage clock windows')
        start,end=bounds.pop()
        check(latest+edge<start<end-edge,'crossed outage timeline')
        latest=end
        power=channels['scope']
        check(power['automatic'] is True,'issued recovery identity or manual restart')
        mode,phase=setup['mode'],setup['case']
        edges=rails(power,mode,start,end,skew)
        cut,good,cpu,box,rail,j=edges
        signals=evidence(channels['analyzer'],channels['logger'],phase,previous,epochs,
                         cut,good,cpu,box,start,end,skew,edge)
        entry=optics(channels['camera']['frames'],edges,signals,(start,end),skew,edge)
        entry.update(mode=mode,case=phase,cycle_id=setup['cycle_id'],capture_id=issued['capture_id'],
                     window_us=[start,end],previous_boot=previous,logger_reset_n_us=cpu,box_reset_n_us=box,
                     j705_edges_us=j,box_rail_edges_us=rail,originals=hashes)
        previous=entry['boot']
        cycles.append(entry)
    return dict(schema='GR86-RETURN-2',archive_sha256=digest(path),cycles=cycles)


def verify(plan,paths,meta):
    result=derive(plan,paths[KEY],meta)
    originals={v for r in result['cycles'] for v in r['originals'].values()}
    check(not any(meta['artifacts'].get(k,{}).get('sha256') in originals for k in
                  ('camera','issued_camera','analyzer','issued_analyzer','trace_wire','trace_binary')),
          'substituted outage or healthy original')
    submitted=loads(paths['issued_recovery'].read_bytes())
    check(json.dumps(submitted,sort_keys=True)==json.dumps(result,sort_keys=True),
          'outage summary differs from originals')
    cycles=result['cycles']
    scope=plan['issued']
    times_us=[r['fresh_visible_us']-r['good_us']+2*D(scope['time_error_us']) for r in cycles]
    check(max(times_us)==D(meta['measured_bounds']['display_recovery_s'])*1000000,
          'issued display recovery time')
    return dict(recovery_upper_us=list(map(float,times_us)),outages=cycles)


def export(plan,folder,source,meta):
    """Write only after validation. A failed run keeps the original instrument files."""
    final,report=folder/KEY,folder/'issued_recovery'
    check(not final.exists() and not report.exists(),'previous outage capture exists')
    with tempfile.TemporaryDirectory(dir=folder) as directory:
        archive=Path(directory)/KEY
        pack(source,archive)
        result=derive(plan,archive,meta)
        archive.rename(final)
    with report.open('x') as f:
        json.dump(result,f,indent=2)
        f.write('\n')
    return result


def history(generations):
    """A fresh A06 cannot repackage a native observation from any earlier run."""
    previous=set()
    receipts=set()
    for _,rows,paths in reversed(generations):
        if KEY not in paths:continue
        row=next(r for r in rows if r['test_id']=='A06')
        uid=row['acquisition_id']
        # Keep failed or partial originals, even if the interrupted export
        # contains no decoded companion. Never require a passing failed run.
        raw=set()
        try:
            with zipfile.ZipFile(paths[KEY]) as z:
                for f in z.infolist():
                    if f.filename.endswith('.bin') and f.compress_type==zipfile.ZIP_STORED:
                        with z.open(f) as stream:raw.add(hashlib.file_digest(stream,'sha256').hexdigest())
        except (zipfile.BadZipFile,RuntimeError,EOFError,NotImplementedError):
            check(row['result']!='PASS','damaged outage archive')
        if row['result']=='PASS' and uid not in receipts:
            check(not previous.intersection(raw),'A06 reused outage original')
        previous.update(raw)
        receipts.add(uid)
