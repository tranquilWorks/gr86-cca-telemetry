"""E920 DC limits, POR, collapse, reassertion. Voltages imposed on the local rail."""
import itertools
import os
from pathlib import Path
import subprocess
import sys
from inlet import write, require, supervisor


def dc(v,zener,part,e):
    r1,r2,r3,r4,r5,r6,r7=part
    bi,be,bo,iq=e
    a=0.
    for _ in range(10):
        b=(v/r1+a/r3-bi)/(1/r1+1/r2+1/r3)
        # Only clamp when an unrestricted solution would exceed the threshold.
        d0=(v/r7+a/r4-iq)/(1/r4+1/r7)
        use=d0>zener
        source=zener if use else v-iq*r7
        link=r4 if use else r4+r7
        a=(source/link+b/r3-bo)/(1/link+1/r3+1/r5)
    d=min((v/r7+a/r4-iq)/(1/r4+1/r7),zener)
    return d,a,b,max((v-d)/r7-iq-(d-a)/r4,0.)


def limits(spread=.025,pulldown=18000.,installed=None,top=180000.,feedback=1500000.,bottom=11000.):
    rows=[]
    for case in ('pickup','release','drop','run8','run16','40cold','40hot','60cold','60hot'):
        values=[]
        for signs in itertools.product((-1,1),repeat=10):
            parts=[v*(1+e*s) for v,e,s in zip(
                [top,bottom,feedback,10000,pulldown,2000,4700],
                installed or [.005,.005,.020,.005,.005,spread,.025],signs)]
            # Include 50 nA gate and 300 nA OUTA, 11 uA maximum supply +1
            # uA leakage sensitivity. Ignore leakage only on the high sweep.
            e=[25e-9*signs[7],200e-9*signs[8],350e-9*signs[9],12e-6 if signs[9]>0 else 0.]
            r1,r2,r3,r4,r5,r6,r7=parts
            for threshold,vol in (itertools.product((.400,.413),(0,.25)) if case in ('pickup','release')
                                  else [(.397,None),(.403,None)] if case=='drop' else [(0,None)]):
                if case in ('pickup','release','drop'):
                    v=7.
                    for _ in range(9):
                        a=vol if vol is not None else ((v-r7*e[-1])/(r4+r7)+threshold/r3-e[2])/(1/(r4+r7)+1/r3+1/r5)
                        v=threshold+r1*(threshold/r2+(threshold-a)/r3+e[0])
                    d=(v/r7+a/r4-e[-1])/(1/r7+1/r4)
                    b=threshold
                    iz=0.
                    if case=='release':
                        d,a,b,iz=dc(v,30,parts,e)
                else:
                    v={'run8':8,'run16':16}.get(case,int(case[:2]) if case[0].isdigit() else 0)
                    z=22.8 if 'cold' in case else 30.
                    d,a,b,iz=dc(v,z,parts,e)
                # At threshold or less than 1mA Id use the 2 V threshold
                # specification at 25C. At high current use the 4.5V Rds point.
                def floor(vth):
                    # At this source potential the drain supplies at least
                    # 1 mA and load+leak is at most 1 mA, or Vgs is at
                    # least 4.5 V with ample Vds. Use monotone transfer.
                    return max(0.,min(a-vth,(.001-abs(e[1]))*r6),a-4.5)
                lower=floor(2.)
                # R140 high bias with independently low R140 end. At
                # EN >= OUTA the channel has no positive gate bias.
                off=(30e-6+e[1]+v/(680000*(1-spread)))/(1/r6+1/(680000*(1-spread)))
                values.append([v,d,a,b,lower,off,(v-d)**2/r7,d*iz,(d-a)/r4,
                               a*a/r5,a*a/r6,(v-a+4.5)*a/r6,floor(2.4)])
        record=dict(case=case,count=len(values))
        for name,val in zip(('VIN_V','VDD_V','OUTA_V','INA_V','EN_on_bound_V','off_leak_V','R139_W','D122_W','I132_A',
                             'R125_W','R126_upper_W','Q121_screen_W','EN_plus400mV_V'),zip(*values)):
            record[name+'_min']=min(val)
            record[name+'_max']=max(val)
        record.update(VDD_operating_spare=36-record['VDD_V_max'],VDD_abs_spare=40-record['VDD_V_max'],
                      OUTA_spare=25-record['OUTA_V_max'],INA_spare=6.5-record['INA_V_max'],
                      VGS_spare=20-record['OUTA_V_max'],EN_off_spare=.3-max(.25,record['off_leak_V_max']))
        rows.append(record)
    return rows


