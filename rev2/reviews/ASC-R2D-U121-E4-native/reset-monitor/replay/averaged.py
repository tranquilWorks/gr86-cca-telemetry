"""Generate the closed-loop averaged startup and sag fixture from an exported E4 XML."""
import argparse, json, os, re, subprocess, math
from pathlib import Path
from channel_loss import resistance
from supervisor import elements
from native import read, value, verify

def _deck(parts,source,floor,load,initial,bank,corner,css=None,divider_corner=0):
    v=lambda ref:value(parts,ref)
    cold,hot=corner=='cold',corner=='hot'
    frac=.35 if cold else (1.1 if hot else .7)
    poly, esr=(160e-6,.12) if cold else (264e-6,.04) if hot else (220e-6,.08)
    poly=poly*v('C131')/220e-6
    tref=.792 if cold else .808 if hot else .8
    vz=2.49 if cold else 2.510 if hot else 2.5
    rsense=v('R131'); rilim=v('R130')
    valley=((90e-6*rilim*.9775-.0045)/(rsense*1.019375) if cold else
            (110e-6*rilim*1.0225+.009)/(rsense*.980625) if hot else 100e-6*rilim/rsense)
    winding=v('L121')*(.72 if cold else 1.2 if hot else 1)
    dcr=.05518 if hot else .02775 if cold else .037
    feedback_sign = -1 if cold else 1 if hot else 0
    upper_series = (v('R135')+v('R150'))*(1+.0006*feedback_sign)
    bypass_trim = v('R171')*(1+.004125*feedback_sign)
    upper = 1/(1/upper_series+1/bypass_trim)
    lower = (1-.0006*feedback_sign)/sum(1/v(k) for k in ('R136','R172','R173'))
    cout=sum(v(k) for k in ('C127','C128','C149','C150'))*frac
    outaux=sum(v(x) for x in ('C1401','C1402','C1408'))*frac
    cin=sum(v(x) for x in ('C121','C122','C123','C129'))*frac
    threshold=v('R144')/(v('R143')+v('R144'))*2.5
    sense_error=.045 if cold else -.045 if hot else 0
    diode_v=.85 if cold else .35 if hot else .60
    if parts['D124'][1]!='STPS3H100UFY' or parts['U129'][1]!='TLV9030QDBVRQ1':raise ValueError('uncharacterized input or startup stage')
    vf3=.95 if cold else .68 if hot else .84
    isat=3/math.expm1((vf3-3*.045)/.03104)
    startref=2.5*v('R148')/(v('R147')+v('R148'))
    fclk=847500
    # All currents and passive branches use SI units. Source and rail align with original R110 and TP122.
    sync_network=''
    if 'R184' in parts:
        sync_network=f"""* Mean of the controller's 3 V SYNCOUT clock while enabled.
Bsyncavg syncout 0 V={{1.5*v(enabled)}}
Rsyncfilter syncout ripple_ramp {value(parts,'R184')}
Csyncfilter ripple_ramp 0 {value(parts,'C183')}
Csyncfeed ripple_ramp ripple_ac {value(parts,'C184')}
Rsyncfeed ripple_ac fb {value(parts,'R185')}
"""
    return f"""Closed-loop LM5146-Q1 averaged CCM sensitivity. Timing and gate drive are tested separately.
Vsrc src 0 PWL(0 0 1m {source} 10m {source} 10.00001m {floor} 24m {floor} 25m {source} 42m {source})
Rfeed src sensed {v('R110')}
Dblock sensed vin stblock
.model stblock D(Is={isat} N=1.2 Rs=.045 Cjo=140p)
Rblockleak sensed vin {100/.0033 if hot else 100/1e-6}

Cin vin 0 {cin}
{elements(parts,corner,divider_corner)}
* Hysteresis current is driven by the comparator state. Switch thresholds differ by 1 mV for numerical state retention.
Vlogic logic 0 1
Slogic logic enabled en 0 en_sw
Rdlogic enabled 0 10k
.model en_sw SW(Ron=.01 Roff=1e12 Vt={1.164 if hot else 1.236 if cold else 1.2} Vh=.0005)
Bhy 0 en I={{v(enabled)*{11e-6 if hot else 9e-6 if cold else 10e-6}}}
* Sensitivity assumes the upstream oscillator supply has started when local EN rises.
Vrefguard uv_ref25 0 {2.513 if hot else 2.487 if cold else 2.50}
Vclock clock 0 {3.234 if hot else 3.366 if cold else 3.3}
* U125 open-drain sink holds SS when the compensation demand exceeds its divider.
Rtriphi clock level {v('R138')*(.995 if cold else 1.005 if hot else 1)}
Rtriplo level 0 {v('R139')*(1.005 if cold else .995 if hot else 1)}
Rmon comp mon {v('R141')}
Cmon mon 0 {v('C140')*(1.25 if cold else .95 if hot else 1)}
Ediff diff 0 VALUE={{v(mon)-v(level)+{-.002 if cold else .002 if hot else 0}}}
Rprop diff cmpd 1k
Cprop cmpd 0 {500e-12 if cold else 100e-12}
Ssslimit ss 0 cmpd 0 limiter
.model limiter SW(Ron={v('R140')+50} Roff=1e10 Vt=0 Vh=.002)
Rassist clock ss {v('R137')*(1.005 if hot else .995 if cold else 1)}
Bss 0 ss I={{v(enabled)*{8.5e-6 if hot else 12e-6 if cold else 10e-6}}}
Css ss 0 {css or v('C137')*(.945 if cold else 1.055 if hot else 1)}
Bdis ss 0 I={{(1-v(enabled))*v(ss)/11+min(.002,max(0,v(ss)-v(fb)-.115)/20)}}
Bref ref 0 V={{min({tref},max(0,v(ss)+{-.015 if cold else .015 if hot else 0}))}}
* Dominant-pole amplifier with finite open-loop gain, rail clamps and 1 V/us illustrative slew rate.
Berr 0 ea I={{min(1e6,max(-1e6, 40840704*(v(ref)-v(fb))-814.88*v(ea))) - 2e8*(max(0,v(ea)-4.8)+min(0,v(ea)-.1))}}
Cea ea 0 1
Ebuf buf 0 ea 0 1
Ro buf comp 5
Rcomp comp integ {v('R124')}
Ccomp integ fb {v('C125')}
Chf comp fb {v('C126')}
Cff rail ff {v('C138')}
Rff ff fb {v('R133')}
Ioffset fb 0 {-.2e-6 if cold else .36e-6 if hot else 0}
Rupper za fb {v('R122')*(1+.0006*feedback_sign)}
Rbottom fb 0 {v('R123')*(1-.0006*feedback_sign)}
Rauxupper rail fb {upper}
Rauxlower fb 0 {lower}
Rbottom2 fb 0 {v('R132')*(1-.0006*feedback_sign)}
Rbypass rail za {v('R129')*(1+.0225*feedback_sign)}
Cshunt rail za {v('C130')}
Bshunt rail za I={{max(0,(v(rail,za)-{vz})/.275)}}
* Duty uses the 15 V/V feedforward gain. 200 ns min-off sensitivity, without a software 1 us ceiling.
Bcmd duty 0 V={{min({1-200e-9*fclk},max(0,(v(comp)-.3)*15/max(5.5,v(vin))))}}
* If valley limiting is approached, restrict average current around valley + CCM ripple/2.
Bim ilim 0 V={{{valley}+max(0,v(vin)-v(rail))*v(duty)/(2*{winding}*{fclk})}}
Bact act 0 V={{min(v(duty),max(0,v(duty)+10*(v(ilim)-i(Lpower))))}}
Bsw pwm 0 V={{v(act)*v(vin)}}
Bin vin 0 I={{v(enabled)*v(act)*i(Lpower)+.010*v(vin)/(1+v(vin))}}
Sdrive pwm drive enabled 0 run_sw
.model run_sw SW(Ron=.001 Roff=1e10 Vt=.5 Vh=.05)
Rloss drive sw {resistance(parts,.15 if cold else .4 if hot else .25)}
Dfree 0 sw dbody
Dreturn sw vin dbody
.model dbody D(Is=100p N=1.2 Rs=.04)
Lpower sw wind {winding}
Rdcr wind senseplus {dcr}
Rmeasurement senseplus rail {v('R142')}
* Effective threshold offset combines shunt, reference, amplifier and comparator errors.
Bcurrent amp 0 V={{min(v(clock)-.05,max(.01,200*v(senseplus,rail)))}}
Ramp amp amp2 1k
Camp amp2 0 {0.5e-9 if hot else 5e-9}
Rfilter amp2 filt {v('R145')}
Cfilter filt 0 {v('C142')}
* Push-pull comparator supplies current to FB through D123 and R146.
Blevel trip 0 V={{{threshold+sense_error}}}
Ssource clock cout filt trip csw
Bsink cout 0 I={{v(cout)*(.5+.5*tanh((v(trip)-v(filt))/.002))/75}}
.model csw SW(Ron=75 Roff=1e10 Vt=0 Vh=.002)
Dfeedback cout inj dsignal
.model dsignal D(Is={.0004/math.expm1(diode_v/.0362)} N=1.4 Rs=5 Cjo=3p)
Rinject inj fb {v('R146')}
* U129 limits charge on compensation while SS is at ground or below the startup threshold.
Vstartref vstart 0 {startref+(.003 if hot else -.003 if cold else 0)}
Sstart clock startbias vstart ss csw
Sstartlo startbias 0 ss vstart csw
Rstart0 startbias 0 1Meg
Dbias startbias startinj dsignal
Rstart startinj fb {v('R149')}
Ccer rail 0 {cout}
Rdamping rail polyfeed {v('R174')}
Rpoly polyfeed n1 {esr}
Lpoly n1 n2 {100e-9 if cold else 15e-9}
Cpoly n2 0 {poly}
Rdamping2 rail polyfeed2 {v('R175')}
Rpoly2 polyfeed2 n1b {esr}
Lpoly2 n1b n2b {100e-9 if cold else 15e-9}
Cpoly2 n2b 0 {poly*v('C148')/v('C131')}
Raux rail aux .10
Caux aux 0 {outaux}
Rgps rail gps .10
Cgps gps 0 {v('C401')*frac}
Vbank connect 0 PWL(0 0 6.099m 0 6.1m {bank})
Bbank rail bank I={{v(connect)*(v(rail)-v(bank))/.15}}
Cbank bank 0 {v('C162')*.8+11e-6}
Rbleed bank 0 1e12
* Connect an initially rail-tracking bank for the precharged case.
Bpre 0 bank I={{(1-v(connect))*max(0,v(rail)-v(bank))/.02}}
Vtarget target 0 PWL(0 {initial} 6m {initial} 6.001m {load} 8m {load} 8.001m {initial} 9m {initial} 9.001m {load})
Bload rail 0 I={{v(target)*max(0,min(1,v(rail)/4.5))}}
{sync_network}.options method=gear reltol=.0001 abstol=1n
.tran .25u 42m 0 .75u uic
.save v(rail) v(vin) v(en) v(enabled) v(ss) v(ref) v(comp) v(fb) i(Lpower) v(duty) v(act) v(rail,za)
.control
set wr_singlescale
set wr_vecnames
run
linearize
wrdata wave.dat v(rail) v(vin) v(enabled) v(ss) v(comp) v(fb) i(Lpower) v(duty) v(act) v(rail,za)
quit
.endc
.end
"""
def tracking_clamp(src, reference):
    """Account for soft-start clamp current entering the macro's 1 kΩ feedback input."""
    original = next(row for row in src.splitlines() if row.startswith('Bdis ss 0 '))
    external = f"""Bdis ss 0 I={{(1-v(enabled))*v(ss)/11+max(0,v(ss)-{reference})/10000}}
Btrack ss fbea I={{max(0,v(ss)-v(fbea)-.135)/2}}
Rinput fbea fb 1k"""
    if src.count('40840704*(v(ref)-v(fb))') != 1:
        raise ValueError('feedback input model changed')
    return src.replace(original,external,1).replace('40840704*(v(ref)-v(fb))','40840704*(v(ref)-v(fbea))',1)

