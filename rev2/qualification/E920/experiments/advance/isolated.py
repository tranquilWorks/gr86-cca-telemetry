"""Independent R142 tap, charge and finite sink. Also used in the inlet study."""
from dataclasses import dataclass,replace
from pathlib import Path
import sys
import controller,window
from controller import require,monitor,run

@dataclass(frozen=True)
class Version(window.Test):
    series:float=53600.
    midpoint_pF:float=25.
    imid_nA:float=25.
    u123_mA:float=3.
    off_clamp:int=0
    pressure_us:float=0.
    def node(self):
        q=super().node()
        q.update(series_ohm=self.series*(1.+.0125*self.boardhot),
                 midpoint_uF=self.midpoint_pF*1.e-6,signed_midpoint_A=self.imid_nA*1.e-9*self.unit,
                 maxSink_A=self.u123_mA*.001,hardClamp=self.off_clamp,
                 watchForce=self.pressure_us)
        return q

def main(kind='tap',idx=35):
    return Version(**vars(window.setup(kind,idx)))

def jobs():
    for r in (22600.,53600.):
        p=replace(main(),series=r)
        yield p
        yield replace(p,label='cold',rx7=7.,restore=7.,ground_V=.020,dr=.020,unit=1,
                      sign=1,ct='late_wet',start_us=300.,hold_us=10.,por_x=600.,
                      leg_ohm=12700.,internal_k=200.,boardhot=-1,off_clamp=1)
        yield replace(p,label='heavy',down_us=100.,hold_us=10.,mrmiss_V=.025)
        yield replace(p,label='stall',floor=6.30,dv=.0159,dr=.0159)
        yield replace(p,label='warm',ref=72,floor=.1,dv=.0159,dr=.0159,
                      depth=200.,gap=600.,lostBias=0)
        yield replace(p,label='early',sign=1,ct='late_wet',unit=1,ground_V=.04,
                      down_us=.1,hold_us=.1,od_fraction=0.,widen=0)
        # Suppress U123 itself, at 16 V input. A 50 ohm fault is limited
        # to the selected open-drain ceiling here. The undisturbed driver
        # remains connected to R132. Continue with a paired pulse.
        for width in (10.,30.,50.,75.,95.,100.,105.,120.,180.,500.,10000.):
            yield replace(p,label='pulse',mode=2,down_us=100.,hold_us=10.,depth=width,
                          deduct_uA=835.)
        for width in (10.,25.,50.,100.):
            yield replace(p,label='twin',mode=2,down_us=100.,hold_us=10.,depth=width,
                          gap=30.,deduct_uA=835.)
        for t in (20.,40.,70.,100.):
            for shed in (.180,.585):
                yield replace(p,label='earlyLoadCut',dv=.020,down_us=t,hold_us=10.,sd=shed,
                              shed_us=25.,warning_V=6.73210997951)
        yield replace(p,label='extreme',mode=3,current_nA=500.,error_V=.010,ground_V=.04,
                      down_us=100.,hold_us=10.,pF=50.,midpoint_pF=50.,load_pF=100.,
                      bilateral=1,unit=1,ct='late_wet',off_clamp=1)
    p=main()
    for width in (12.,20.,24.,30.,40.,50.,60.,80.,110.,120.):
        yield replace(p,label='shorter',mode=2,down_us=20.,hold_us=2.,depth=width,deduct_uA=835.)
    for arm in (1,72,83):
        for late in (0,1):
            yield replace(main('tap',arm),label='fastLoadCut'if not late else 'longLoadCut',
                warning_V=6.73210997951,sd=.18,shed_us=25.,hold_us=10.,down_us=100. if late else 20.,
                floor=.10,dv=.25,t_uv=25.,gap=600.,depth=200.,bilateral=1)