def follower(delay,ratio,cap,threshold,leak,kp,sink):
    block=supervisor(delay,ratio,'max' if cap=='junction' else cap,threshold,leak,kp,sink).replace('M121 VIN5','Vprobe VIN5 pin 0\nM121 pin')
    if cap=='junction':
        # Integrate the differential depletion-capacitance sensitivity.
        # dQ/dv = C25 sqrt(26/(1+abs(v))) for each reverse-biased junction.
        # Use equal slope through zero and separate drain and gate voltages.
        for old,nodes,value,pin in (('C121gd RELEASE VIN5 6p','RELEASE VIN5',6,'v(release,vin5)'),
                                     ('C121ds VIN5 EN 9p','VIN5 EN',9,'v(vin5,en)')):
            require(block.count(old)==1,'capacitance anchor')
            expr=f'{value}p*2*sqrt(26)*{pin}/(1+sqrt(1+abs({pin})))'
            block=block.replace(old, f"{old.split()[0]} {nodes} Q='{expr}'")
        block=block.replace('R126 EN 0 2k',f'R126 EN 0 {2000*(1.025 if threshold>1 else .975)}')
        block=block.replace('R140 VIN5 EN 680k',f'R140 VIN5 EN {680000*(.975 if threshold>1 else 1.025)}')
        block+='Ben EN 0 I={200n*clip(v(VIN5),0,1)}\n'
    return block


R133_BASE=180000.
R134_BASE=11000.

def ramp(folder,n,case):
    label,start,fall,ratio,bank,delay,rise,dt,cap,threshold,leak,kp,sink,retry=case
    # Include retained bias by cutting the upstream supply through a defined
    # ramp and restoring it before C133 and the supervisor delay have reset.
    stop=2500+fall+400
    tail=''
    if retry:
        stop+=1500
        x=2500+fall+retry
        tail=f' {x}u 0 {x+rise}u {start}'
    block=follower(delay,ratio,cap,threshold,leak,kp,sink)
    text=f"""E920 forced local ramp
.param CAP_SCALE={bank}
.func clip(x,a,b) {{min(max(x,a),b)}}
Vlogic one 0 1
Vrail VIN5 0 PWL(0 0 {rise}u {start} 2500u {start} {2500+fall}u 0{tail})
{block}
.options method=gear maxord=2 reltol=1e-5 abstol=1n vntol=1u
.tran {dt}u {stop}u 0 {dt}u
.control
run
set numdgt=11
set wr_singlescale
set wr_vecnames
wrdata forced.txt v(vin5) v(bias) v(release) v(sense) v(en) v(active) i(vprobe) v(enabled)
quit
.endc
.end
"""
    deck=folder/f'slew{n}.cir'
    deck.write_text(text)
    path=folder/'forced.txt'
    if path.exists():
        path.unlink()
    result=subprocess.run([os.environ.get('NGSPICE','ngspice'),'-n','-b',deck.name],cwd=folder,
                          stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=60)
    require(result.returncode==0 and 'aborted' not in result.stdout and path.is_file(),(case,result.stdout[-650:]))
    minEN=minSense=minVgs=minVDD=minOp=peak=peakReverse=offBefore=excess=0.
    maxOut=maxVdd=maxSense=maxVgs=maxEN=reverse=retained=kick=0.
    op=-1e9; minOp=1e9
    prior=first=low=high=started=stopped=prevS=0.
    sequence=[]
    trace=[]
    with path.open() as f:
        next(f)
        for line in f:
            t,v,d,a,b,en,state,iq,enabled=map(float,line.split())
            t*=1e6
            dt1=t-prior
            require(0<=dt1<=dt*1.001,'slew resolution')
            if state>.5 and prevS<=.5:
                started+=1
                if not first:
                    first=t
                    high=v
                sequence.append('rise')
            if state<=.5 and prevS>.5:
                stopped+=1
                low=v
                sequence.append('fall')
            if t<2500 and enabled<.5:
                offBefore=max(offBefore,en)
            if t>2500:
                if v<.3:
                    retained=max(retained,d)
            excess=max(excess,en-v)
            peak=max(peak,iq)
            peakReverse=max(peakReverse,-iq)
            reverse+=max(0.,-iq)*dt1
            if v>=3.5:
                op=max(op,en-v)
                minOp=min(minOp,en)
            minEN=min(minEN,en);maxEN=max(maxEN,en)
            minVDD=min(minVDD,d);maxVdd=max(maxVdd,d)
            maxOut=max(maxOut,a)
            minSense=min(minSense,b);maxSense=max(maxSense,b)
            minVgs=min(minVgs,a-en);maxVgs=max(maxVgs,a-en)
            kick=max(kick,max(b-v*R134_BASE/(R133_BASE+R134_BASE),0.))
            if label in ('refined','adverse','restart') and start==16 and fall==100 and 2540<=t<=2640:
                trace.append(dict(row=n,case=label,us=t,VIN=v,VDD=d,OUTA=a,INA=b,
                                  EN=en,EN_minus_VIN=en-v,follower_A=iq,active=state))
            prior=t;v;prevS=state
    require(t>=stop-.01 and sequence,(case,t))
    return dict(row=n,case=label,VIN=start,fall_us=fall,filter_scale=ratio,bank=bank,delay_us=delay,rise_us=rise,
                dt_us=dt,MOS_cap=cap,threshold_V=threshold,leak_uA=leak*1e6,KP=kp,sink_A=sink,retry_us=retry,
                EN_before_release=offBefore,first_on_us=first,on_at_V=high,off_at_V=low,
                above_VIN_V=excess,absolute_spare_V=.3-max(excess,-minEN),above_VIN_active=op,EN_min_active=minOp,
                VDD_high=maxVdd,VDD_low=minVDD,VDD_retained=retained,OUTA_high=maxOut,INA_max=maxSense,INA_min=minSense,
                INA_kick_upper=kick,EN_low=minEN,EN_high=maxEN,VGS_low=minVgs,VGS_high=maxVgs,forward_A=peak,
                reverse_A=peakReverse,reverse_uC=reverse,
                fall_rate=start/fall,rise_rate=start/rise,
                active_margin_V=min(minOp,-op),sequence=' '.join(sequence)),trace


