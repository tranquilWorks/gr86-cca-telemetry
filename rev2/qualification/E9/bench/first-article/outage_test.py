"""Disposable instrument exports and faults for the issued BOX. Never physical evidence."""
import copy
import hashlib
import io
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import zipfile

from inspect_run import loads
from link_test import packet
import outages


def frame(start,kind,seq,epoch,boot=None,value=None,age=5000):
    if kind==1:
        payload=struct.pack('<QIHH',boot,0x8601,1,31)
    else:
        payload=struct.pack('<HH',4,0)+b''.join(struct.pack('<HBBiI',k,1,0,value,age) for k in (2,9,27,31))
    raw=packet(kind,0,seq&0xffffffff,start+epoch,payload)
    return dict(t_us=str(start+len(raw)*40),start_us=str(start),direction='logger',
                byte_count=str(len(raw)),frame_hex=raw.hex())


def photos(base,powered,expiry,fresh):
    # Exact externally observed first invalid and first fresh frame.
    frames=[]
    def run(a,b,text):
        count=(b-a+3999)//4000
        for i in range(count):
            frames.append([len(frames),base+a+(b-a)*i//count,text,False])
    run(70000,expiry,'20.0')
    if not powered:
        run(expiry,1500000,'DARK')
        run(1500000,fresh,'NO PRESSURE DATA')
    else:
        run(expiry,fresh,'STALE')
    run(fresh,fresh+40000,'30.0')
    return dict(frames=frames)


def synthetic(plan,meta):
    """Six windows on one clock. Power and traffic cuts have independent signals."""
    data={}
    scope=plan['issued']
    previous=int(scope['logger_boot'],16)
    old_epoch=scope['display_epoch_us']
    for n,(label,setup) in enumerate(outages.bindings(plan,meta['channels']['analyzer'])):
        power=setup['mode']=='power'
        reboot=setup['mode']!='traffic'
        t=63000000+n*6000000
        start,end=t-1000000,t+4100000
        boot=50+n if reboot else previous
        epoch=-t-2000000 if reboot else old_epoch
        good=1000000
        def spans(on,down=None,up=None,off=(0,)):
            if down is None:return [[start,end,*on]]
            return [[start,t+down,*on],[t+down,t+up,*off],[t+up,end,*on]]
        def supply(on,dip,down,up):
            return spans(on,down if dip else None,up,(0,.02))
        power_data=dict(automatic=True,voltage_error_v=.02,
            f1=supply((12.1,12.5),reboot,100000,good),
            j705=supply((10.9,12.3),reboot,115000,1100000),
            box_3v3=supply((3.28,3.34),power,150000,1200000),
            logger_reset_n=spans((1,),130000 if reboot else None,1900000),
            box_reset_n=spans((1,),140000 if power else None,1300000),
            link_enabled=spans((1,),None if reboot else 100000,good),
            manual_control=spans((0,)))
        prior=t+(100000 if n%2==0 else 43000)
        src=t+(3950000 if reboot else 1150000)
        first=t+(2900000 if reboot else 1100000)
        seq=4000+n*100
        wire=dict(previous_hello=frame(prior-1680,1,seq+1-n%2,old_epoch,previous),
                  old_sample=frame(t+55000,3,seq+n%2,old_epoch,value=137895),
                  hello=frame(first-1680,1,1 if reboot else seq+20,epoch,boot),
                  sample=frame(src+5000,3,2 if reboot else seq+21,epoch,value=206843),
                  silent_us=[t+100000,t+good],gap_edges=0)
        logger=dict(previous_epoch_us=old_epoch,logger_epoch_us=epoch,
                    previous_boot=f'{previous:016X}',logger_boot=f'{boot:016X}',
                    old_source_us=t+50000,source_us=src,
                    clean=[[v,v+epoch,0] for v in range(src-(20000 if reboot else 0),src+1,10000)])
        camera=photos(t,not power,180000 if power else 185000,src-t+49992)
        for k,obj in [('scope',power_data),('camera',camera),('analyzer',wire),('logger',logger)]:
            prefix=label+'/'+k
            raw=f'Disposable native {prefix} {setup["cycle_id"]}'.encode()
            data[prefix+'.bin']=raw
            data[prefix+'.json']=dict(channel=k,binding=copy.deepcopy(setup),lost=0,
                    window_us=[start,end],error_us=14 if k=='analyzer' else 4,
                    raw_sha256=hashlib.sha256(raw).hexdigest(),data=obj)
        previous,old_epoch=boot,epoch
    return data


def serialize(obj):
    return obj if isinstance(obj,bytes) else json.dumps(obj,separators=(',',':')).encode()


def archive(data):
    b=io.BytesIO()
    with zipfile.ZipFile(b,'w') as z:
        for k in outages.members():
            z.writestr(zipfile.ZipInfo(k),serialize(data[k]))
    return b.getvalue()


def exports(plan,meta,data=None,derive=True):
    raw=archive(data if data is not None else synthetic(plan,meta))
    changes={outages.KEY:raw}
    if derive:
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'raw'
            p.write_bytes(raw)
            changes['issued_recovery']=outages.derive(plan,p,meta)
    return changes


def modify_case(trial,n,operation,valid=False):
    plan=trial.doc('display_runs')
    files=synthetic(plan,trial.run)
    name=list(dict(outages.bindings(plan,trial.run['channels']['analyzer'])))[n]
    obj={k:files[f'{name}/{k}.json'] for k in outages.CHANNELS}
    t=obj['scope']['window_us'][0]+1000000
    operation(obj,t)
    return exports(plan,trial.run,files,valid)


def legacy(trial,field,value=None):
    def change(obj,t):
        item=obj['camera']['data']
        if field=='expired_us':
            item.update(photos(t,True,value,3999992))
        elif field=='clean_early':
            obj['logger']['data']['clean'][0][0]=t+1500000
        elif field=='clean_missing':
            obj['logger']['data']['clean'].pop()
        elif field=='automatic':obj['scope']['data']['automatic']=value
        elif field=='last_live_us':
            item.update(photos(t,True,value+4000,3999992))
        elif field=='glyph_psi':
            for f in item['frames']:
                if f[2]=='30.0':f[2]=value
        else:raise AssertionError(field)
    return modify_case(trial,int(field=='clean_missing'),change,field=='expired_us' and value==299992)


def cli_recovery(d,draft,plan,cli):
    source=d/'originals'
    for name,record in synthetic(plan,draft).items():
        p=source/name
        p.parent.mkdir(exist_ok=True,parents=True)
        p.write_bytes(serialize(record))
    for name in (outages.KEY,'issued_recovery'):(d/name).unlink()
    restored=loads(cli('recovery',source))
    assert len(restored['cycles'])==6 and restored==loads((d/'issued_recovery').read_bytes())


def checks(trial,extra):
    from box_test import bind
    def check(label,why,updates):
        plan=trial.doc('display_runs')
        bind(plan,updates,trial.folder)
        trial('BOX '+label,why,updates,prefix='E911',renew=True)
    def run(n,label,why,operation):
        check(label,why,modify_case(trial,n,operation,not why))
    def alter(n,label,why,channel,field,value):
        run(n,label,why,lambda r,t:r[channel]['data'].update({field:value}))
    def amber(r,t):
        frames=r['camera']['data']['frames']
        return next(f for f in frames if f[2] in outages.INVALID or f[2]=='DARK')
    def first_dark(r,t):
        amber(r,t)[2]='DARK'
    def gap(r,t):
        frames=r['camera']['data']['frames']
        pos=frames.index(amber(r,t))
        frames.pop(pos)
        for f in frames[pos:]:f[0]-=1
    def same(r,t):
        src=r['logger']['data']
        src['logger_boot']=src['previous_boot']
        w=r['analyzer']['data']
        w['hello']=frame(int(w['hello']['start_us']),1,1,src['logger_epoch_us'],int(src['previous_boot'],16))
    if not extra:
        here=Path(__file__).parent
        report=json.loads(subprocess.check_output([sys.executable,here/'inspect_run.py',trial.folder]))
        assert not report['automatic_release'] and report['status']=='MANUAL REVIEW REQUIRED'
        result=report['results']['display']['issued']
        details=result['outages']
        assert [(r['mode'],r['case']) for r in details]==[(m,p) for m in outages.MODES for p in outages.PHASES]
        for r,interval in zip(details,result['recovery_upper_us'],strict=True):
            assert bool(r['dark_us'])==(r['mode']=='power')
            assert (r['previous_boot']==r['boot'])==(r['mode']=='traffic')
            assert r['expiry_upper_us']<=250000
            print('E911 | BOX',r['mode'],r['case'],'| REVIEW |',int(r['expiry_upper_us']),'us expiry',
                  int(interval),'us recovery | manual only')
        run(0,'retained screen black','powered darkness',first_dark)
        run(1,'retained logger reused boot','reboot identity',same)
        run(2,'power camera coverage gap','camera gap',gap)
        run(3,'power stale numeric redisplay','stale display',lambda r,t:
            next(f for f in r['camera']['data']['frames'] if f[2]=='NO PRESSURE DATA').__setitem__(2,'20.0'))
        run(4,'traffic powered black','powered darkness',first_dark)
        alter(5,'traffic manual rejoin','manual restart','scope','automatic',False)
        run(5,'traffic pre-cut source','recovery source',lambda r,t:r['logger']['data'].update(source_us=t+50000))
        run(5,'traffic boot changed','return or boot',lambda r,t:r['logger']['data'].update(logger_boot='0000000000000003'))
        run(2,'power retained voltage','ambiguous rail',lambda r,t:r['scope']['data']['j705'][1].__setitem__(slice(2,None),[10,11]))
        run(1,'crossed raw cycle','outage binding',lambda r,t:r['camera']['binding'].update(case='at_hello'))
        run(3,'different BOX image','outage binding',lambda r,t:r['scope']['binding'].update(image_sha256='c'*64))
        run(1,'missing camera original','outage original',lambda r,t:r['camera'].update(raw_sha256='a'*64))
        run(4,'disputed clock','outage clock windows',lambda r,t:r['logger']['window_us'].__setitem__(0,t))
        summary=trial.doc('issued_recovery')
        summary['cycles'][2]['expired_glyph']='DARK'
        summary['cycles'][2]['expired_us']-=4
        check('replacement DARK summary','outage summary',dict(issued_recovery=summary))
        check('absent originals','damaged outage archive',dict(issued_outages=b'no observations'))
        return
    def ramps(r,t):
        for key in ('f1','j705','box_3v3'):
            high,off,back=r['scope']['data'][key]
            a,b=off[:2]
            off[:2]=[a+1000,b-1000]
            r['scope']['data'][key]=[high,[a,a+1000,0,high[3]],off,[b-1000,b,0,back[3]],back]
    run(2,'measured rail ramps','',ramps)
    # Use raw observations at the power and traffic expiry limits.
    for n in (2,5):
        for expiry,why in ((299992,''),(299993,'stale display')):
            def change(r,t):
                r['camera']['data'].update(photos(t,n==5,expiry,1199992 if n==5 else 3999992))
            run(n,f'{["power","traffic"][n==5]} corrected expiry {expiry-50000+8}',why,change)
    for delta,why in ((0,''),(1,'camera gap')):
        def move(r,t):
            f=r['camera']['data']['frames']
            pos=f.index(amber(r,t))
            f[pos-1][1]=f[pos][1]-4992-delta
        run(3,f'camera gap including edges {5000+delta}',why,move)
    run(3,'black before measured collapse','darkness without confirmed',lambda r,t:
        r['camera']['data'].update(photos(t,False,145000,3999992)))
    run(1,'retained voltage indeterminate','ambiguous rail',lambda r,t:
        r['scope']['data']['box_3v3'][0].__setitem__(2,3.01))
    run(0,'indeterminate after HELLO','issued reset timing',lambda r,t:
        r['analyzer']['data']['previous_hello'].update(frame(t+100000-1680-18,1,4001,2000000,42)))
    run(5,'gap contains traffic','silence',lambda r,t:r['analyzer']['data'].update(gap_edges=1))
    run(4,'same boot clock shifted','same boot',lambda r,t:
        r['logger']['data'].update(logger_epoch_us=r['logger']['data']['logger_epoch_us']+10))
    run(2,'unclean third conversion','recovery source',lambda r,t:r['logger']['data']['clean'][2].__setitem__(2,2))
    run(2,'display reset never released','reset coverage',lambda r,t:r['scope']['data']['box_reset_n'].pop())
    run(3,'LOW on a blank frame','old LOW',lambda r,t:amber(r,t).__setitem__(3,True))
    run(0,'lost raw event','outage binding',lambda r,t:r['analyzer'].update(lost=1))
    run(0,'crossed run identity','outage binding',lambda r,t:r['camera']['binding']['identity'].update(run_id='OLD'))
    def earlier(r,t):
        # Same boot and recent HELLO permit an immediate fresh sample.
        wire=r['analyzer']['data']
        epoch=r['logger']['data']['logger_epoch_us']
        boot=int(r['logger']['data']['logger_boot'],16)
        wire['hello']=frame(t+1170000,1,4422,epoch,boot)
    run(4,'traffic sample before next same-boot HELLO','',earlier)
    def late_hello(r,t):
        log=r['logger']['data']
        r['analyzer']['data']['previous_hello']=frame(
            t+100000-1680+1,1,4001,log['previous_epoch_us'],int(log['previous_boot'],16))
    run(0,'HELLO ends 1 us after cut','issued reset timing',late_hello)
    def inverted(r,t):
        a,b,_=r['logger']['data']['clean']
        b[0],b[1]=a[0]+9,a[1]+1
        a[1]+=8
    run(1,'native conversion order reversed within alignment error','recovery source',inverted)
    for i,text in ((0,'UNCALIBRATED'),(5,'NO PRESSURE DATA'),(4,'SENSOR FAULT')):
        run(i,'powered silence became '+text,'unexpected outage message',
            lambda r,t:amber(r,t).__setitem__(2,text))
    summary=trial.doc('issued_recovery')
    summary['cycles'][-1]['automatic']=1
    check('typed automatic flag replaced with number','outage summary',dict(issued_recovery=summary))
