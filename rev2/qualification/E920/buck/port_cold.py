"""Low-loss U501 transfer, R1404 life stresses and cold four-port replay.

No favorable correlation is required of the installed comparisons. Keep test
counts, cold-copper pressure, and the former failed 5-ppm step distinct.
"""
from itertools import product
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory
import csv,json,os,subprocess,sys
from inlet import HERE,require,write
import port_path as paths
from run_filter import consume

# Nominal extraction uses bulk resistivity at +100 C, no width loss.
RHO=(1-.00393*60)/(1+.00393*80)
SCALE=RHO/(1.20*1.20)
PROFILES=('nominal','wide','grid','rho','full','0.55','0.4')
BANK=((.012,.020),(.096,.210),(.012,.210),(.096,.020),(.001,.001))


def actual(ctl,b):
    import input_board as board
    # Re-solve the actual topology. Extend tracks only, retain unchanged
    # pads and islands. Uniform 1.20x thickness also scales barrel plating.
    expanded=dict(b,t=[dict(t,w=t['w']*1.2)for t in b['t']])
    raw=[]
    with TemporaryDirectory()as work:
        solver=Path(work)/'table'
        subprocess.run([os.environ.get('CXX','g++'),'-O3','-std=c++17','-ffp-contract=off',
                       str(HERE.parent/'design'/'foil.cpp'),'-o',solver],check=True)
        for group,step,offset in [('wide',1.,0.),('grid',.8,.5)]:
            for net,driver,endpoints,pitch in ctl.NETWORKS:
                pins=endpoints.split()
                extra={'clip':board.box(2.,-9.,95.,94.)}if net=='GND' else {}
                h=round(pitch*step,6)
                q,info=board.resistance(solver,expanded,net,driver,pins,h=h,temp=-40.,
                                 corner=False,stack='nominal',offset=offset,**extra)
                print('Cold',group,net,flush=True)
                for i,pin in enumerate(pins):
                    for j,other in enumerate(pins):
                        raw.append(dict(case=group,net=net,source=driver,pin=pin,other=other,
                             mesh_mm=h,width=1.2,vertical=1.2,offset=offset,T_C=-40,
                             transfer_mOhm=q[i,j]/1.2,iterations=int(info[i,0]),err_A=float(info[i,1])))
    return raw


def table(profile):
    if profile in ('nominal','wide','grid'):
        return profile,1.
    return 'nominal',({'rho':RHO,'full':SCALE}.get(profile) or float(profile))


@lru_cache(None)
def dc(upper,trim,count,temp,grade=False):
    import input_sensor_control as plant
    if grade:require(upper==2 and trim==14.3,'installed trim')
    endpoints=[plant.fb(s,10. if grade else 25.,temp,True,50.,ir,trim,count,.05,x,upper,
                        .0005 if grade else .001)
               for s,ir,x in product(product((-1,1),repeat=6),(40.,None),(0.,.05))]
    return min(x['reg_V'] for x in endpoints),max(x['reg_V']for x in endpoints)


def designs():
    # Preserve the former installed low-loss misses on the same matrix.
    for pin,slew in product(paths.PLUGS,(.1,1.)):
        yield 'prior','nominal',5,13.3,2,125.,pin,1,slew,1,.35,.003,.1,1.
    # Cross R and ESR extremes independently with max drift and the full
    # 125 K TCR excursion. 1 mOhm simultaneous polymer/tantalum ESR is
    # additional pressure beyond both E912 ranges.
    for pin,profile,i,sig in product(paths.PLUGS,PROFILES,range(len(BANK)),(-1,1)):
        yield 'array',profile,2,14.3,2,125.,pin,sig,.1,i,.35,.003,.1,1.
    # Explicit nominal TCR excursion from 25 to -40 C vs 125 K stacked.
    # Compare increasing sums of independent data-sheet test allowances.
    for dx,n,p in product((65.,125.),(1,2,3,6),('grid','0.55','0.4')):
        yield 'history',p,2,14.3,n,dx,'J701',1,.1,0,.35,.003,.1,1.
        yield 'held14',p,2,14.,n,dx,'J701',1,.1,0,.35,.003,.1,1.
    for n,p,div in product((2,3),('grid','0.55','0.4'),(2.,4.,8.)):
        yield 'refine',p,2,14.3,n,125.,'J701',1,.1,0,.35,.003,.1,div
    for site,c,e,l in product(paths.PLUGS,(.20,.35,1.47),(.001,.075),(.1,2.)):
        yield 'bypass','grid',2,14.3,2,125.,site,1,.1,0,c,e,l,1.


def simulate(ctl,b,raw):
    matrices={}
    for name in PROFILES:
        base,factor=table(name)
        film=paths.resistance(raw,base)*factor
        resistance={True:{k:v*factor for k,v in paths.dc(raw,base).items()}}
        layers=paths.graph(b,'nominal',0.)
        matrices[name]=film,resistance,layers
    for index,spec in enumerate(designs()):
        kind,profile,upper,trim,count,temp,pin,sign,slew,i,cap,esr,esl,div=spec
        film,resistance,layers=matrices[profile]
        rb,te=BANK[i]
        config=dict(sensor=98,common=22,c503=21,c507=45,harness=128,
                resistance=film,coupling=layers,pad_esr=esr,ESL=esl,pad_uF=cap,
                network=paths.portnet)
        p=.2,.2,.64,0.,.25 if sign<0 else .001,2500,.5,rb,min(.075,slew/6.)/div,sign,True,slew,206.8,.512,te,resistance,dc(upper,trim,count,temp,trim==14.3)
        result=ctl.plant.stage(p,trim,.00085 if sign<0 else .00055,(pin+'.1',.2,config,.10,.003))
        peak=.005+result['peak_drive_A']*result['max_source_V']/(4.65*.70)
        within=result['with_5mV_reserve'] and peak<=.480 and result['u501_peak']<=.080
        margin=result['raw_guard_mV']-5.
        selected=upper==2 and trim==14.3 and cap>=.35 and i<4 and count<=2
        if index%32==0:print('Cold responses',index,'margin mV',margin,flush=True)
        yield dict(group=kind,case=profile,top_ppm=upper,R1404=trim,drifts=count,
             dK=temp,port=pin,pair=i,pad_uF=cap,pad_ESR=esr,pad_nH=esl,
             division=div,x_A=peak,margin_mV=margin,installed=selected,within=within,**result)


