"""Restart with the fitted U152 divider, reverse blocking, and reset of its CT ramp."""
import argparse,csv,itertools,json,subprocess,re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from native import read,value,verify
from averaged import deck
def trial(case,parts,args):
    supply,profile,rate,loaded=case;v=lambda k:value(parts,k)
    out=args.work/('-'.join(map(str,case)));out.mkdir(parents=True,exist_ok=True)
    src=deck(parts,supply,6,.99,.15,0,profile)
    start=src.index('Vbank connect');stop=src.index('Vtarget',start)
    up,down={'cold':(.65,.56),'hot':(.75,.64),'nominal':(.7,.6)}[profile]
    # Cap current flows only from VIN to bank. The pre-regulator load remains on TP122.
    # Discharge alternatives represent the separate 3.3 V converter while U152 is off.
    src=src[:start]+f'''Riso1 rail isoen {v('R162')}
Riso2 isoen 0 {v('R163')}
Siso logic ison isoen 0 iso_sw
Riso ison 0 100k
.model iso_sw SW(Ron=.01 Roff=1e12 Vt={(up+down)/2} Vh={(up-down)/2})
Ctimer tmr 0 1
Btim 0 tmr I={{v(ison)-max(0,v(tmr)-.14)*1e5-(1-v(ison))*v(tmr)/10u}}
Bbank rail bank I={{v(ison)*max(0,min(v(rail)-v(bank),(v(tmr)-.0005)/{.01157*rate*v('C159')/33e-9}-v(bank)))/.15}}
Cbank bank 0 {v('C162')*.8+11e-6}
Rbleed bank 0 {loaded}
'''+src[stop:]
    src=src.replace('42m {source}', '130m {source}').replace('.tran .25u 42m','.tran .25u 130m')
    src=src.replace('v(duty) v(act) v(rail,za)','v(duty) v(act) v(rail,za) v(bank) v(ison)')
    (out/'board.cir').write_text(src)
    r=subprocess.run([args.spice,'-b','board.cir'],cwd=out,capture_output=True,timeout=160)
    if r.returncode or b'Data Rows' not in r.stdout or b'aborted' in r.stderr+r.stdout:raise ValueError(out)
    data=subprocess.check_output(['awk','-v','vz='+str({'cold':2.49,'nominal':2.5,'hot':2.51}[profile]),'-f',str(Path(__file__).with_name('metrics.awk').resolve()),'wave.dat'],cwd=out,text=True).strip().split(',')
    end=subprocess.check_output(['tail','-1','wave.dat'],cwd=out,text=True).split()
    if abs(float(end[0])-.130)>1e-6:raise ValueError('short reservoir solve')
    return [*case,*data[:4],data[9],data[10],data[-1],end[-2],end[-1]]
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    for k in ['xml','contract','work']:ap.add_argument(k,type=Path)
    ap.add_argument('--jobs',type=int,default=4);ap.add_argument('--spice',default='ngspice');a=ap.parse_args()
    parts=read(a.xml);verify(parts,json.loads(a.contract.read_text()))
    for ref,pins in {'U152':{'4':'3V3_ISO_ENABLE','6':'3V3_ISO_CT','9':'3V3_VIN'},'C162':{'1':'3V3_VIN'},'C159':{'1':'3V3_ISO_CT'},'R162':{'1':'+5V','2':'3V3_ISO_ENABLE'},'R163':{'1':'3V3_ISO_ENABLE','2':'GND'}}.items():
        if any(parts[ref][2][k]!=v for k,v in pins.items()): raise ValueError(ref)
    cases=itertools.product([8,9.5,16],['cold','hot'],[.5,2],[100,1e6])
    with ThreadPoolExecutor(a.jobs) as pool:rows=list(pool.map(lambda c:trial(c,parts,a),cases))
    with (a.work/'reservoir.csv').open('w') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow('source_V profile CT_time_scale bank_bleed_ohm start_peak_V reg_min_V reg_max_V whole_peak_V recover_min_V recover_max_V limited_cycles_estimate final_bank_V final_U152_enable'.split());w.writerows(rows)
