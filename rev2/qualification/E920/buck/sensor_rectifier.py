"""U1401 passive-diode launch pulses imposed on the U121/R128 recorder.

A rectangular moving average is conservative for charge but is not a
reconstruction of raw high-frequency FET current. Check both separately.
"""
from pathlib import Path
from itertools import product
from math import exp,expm1
from tempfile import TemporaryDirectory
import shutil,sys,csv
from inlet import HERE,require
from run_filter import consume
from sensor_aperture import window

UC=(172.802,.2068)
PARTS=((172.802,.2068),(172.802,.23324),(172.802,.26166),(147.5,.2068),(133.2,.2068))
# The 255 auxiliary oil_launch pressure used a 14 ohm trim, two
# drift excursions, 998 ohms at R1403 and 0.05 ohm each for solder
# and adverse trace. Keep its original value for HF comparisons.
# ../launch_study/current.py exercises both 14.3 ohm histories.
HI=5355.4215
LO=1011.60225
BIAS=.15e-6


def envelope(c,ff,initial,duration,diode,energy,port=False,vin=4.65):
    slope=.808/duration
    tau=HI*ff
    final=HI*(.808/LO+BIAS)
    def q(u):
        return initial*exp(-u/tau)-HI*BIAS*expm1(-u/tau)+HI*slope/LO*(u+tau*expm1(-u/tau))
    end=q(duration)
    def point(u):
        if u<=duration:
            fb=slope*u
            vff=q(u)
            rate=slope+(fb/LO+BIAS-vff/HI)/ff
        else:
            fb=.808
            vff=final+(end-final)*exp((duration-u)/tau)
            rate=(final-vff)/tau
        v=fb+vff
        io=rate*c+fb/LO+BIAS+.00207+(.085 if port or v>=3.90 else 0.)
        # Extra current for Vout >=3.9 is intentionally in excess of
        # the 85 mA installed total. Retain the former 70% power screen.
        rated=.005+v*io/(.70*vin)
        body=v<1.20
        if v>=3.90:
            return v,io,False,0.,0.,rated,rated
        free=diode if body else .160*io
        through=diode if body else .070*io
        up=vin-through-v-io*(.080+.030)
        down=v+io*.030+through+free
        duty=down/(down+up)
        require(up>0 and 0.<duty<1.,'rising current required')
        mean,moving,f,_=window(duty,io,up/2.4,.005)
        # Cover a packet per switching period including a third in a
        # rolling one-microsecond interval even below the break frequency.
        mean+=.001*energy*2.70/vin
        moving+=.001*energy*3./vin
        return v,io,body,duty,f,mean,moving
    return point


def exposure(values,save=False):
    c,ff,initial,duration,vf,nj,port=values
    fn=envelope(*values)
    lo,hi=0.,duration
    require(fn(hi)[0]>=1.20,'wave too short')
    for _ in range(42):
        mid=.5*(lo+hi)
        if fn(mid)[0]<1.20:lo=mid
        else:hi=mid
    v,io,body,d,f,a,m=fn(lo)
    require(body and 1.20-v<1.e-9,'passive to synchronous boundary')
    points=[fn(i) for i in range(int(duration)+1)]
    cyc=max(a,max(q[-2]for q in points))
    mov=max(m,max(q[-1]for q in points))
    r=dict(C_uF=c,ff_nF=1000.*ff,pre_V=initial,linear_us=duration,Vf=vf,
       extra_nJ=nj,early_port=port,time_us=lo,io_A=io,D=d,hz_MHz=f,diode_cycle_A=a,
       diode_sliding_A=m,early_cycle_A=cyc,early_sliding_A=mov,early_pass=mov<=.480)
    if not save:return r
    # Deliberate stress on the upstream shunt, imposing every bin's
    # moving maximum throughout its length, including a bin for the
    # last diode pulse even if it landed between integer sample times.
    points+=[fn(i)for i in range(len(points),12002)]
    bins=[max(l[-1],h[-1])for l,h in zip(points,points[1:])]
    bins[int(lo)]=max(bins[int(lo)],m)
    r['injected_max_A']=max(bins)
    return r,bins


def direct():
    for (c,ff),pre,duration,vf,nj,port in product(PARTS,(0.,.35),(400.,500.,600.,850.),
                      (.30,.45,.60,.70,.80,1.),(0.,20.,50.),(False,True)):
        if pre and port:continue
        yield exposure((c,ff,pre,duration,vf,nj,port))


def trials(label):
    test=[(*UC,0.,400.,vf,loss,False)for vf in (.6,.7,.8,1.)for loss in (0.,20.)]
    test+=[(*UC,.35,400.,.8,20.,False),(*UC,0.,400.,.8,20.,True),
           (*UC,0.,600.,1.,20.,False),(133.2,.2068,0.,400.,1.,20.,False)]
    for phase,z in product((0.,.5),test):
        yield (z,True,phase,16.,570.,'resonant',3.,25.,'none'),'hot',235.,0,.44 if phase else .56,376.,.08,.0013


