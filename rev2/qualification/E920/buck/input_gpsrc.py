"""Explicit branch between switched Y and the GPS reservoir supply."""
from inlet import require


def apply(s):
    def edit(old,new):
        nonlocal s
        require(s.count(old)==1,('GPS RC',old,s.count(old)))
        s=s.replace(old,new)
    edit('double va=0,vb=0,vp=0,vr=0,vu=0,vx=0,vy=0;','''double va=0,vb=0,vp=0,vr=0,vu=0,vx=0,vy=0;
    double v408=0, cap408=34.32, r408=3., esr408=.010, i408=0, pin408=0;
    double v411=0, cap411=34.32, esr411=.180, i411=0, l411=.016;
    double peak411=0, actual415=0, idle415=0;
    double high415=0,pulse415=0,run408=1.e3,min408=1.e3,peak408=0;''')
    edit('    y.cap(vy,cy,rbulk,h);','''    y.cap(vy,cy,rbulk,h);
        Source c408;
        c408.cap(v408,cap408,esr408,h);
        // The second 1210 is on the opposite surface. Preserve its
        // independent charge and series magnetic energy through jumps.
        if(cap411>0.)c408.cap(v411-l411*i411/h,cap411,esr411+l411/h,h);
        c408.b-=i408;
        y.join(c408,r408);''')
    edit('load.b-=iy;', 'load.b-=iy-i408;')
    edit('advance(vy,Y,cy,rbulk);','''advance(vy,Y,cy,rbulk);
        pin408=c408.node(Y,r408);
        advance(v408,pin408,cap408,esr408);
        double current415=(Y-pin408)/r408;
        if(cap411>0.){
            i411=(pin408-v411+l411*i411/h)/(esr411+l411/h+h/cap411);
            residual-=i411;
            v411+=i411*h/cap411;
            peak411=max(peak411,abs(i411));
        }
        actual415=current415;
        if(i408<=0.)idle415=max(idle415,abs(current415));
        high415=max(high415,abs(current415));
        pulse415+=current415*current415*h;
        peak408=max(peak408,pin408);
        if(i408>.0){
            min408=min(min408,pin408);
            if(i408<.03)run408=min(run408,pin408);
        }''')
    edit('        double iy=xLoss+', '''        w.i408=c.route==3?backup:0.;
        double iy=xLoss+''')
    edit('(w.cy+w.cerY+w.c175)/stretch', '(w.cy+w.cerY+w.c175+w.cap408+w.cap411)/stretch')
    edit('w.c175*(ref-w.v175)', 'w.c175*(ref-w.v175)+w.cap408*(ref-w.v408)+w.cap411*(ref-w.v411)')
    edit('std::array<double,17> saved', 'std::array<double,20> saved')
    edit('std::array<double,17> now={', 'std::array<double,20> now={w.v411,w.i411,w.v408,')
    edit('Supervisor uv;', '''Supervisor uv;
    w.r408=c.late?3.70:3.;
    w.esr408=c.late?.120:.002;
    w.cap408=c.late?7.7:34.32;
    w.cap411=w.cap408;
    w.esr411=c.late?.180:.002;
    w.l411=c.late?.016:.002;''')
    # U406 AND-gates power-good and released reset. A blanket clear
    # before the timer expires must not start a simultaneous regulator
    # and receiver charge. The early PG and direct charging controls
    # in input_refill retain their original command timing.
    edit('c.route==3?core:run','c.route==3?(core && cpu):run')
    edit('gpsAge+=jump;', 'if(gpsAge>0.)gpsAge+=jump;')
    edit('double oilStart=-1','double chargerAt=-1., valid408=99., outage408=99.; double oilStart=-1')
    edit('double backup=gpsAge>0?', '''if(gpsAge>0. && chargerAt<0.)chargerAt=t;
        double backup=gpsAge>0?''')
    edit('                measuredHigh=max(measuredHigh,measured);','''                measuredHigh=max(measuredHigh,measured);
                if(gpsAge>2000. && core && cpu){
                    if(elapsed<10000. || (recover>=0. && t>=recover))
                        valid408=min(valid408,w.pin408);
                    else outage408=min(outage408,w.pin408);
                }''')
    edit('idleShunt,idleFloor,postMax,termination',
          'idleShunt,idleFloor,postMax,C408_uF,C411_uF,R415_total,ESR408,ESR411,L411_uH,peak411_A,disabled415_A,charge_arm_us,peak415_A,A2us415,GPS_fill_min,GPS_valid_min,GPS_dip_min,GPS_peak,termination')
    edit("<<postMax<<','", '''<<postMax<<','<<w.cap408<<','<<w.cap411<<','<<w.r408<<','<<w.esr408<<','
        <<w.esr411<<','<<w.l411<<','<<w.peak411<<','<<w.idle415<<','
        <<chargerAt<<','<<w.high415<<','<<w.pulse415<<','<<w.min408<<','
        <<valid408<<','<<outage408<<','<<w.peak408<<','''+"'"+''' ''')
    return s