def version(p,s):
    src=window.version(p,s)
    def put(a,b):
        nonlocal src
        require(src.count(a)==1,'tap placement '+a[:49])
        src=src.replace(a,b)
    put('int circuit=0,request=0,','''int hard=0;
    double Rmid=0.,Cmid=0.,Imid=0.,Imax=0.,glitch=0.;
    double nodeMid=0.,coffset=0.,sg=0.,si=0.,factor=0.,previousX=0.;
    double maxSense=0.,maxMid=0.,maxOff=0.,minSense=10.,minMid=10.,peakOD=0.,
           maxSink=0.,firstOff=-1.,release1=-1.,dur1=-1.,gapPeak=0.,lastS=0.,
           crossed=-1.,recognize=-1.,stopFirst=-1.,freeze=-1.,thresholdRise=-1.,
           firstDown=-1.,u123Again=-1.,lowDrive=-1.,highDrive=-1.,firstAtEnd=-1.;
    int pulses=0;
    int circuit=0,request=0,''')
    put('>>rawEdge)','>>rawEdge>>Rmid>>Cmid>>Imid>>Imax>>hard>>glitch)')
    put('''go=ga+1./rb+cs/h;
            y0=sense*cs/h-ic;''','''double clamp=hard&&previousX<1.80?.2:0.;
            sg=cs/h+clamp;
            si=sense*cs/h-ic;
            factor=1./(1.+Rmid*sg);
            go=ga+1./rb+Cmid/h+sg*factor;
            y0=nodeMid*Cmid/h-Imid+si*factor;''')
    put('if(local)g+=1./50.;','')
    put('if(!out && !a.local && vdd>=.8)q.g+=1/50.;','''bool shorted=a.local||(!out&&vdd>=.8);
        if(shorted)q.g+=1./50.;''')
    put('release=t.b/t.g;','''release=t.b/t.g;
        if(shorted&&release>a.Imax*50.){
            q.g-=1./50.;q.b-=a.Imax;
            t=q;t.join(p,10000.);release=t.b/t.g;
        }
        if(shorted)a.peakOD=max(a.peakOD,min(a.Imax,release/50.));''')
    put('else if(circuit==2)sense=(y0+ga*gate)/go;','''else if(circuit==2){
            nodeMid=(y0+ga*gate)/go;
            sense=(nodeMid+si*Rmid)*factor;
            maxSense=max(maxSense,sense);minSense=min(minSense,sense);
            maxMid=max(maxMid,nodeMid);minMid=min(minMid,nodeMid);
            maxSink=max(maxSink,abs((nodeMid-sense)/Rmid));
            if(previousX<1.80)maxOff=max(maxOff,abs((nodeMid-sense)/Rmid));
            previousX=x;
        }
''')
    put('if(live&&!sink&&elapsedLow>0.&&firstTrip<0.){','''if(live){
            if(!up&&firstDown<0.)firstDown=at;
            if(up&&firstDown>=0.&&u123Again<0.)u123Again=at;
            if(elapsedLow>0.){
                if(!lastS){
                    pulses++;if(firstOff<0.)firstOff=at;
                }
                if(dur1<0.)gapPeak=max(gapPeak,elapsedLow);
            } else if(lastS>0.&&dur1<0.){
                dur1=lastS;release1=at;
            }
            if(firstOff>=0.&&elapsedHigh>0.&&thresholdRise<0.)thresholdRise=at;
            lastS=elapsedLow;
            if(firstEdge>=0.&&lowDrive<0.)lowDrive=at;
            if(firstEdge>=0.&&!sink&&highDrive<0.)highDrive=at;
        }
        if(live&&!sink&&elapsedLow>0.&&firstTrip<0.){''')
    put('ofstream o(folder+"/advance.csv");','''ofstream ds(folder+"/channel.csv");
        ds<<"pin_max_V,pin_min_V,mid_max_V,mid_min_V,tip_peak_A,tip_off_A,OUT_peak_A,first_start_us,first_end_us,below_intervals,first_width_us,width_highwater_us,lower_us,upper_us,recovered_threshold_us,edgeHeld_us,released_sink_us\\n";
        ds<<setprecision(15)<<maxSense<<','<<minSense<<','<<maxMid<<','<<minMid<<','<<maxSink<<','<<maxOff<<','<<peakOD<<','<<firstOff<<','<<release1<<','<<pulses<<','<<dur1<<','<<gapPeak<<','<<firstDown<<','<<u123Again<<','<<thresholdRise<<','<<lowDrive<<','<<highDrive<<'\\n';
        if(!ds)throw runtime_error("tap");
        ofstream o(folder+"/advance.csv");''')
    return src

def stage(folder,i,p,solve=True):
    try:
        monitor.version=version
        return monitor.stage(folder,i,p,solve)
    finally:monitor.version=run.original

def worker(data):
    root,slot,total=data
    for i,p in enumerate(jobs()):
        if i%total==slot:stage(root/str(slot),i,p)

if __name__=='__main__':worker((Path(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3])))