def simulate(width):
    import input_tps as t,input_stroke as b
    slot=b.slot
    old=b.input_launch.PROFILES,slot.build,slot.instrument
    def build(p,d,case,*args):
        record,samples=exposure(case[0],True)
        job,detail=t.build(p,d,('ft1V8',*case[1:]),*args)
        detail.update(record)
        (d/'waveoil').write_text(' '.join(map(str,samples)))
        return job,detail
    with TemporaryDirectory()as root:
        dest=Path(root)
        for k in ('native','terminals','returns'):
            shutil.copyfile(HERE/('pwm'+width+'-'+k+'-HOLD.csv'),dest/('pwm-'+k+'-HOLD.csv'))
        try:
            slot.build=build
            slot.instrument=b.instrument
            b.input_launch.PROFILES=dict(b.input_launch.PROFILES,**b.input_ft.TESTS)
            rows=slot.solve(dest,dest/'cases','hot',trials,False)
        finally:
            b.input_launch.PROFILES,slot.build,slot.instrument=old
        return rows


def boundaries():
    # Conditional crossing criteria at Vout approaching 1.20 V from
    # below. These scalar roots are not an acceptance test for any
    # other phase, nonlinearity or unknown controller behavior.
    for ff,vf,nj in product((.2068,.2156,.22,.23324,.24276,.26166),(.45,.6,.7,.8,1.),(0.,20.,50.)):
        def margin(cap,time):
            f=envelope(cap,ff,0.,time,vf,nj)
            low,high=0.,time
            for _ in range(32):
                t=(low+high)*.5
                if f(t)[0]<1.2:low=t
                else:high=t
            return .480-f(low)[-1]
        lo,hi=80.,260.
        require(margin(lo,400.)>0.>margin(hi,400.),'rectifier C bracket')
        for _ in range(31):
            mid=(lo+hi)*.5
            if margin(mid,400.)>=0.:lo=mid
            else:hi=mid
        upper=lo
        lo,hi=280.,1100.
        require(margin(172.802,lo)<0.<margin(172.802,hi),'rectifier ramp bracket')
        for _ in range(31):
            mid=(lo+hi)*.5
            if margin(172.802,mid)<0.:lo=mid
            else:hi=mid
        require(0.<=margin(upper,400.)<1.e-6 and 0.<=margin(172.802,hi)<1.e-6,
                'rectifier root')
        yield dict(ff_nF=1000.*ff,Vf=vf,packet_nJ=nj,cap_at400_uF=upper,
                ramp_at172p802_us=hi,baseline_mA=1000.*margin(172.802,400.),
                at145_mA=1000.*margin(145.,400.),at160p393_mA=1000.*margin(160.393,400.))


def check(update=False):
    panel=list(direct())
    require(len(panel)==1080 and any(q['early_pass']for q in panel)
        and any(not q['early_pass']and not q['early_port']for q in panel),'diode sensitivity')
    consume('rectifier',panel,update)
    edges=list(boundaries())
    require(len(edges)==90 and any(q['baseline_mA']<-50. for q in edges)
        and any(q['baseline_mA']>0. for q in edges),'moving aperture thresholds')
    consume('rectifier-limits',edges,update)
    for width in ('','80'):
        with (HERE/('sensor-rectifier'+(width or '90')+'-HOLD.csv')).open()as f:rows=list(csv.DictReader(f))
        require(len(rows)==24,'rectifier coverage')
        for i,(trial,row)in enumerate(zip(trials('hot'),rows,strict=True)):
            q=exposure(trial[0][0])
            require(int(row['index'])==i and row['early_pass']==str(q['early_pass'])and
                  abs(float(row['early_sliding_A'])-q['early_sliding_A'])<1.e-7 and
                  abs(1000*(.93-float(row['inclusive128_A']))-float(row['shunt_spare_mA']))<1.e-4
                  and abs(float(row['cap3_high_uF'])-235.)<1.e-7 and
                  float(row['additional_3V3_mA'])==1.3,'rectifier signed check')
        require(sum(q['early_pass']=='False'for q in rows)==18 and
             sum(q['electrical_screen']=='False'for q in rows)==3 and
             sum(float(q['inclusive128_A'])>.93 for q in rows)==3,'lost upstream controls')
        print('Rectifier',width or '90','raw R128',max(float(q['raw128_A'])for q in rows),
          'cycle and one us failures',sum(q['early_pass']=='False'for q in rows))


if __name__=='__main__':
    require(sys.argv[1:]in (['80'],['90'],['80','--write'],['90','--write']),'usage')
    label=sys.argv[1]
    consume('rectifier'+label,simulate(''if label=='90'else label),'--write'in sys.argv)
