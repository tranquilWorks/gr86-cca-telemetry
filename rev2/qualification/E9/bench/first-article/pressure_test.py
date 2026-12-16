"""Synthetic paired ADC through the compiled logger model and production inspection CLI."""
import csv,io,subprocess,json,hashlib
from pathlib import Path

def vectors(folder,run,station,evidence,cli):
    source=evidence.parents[1]/'firmware-source/firmware/rev1/cca_telemetry/src'
    program=r"""
#include "oil_model.h"
#include <cstdio>
#include <initializer_list>
int main(){
    oil::Calibration cal;
    for(auto k:{&cal.signal,&cal.excitation}){
        k->points=3;
        if(scanf("%f%f%f%f%f",&k->raw[0],&k->raw[1],&k->volts[0],&k->volts[1],&k->maxError)!=5)return 1;
    }
    float x,y;
    while(scanf("%f%f",&x,&y)==2){
        auto r=oil::evaluate(x,y,cal);
        printf("%.9f %d %.8f\n",r.ratio,r.flags,r.psi);
    }
}"""
    exe=folder/'model'
    subprocess.run(['c++','-std=c++17','-I',source,'-x','c++','-','-o',exe],input=program,text=True,check=True)
    maps=station['parsed']
    def inverse(k,v):
        a,b,c,d,_=maps[k]
        return a+(v-c)*(b-a)/(d-c)
    def write(k,data):
        (folder/k).write_text(data)
        run['artifacts'][k]['sha256']=hashlib.sha256(data.encode()).hexdigest()
    plan,loom=[(folder/k).read_text() for k in ('pressure_plan','loom')]
    def encode(rows):
        f=io.StringIO()
        w=csv.DictWriter(f,list(rows[0]))
        w.writeheader()
        w.writerows(rows)
        return f.getvalue()
    rows=list(csv.DictReader(io.StringIO(loom)))
    bound=run['measured_bounds']
    write('pressure_plan',json.dumps(dict(json.loads(plan),limit_psi=4)))
    bound.update(installed_limit_psi=4)
    results=[]
    for ratio in (.0799,.096,.1016,.8984,.904):
        a,b=inverse('SIG',5*ratio),inverse('EXC',5)
        inp=' '.join(map(str,maps['SIG']+maps['EXC']+[a,b]))
        value,flags,out=subprocess.check_output([exe],input=inp,text=True).split()
        assert abs(float(value)-ratio)<2e-6
        invalid=ratio==.0799
        assert (flags=='4' and out=='nan') if invalid else (flags=='0' and abs(float(out)-max(0,min(150,(ratio-.1)*187.5)))<.001)
        ref=150 if ratio>.5 else 0
        i=int(ref>0)
        residual=(ratio-.1)*187.5-ref
        row=dict(rows[i],board_sig_V=round(5*ratio,6),remote_sig_V=round(5*ratio-.01,6),
                 logger_ratio=ratio,signal_adc_V=a,exc_adc_V=b,unclamped_residual_psi=round(residual,6),
                 validity=4 if invalid else 1,oil_flags=flags,indicated_psi=out if invalid else round(float(out),1))
        results.append(dict(row,compiled_ratio=value,compiled_psi=out,accepted=not invalid))
        write('loom',encode(rows[:i]+[row]+rows[i+1:]))
        bound.update(installed_error_psi=3.86875 if invalid else .4,
                     ratio_error=.000381 if ratio==.904 else .00038)
        cli(not invalid,'invalid logger pressure' if invalid else 'MANUAL REVIEW')
        if invalid:
            write('loom',encode([dict(row,validity=1,oil_flags=0,indicated_psi=0)]+rows[1:]))
            cli(False,'invalid logger pressure')
    (evidence/'pressure.csv').write_text(encode(results))
    for k,v,why in [('indicated_psi','NaN','nonfinite'),('quality',1,'invalid logger pressure'),
                    ('acquisition_us',-20000,'stale pressure'),('indicated_psi',1,'indication or residual'),
                    ('signal_adc_V',1,'fitted ADC')]:
        write('loom',encode([dict(rows[0],**{k:v})]+rows[1:]))
        cli(False,why)
    write('loom',loom)
    write('pressure_plan',plan)
    bound.update(installed_error_psi=.4,installed_limit_psi=1,ratio_error=.00038)
    print('PASS compiled oil model through CLI, 0.0799 invalid at 4 psi allowance, both clamps, stale, quality, ADC mismatch and NaN')