def inspect(raw,steps,foil):
    require(len(raw)==960 and {q['case'] for q in raw}=={'wide','grid'},'cold meshes')
    ids=set()
    prior={}
    for row in raw:
        group=row['case']
        key=group,row['pin'],row['other']
        require(key not in ids and float(row['width'])==1.20 and float(row['vertical'])==1.20 and
             float(row['T_C'])==-40. and abs(float(row['err_A']))<1.e-6,'cold grid')
        ids.add(key)
    for r in foil:
        if r['case']=='nominal' and r['pin']==r['other']:
            prior[r['pin']]=float(r['transfer_mOhm'])
    require(len(prior)==40 and len(set(k[1]for k in ids))==40,'ports')
    for profile in ('wide','grid'):
        ratios=[float(q['transfer_mOhm'])/prior[q['pin']] for q in raw
                if q['case']==profile and q['pin']==q['other'] and q['pin'].startswith('J70')]
        require(len(ratios)==8 and min(ratios)>.25 and max(ratios)<.65,'cold connector scale')
    missed=[]
    fitted=[]
    align={}
    for q,spec in zip(steps,designs(),strict=True):
        f=lambda k:float(q[k])
        fields=(q['group'],q['case'],f('top_ppm'),f('R1404'),f('drifts'),f('dK'),q['port'],
                 f('sign'),f('edge_us'),f('pair'),f('pad_uF'),f('pad_ESR'),f('pad_nH'),f('division'))
        require(fields==spec and BANK[int(f('pair'))]==(f('C507_ESR_ohm'),f('TCJ_ESR_ohm')),
                'missing pressure')
        upper,cap,pair,n=f('top_ppm'),f('pad_uF'),f('pair'),f('drifts')
        selected=upper==2 and f('R1404')==14.3 and cap>=.35 and pair<4 and n<=2
        margin=min(f('low_V')-4.9,5.1-f('high_V'))*1.e3-5.
        x=.005+f('peak_drive_A')*f('max_source_V')/(4.65*.70)
        within=margin>=-1.e-7 and x<=.48 and f('u501_peak')<=.080
        require(abs(margin-f('margin_mV'))<1.e-4 and abs(x-f('x_A'))<1.e-6 and
                q['installed']==str(selected) and q['within']==str(within),'cold guard')
        if q['group']=='prior' and not within:missed.append(q)
        if selected:fitted.append(q)
        if q['group']=='refine':
            k=q['case'],n
            dt=min(.075,f('edge_us')/6.)/f('division')
            require(abs(dt-f('max_step_us'))<1.e-7,'integration step')
            if f('division')==8.:
                require(abs(align[k]-margin)<.25,'cold convergence')
            align[k]=margin
    legacy=[q for q in steps if q['group']=='held14']
    require(len(legacy)==24 and any(q['within']=='False' and float(q['drifts'])==3. for q in legacy)
            and all(q['within']=='True' for q in legacy if float(q['drifts'])<=2),'held 14 ohm')
    require(len(missed)==8 and len(align)==6 and any(q['group']=='history' and
           float(q['dK'])==125. and float(q['drifts'])>=3 and q['within']=='False'
           for q in steps),'cold controls')
    require(len(fitted)==277 and all(q['within']=='True'for q in fitted),'cold selected failure')
    return fitted


def get(tag):
    with (HERE/('sensor-cold-'+tag+'-HOLD.csv')).open()as stream:
        return list(csv.DictReader(stream))


def check():
    raw,steps=get('matrix'),get('runs')
    foil=paths.read('foil',HERE)
    valid=inspect(raw,steps,foil)
    for obj,field,replacement in ((raw[0],'width','1.10'),(steps[0],'within','True'),
                      (valid[0],'margin_mV','45.'),(valid[0],'x_A','.52')):
        value=obj[field]
        obj[field]=replacement
        try:inspect(raw,steps,foil)
        except ValueError:pass
        else:require(False,'missed cold '+field)
        finally:obj[field]=value
    print('Cold copper',len(steps),len(valid),'mounted',sum(x['within']=='False' for x in valid),
      'negative, minimum guarded mV',min(float(x['margin_mV'])for x in valid),flush=True)


def run(geom,update=False):
    import input_sensorac as ctl
    board=json.loads(geom.read_bytes())
    ctl.input_board.artwork.toolcheck()
    raw=actual(ctl,board)
    consume('cold-matrix',raw,update)
    source=paths.read('foil',HERE)+get('matrix')
    consume('cold-runs',list(simulate(ctl,board,source)),update)
    check()


if __name__=='__main__':
    require(len(sys.argv)in(2,3) and (len(sys.argv)==2 or sys.argv[2]=='--write'),'usage')
    run(Path(sys.argv[1]),len(sys.argv)==3)