def deck(parts,source,floor,load,initial,bank,corner,css=None,divider_corner=0):
    result=_deck(parts,source,floor,load,initial,bank,corner,css,divider_corner)
    if 'R137' in getattr(parts,'unfitted',()):
        result,count=re.subn(r'^Rassist clock ss [^\n]+\n','',result,flags=re.M)
        if count!=1:raise ValueError('missing startup resistor location')
        return tracking_clamp(result,.792 if corner=='cold' else .808 if corner=='hot' else .8)
    return result

def run(args):
    args.out.mkdir(parents=True,exist_ok=True)
    parts=read(args.xml);verify(parts,json.loads(args.contract.read_text()))
    src=deck(parts,args.source,args.floor,args.load,args.initial,args.bank,args.corner,args.css)
    (args.out/'board.cir').write_text(src)
    with (args.out/'sim.log').open('w') as f:
        subprocess.run([args.spice,'-b','board.cir'],cwd=args.out,stdout=f,stderr=subprocess.STDOUT,timeout=180,check=True)
    log=(args.out/'sim.log').read_text(errors='replace')
    if re.search('aborted|timestep too small|Error:',log,re.I) or 'Data Rows' not in log:raise RuntimeError(str(args.out)+': incomplete transient')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ['xml','contract','out']:p.add_argument(k,type=Path)
    for k,default in [('source',16),('floor',6),('load',.99),('initial',.15),('bank',0),('css',None)]:p.add_argument('--'+k,type=float,default=default)
    p.add_argument('--corner',default='nominal',choices=['nominal','cold','hot'])
    p.add_argument('--spice',default='ngspice');run(p.parse_args())
