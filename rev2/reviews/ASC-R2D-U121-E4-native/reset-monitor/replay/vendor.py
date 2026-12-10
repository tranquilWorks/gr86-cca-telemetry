"""Generate the unforced, discharged 8 V restart fixture for the vendor controller."""
import argparse,hashlib,json
from pathlib import Path
from supervisor import elements
from native import read,value,verify
SHA='45a489679bc53513f5b6066ca6ea99a08bcaa2127892e5fee68e5cbd478d0287'

def generate(xml,contract,model,out,running=False,line=8):
    parts=read(xml);verify(parts,json.loads(contract.read_text()));v=lambda ref:value(parts,ref)
    out.mkdir(exist_ok=True,parents=True)
    if hashlib.sha256(model.read_bytes()).hexdigest()!=SHA:raise ValueError('wrong vendor model')
    (out/'vendor.lib').write_bytes(model.read_bytes())
    (out/'.spiceinit').write_text('set ngbehavior=ps\n')
    deck=f"""E4.11 engineering schematic: unforced closed-loop restart, discharged hard-connected reservoir
.include vendor.lib
Vline in 0 pwl(0 6 2u 6 12u 8 10m 8)
Rfeed in sensed {v('R110')}
Dblock sensed vin stblock
.model stblock D(Is=4.09e-10 N=1.2 Rs=.045 Cjo=140p)
Rblockleak sensed vin 100Meg
Cin vin 0 4.5u IC=5.5
{elements(parts,'nominal',supply='clk',running=running,line=line)}
Bhy 0 en I={{10u*(.5+.5*tanh((v(en)-1.2)/.0005))}}
Vclk clk 0 3.3
Vsync sync 0 PULSE(0 3.3 1u 2n 2n 588n 1.17994u)
Rrt rt 0 {v('R121')}
Rassist clk ss {v('R137')}
Css ss 0 {v('C137')}
Ccc vcc 0 {v('C133')}
Cbst bst sw {v('C124')}
Xmain 0 bst comp en 0 0 fb ho ilim lo nc1 nc2 0 pg rt ss sw sync syncout vcc vin LM5146-Q1_TRANS
Rpg clk pg 47k
Shi vin sw ho sw gate
Slo sw ls lo ls gate
.model gate SW(Ron=.065 Roff=1e9 Vt=2.4 Vh=.1)
Dh sw vin body
Dl ls sw body
.model body D(Is=1n Rs=.035 N=1.15)
Cgh ho sw 1n
Cgl lo ls 1n
Rsh ls 0 {v('R131')}
Rlim ilim ls {v('R130')}
Lcoil sw winding {v('L121')}
Rdcr winding senseplus .037
Rmeasure senseplus rail {v('R142')}
Bam amp 0 V={{min(3.25,max(.01,200*v(senseplus,rail)))}}
Ramp amp amp2 1k
Camp amp2 0 2.5n
Rfilter amp2 filt {v('R145')}
Cfilter filt 0 {v('C142')}
Vref25 uv_ref25 0 2.5
Rtrip1 uv_ref25 thr {v('R143')}
Rtrip2 thr 0 {v('R144')}
Sia clk ia filt thr cmp
Sialo ia 0 thr filt cmp
Ria ia 0 1Meg
.model cmp SW(Ron=75 Roff=1e10 Vt=0 Vh=.002)
Dfb ia inj dsig
Rinj inj fb {v('R146')}
.model dsig D(Is=2.53e-11 N=1.4 Rs=5 Cjo=3p)
Rstart1 uv_ref25 str {v('R147')}
Rstart2 str 0 {v('R148')}
Sstart clk startbias str ss cmp
Sstartlo startbias 0 ss str cmp
Rstart0 startbias 0 1Meg
Dstart startbias stinj dsig
Rstart stinj fb {v('R149')}
Rdamp rail polyfeed {v('R174')}
Rpoly polyfeed pr .08
Cpoly pr 0 {v('C131')}
Rdamp2 rail polyfeed2 {v('R175')}
Rpoly2 polyfeed2 pr2 .08
Cpoly2 pr2 0 {v('C148')}
Co rail 0 {sum(v(k) for k in ('C127','C128','C149','C150'))*.7}
Raux rail ax .10
Caux ax 0 {sum(v(k) for k in ('C401','C1401','C1402','C1408'))*.7}
Rbank rail bank .15
Cbank bank 0 {v('C162')*.8+11e-6}
Bload rail 0 I={{.99*max(0,min(1,v(rail)/4.5))}}
Bsh rail za I={{max(0,(v(rail,za)-2.5)/.275)}}
Rbyp rail za {v('R129')}
Csh rail za {v('C130')}
Rup za fb {v('R122')}
Rfb1 fb 0 {v('R123')}
Rfb2 fb 0 {v('R132')}
Rtrim rail feed {v('R150')}
Rup2 feed fb {v('R135')}
Rlo2 fb 0 {v('R136')}
Rparallel rail fb {v('R171')}
Rlo3 fb 0 {v('R172')}
Rlo4 fb 0 {v('R173')}
Rcomp comp z {v('R124')}
Ccomp z fb {v('C125')}
Chf comp fb {v('C126')}
Cff rail ff {v('C138')}
Rff ff fb {v('R133')}
Rset clk thresh {v('R138')}
Rmonbot thresh 0 {v('R139')}
Rmon comp sense {v('R141')}
Cmon sense 0 {v('C140')}
Smon ss 0 sense thresh mon
.model mon SW(Ron={v('R140')+50} Roff=1e10 Vt=0 Vh=.002)
.options method=gear reltol=.003 abstol=1n gmin=1e-9 itl4=300
.tran 10n 6m 0 20n uic
.save v(vin) v(rail) v(comp) v(ss) v(fb) v(en) v(pg) v(xmain.hiccuptimeout) i(Lcoil)
.meas tran finalV FIND v(rail) AT=6m
.meas tran maxV MAX v(rail)
.meas tran hiccup MAX v(xmain.hiccuptimeout)
.end
"""
    (out/'vendor.cir').write_text(deck)
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    for k in ['xml','contract','model','out']:ap.add_argument(k,type=Path)
    a=ap.parse_args();generate(a.xml,a.contract,a.model,a.out)