def cases():
    for fall in [50,100,125,150,200,300,500,600]:
        yield ('nominal',16,fall,1,1,9.9,500,.2,'typ',1.4,0,.06,.005,0)
        yield ('adverse',16,fall,1.05,1.56,20,500,.1,'max',2.0,30e-6,.05,.005,0)
        yield ('highGate',16,fall,.95,.35,20,500,.1,'max',.8,30e-6,.06,.005,0)
    for v in (8,10,16,24):
        yield ('fastRise',v,300,.95,.35,9.9,1,.05,'max',.8,30e-6,.05,.005,0)
        yield ('cold',v,100,1.05,1.56,20,500,.1,'max',2.4,30e-6,.05,.005,0)
        yield ('restart',v,100,1,1,9.9,50,.1,'typ',1.4,0,.06,.005,15)
    for fall in (50,100,150,300):
        yield ('refined',16,fall,1,1,9.9,500,.025,'typ',1.4,0,.06,.005,0)
    for fall in (5,10,20,50,100):
        yield ('stress',16,fall,.95,1.56,20,1,.05,'double',.8,30e-6,.10,.010,0)
    for fall in range(35,90,2):
        yield ('interpolate',16,fall,1,1,9.9,500,.10,'typ',1.4,0,.06,.005,0)
    for fall in range(44,131,4):
        yield ('overlap',16,fall,1,1.56,20,1,.10,'max',2.4,30e-6,.04,.010,50)
    for v in (8,16,24,40,60):
        yield ('outside',v,100,1,1,20,1,.05,'double',2.4,30e-6,.04,.010,50)

    for vt,kp,dt,cap in [(.8,.10,.05,'double'),(2.4,.10,.05,'double'),(2.,.04,.025,'max'),
                         (2.,.04,.025,'double'),(2.,.04,.0125,'double')]:
        yield ('independent',16,50,.95,1.56,20,1,dt,cap,vt,30e-6,kp,.010,0)
    # Include operating slews and steeper controls at both leakage signs
    # of the channel envelope (zero and hot high), Vt, reverse and POR.
    for v in (8,12.6,16):
        for vt,kp in ((.8,.1),(2.,.04),(2.4,.04)):
            for rate,scale,delay,sink,leak in [(.05,.35,9.9,.005,0.),(.20,.35,9.9,.003,0.),
                (.20,1.56,20,.005,30e-6),(.25,1.56,20,.010,0.),(.32,1.56,20,.010,30e-6)]:
                for ratio in (.95,1.05):
                    yield ('junction',v,v/rate,ratio,scale,delay,v/.020,.050,'junction',vt,leak,kp,sink,50)
    for retry in (1,15,50,200):
        for v in (8,16):
            yield ('rapid',v,v/.20,1,.35,9.9,50,.025,'junction',2.,0.,.04,.003,retry)


def run(dest,folder):
    folder.mkdir(parents=True,exist_ok=True)
    write(dest/'thresholds-HOLD.csv',limits())
    rows=[];traces=[]
    for n,case in enumerate(cases()):
        result,trace=ramp(folder,n,case)
        rows.append(result);traces.extend(trace)
        print(n,result['case'],result['above_VIN_V'],result['EN_low'],result['EN_before_release'],result['sequence'])
    write(dest/'slew-HOLD.csv',rows)
    write(dest/'slew-trace-HOLD.csv',traces)


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
