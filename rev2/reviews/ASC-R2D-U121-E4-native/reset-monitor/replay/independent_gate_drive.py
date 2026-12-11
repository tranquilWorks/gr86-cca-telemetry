"""Screen a floating upper driver with its own diode and reservoir, independently of the controller bootstrap."""
import argparse,hashlib,json,re,shutil
from pathlib import Path
def bind(a):
    f=a.src/'trial.cir';s=f.read_text()
    assert 'Dexternal_boot vcc bst dout' in s and 'Rgh highgatepad gh ' in s
    # Capacitor charging current and output source/sink currents flow in the external circuit.
    # rdriver is the finite output pull-up/sink model; propagation and UVLO are sensitivities.
    lines=[
      f'Rinput_ho ho ucc_in 47','Cinput_ho ucc_in sw 10p','Rpull_ucc ucc_in sw 100k',
      'Ducc_vcc vcc drive_diode dout',f'Lcharge_ucc drive_diode drive_land {a.nh:g}n','Rcharge_ucc drive_land drvdd .10',
      'Rcap_ucc drvdd vcap .045',f'Lcap_ucc vcap cpin {a.nh:g}n',f'Cgate_reserve cpin sw {a.cap:g}n IC=7.7',
      'Iucc_idle drvdd sw 1m','Cdr_pin drvdd sw 35p','Rleak_drvdd drvdd sw 10Meg',
      'Bureq initial_ctl 0 V={.5+.5*tanh((v(ucc_in,sw)-1.6)/.10)}',
      'Rtgate initial_ctl ctl_slew 1k',f'Ctg ctl_slew 0 {a.delay/0.693147:g}p IC=0',
      'Bdrive_state duty_gate 0 V={(.5+.5*tanh((v(ctl_slew)-.5)/.10))*(.5+.5*tanh((v(drvdd,sw)-4.5)/.05))}',
      f'Bdrv_src drvdd drvout I={{v(drvdd,drvout)*v(duty_gate)/{a.rup:g}}}',
      f'Bdrv_snk drvout sw I={{v(drvout,sw)*(1-v(duty_gate))/{a.rdown:g}}}',
      f'Rexternal_high drvout highgatepad {a.gate:g}','Cdrive_out drvout sw 15p']
    s,n=re.subn(r'^Rexternal_high ho highgatepad .*$',lambda _: '\n'.join(lines),s,flags=re.M);assert n==1
    s='\n'.join(x+' v(drvdd,sw) v(drvout,sw) v(duty_gate)' if x.startswith(('.save ','wrdata ')) else x for x in s.splitlines())+'\n'
    a.out.mkdir(parents=True,exist_ok=True);(a.out/'trial.cir').write_text(s);shutil.copyfile(a.src/'vendor.lib',a.out/'vendor.lib')
    params={k:v for k,v in vars(a).items() if k not in ('src','out')};params.update(candidate='UCC27517A-Q1',upstream_deck_sha256=hashlib.sha256(f.read_bytes()).hexdigest(),deck_sha256=hashlib.sha256(s.encode()).hexdigest())
    (a.out/'binding.json').write_text(json.dumps(params,indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('src','out'):p.add_argument(n,type=Path)
    for n in ('gate','delay','cap','nh','rup','rdown'):p.add_argument('--'+n,type=float,required=True)
    bind(p.parse_args())
