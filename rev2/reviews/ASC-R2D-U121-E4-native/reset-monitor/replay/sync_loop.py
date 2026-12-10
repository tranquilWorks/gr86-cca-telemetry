"""Sweep the SYNCOUT filter loading with the existing 32 compensation and 133,120 output-stage corners."""
import argparse,cmath,csv,gzip,hashlib,itertools,json,subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from native import read,value,verify
from stability import F,S,A

def run(a):
    parts=read(a.xml);verify(parts,json.loads(a.contract.read_text()));v=lambda n:value(parts,n)
    switches = tuple(parts[r][1] for r in ('Q121','Q122'))
    if switches == ('BUK9M43-100EX','BUK9M120-100EX'):
        # Full channel-resistance envelope and duty-to-voltage gain sensitivity.
        corner_args = ['.035','.340',str(a.modulator_scale)]
    elif switches == ('BUK9M60-100LX',)*2 and a.modulator_scale==1: corner_args = []
    else: raise ValueError('uncharacterized channel or modulator gain')
    for ref,pair in {'R184':('5V_SYNC_OUT','5V_RIPPLE_RAMP'),'C183':('5V_RIPPLE_RAMP','GND'),'C184':('5V_RIPPLE_RAMP','5V_RIPPLE_AC'),'R185':('5V_RIPPLE_AC','5V_FB')}.items():
        assert tuple(parts[ref][2][i] for i in ('1','2'))==pair
    assert parts['U121'][2]['7']=='5V_SYNC_OUT'
    a.out.mkdir(parents=True,exist_ok=True);exe=(a.out/'loop_grid').resolve()
    subprocess.run(['c++','-O3','-std=c++17',str(Path(__file__).with_name('loop_grid.cpp')),'-o',str(exe)],check=True)
    profiles=list(itertools.product([.9775,1.0225],[.65,1.25],[.95,1.25],[.945,1.055],[.9775,1.0225]))
    base=[v(k) for k in ('R124','C125','C126','C138','R133')]
    vals=[v('L121'),v('R142'),v('C131'),sum(v(k) for k in ('C127','C128','C149','C150')),v('C401'),sum(v(k) for k in ('C1401','C1402','C1408')),v('C162')*.8+11e-6,v('R174')]
    valuefile=a.out/'values.dat';valuefile.write_text(' '.join(map(str,vals)))
    def test(item):
        index,scales=item;folder=a.out/str(index);folder.mkdir(exist_ok=True);ctrl=folder/'controller.dat';stage=folder/'stages.csv'
        r,c,cap,rs=[v(k)*scale for k,scale in zip(('R184','C183','C184','R185'),scales)]
        with ctrl.open('w') as out:
            for xs in profiles:
                rc,cc,ch,cf,rf=[x*y for x,y in zip(base,xs)]
                for f,s,amp in zip(F,S,A):
                    yi=1/(v('R122')+1/(1/.275+1/v('R129')+s*v('C130')))+1/(v('R135')+v('R150'))+1/v('R171')+1/(rf+1/(s*cf))
                    yf=1/(rc+1/(s*cc))+s*ch
                    gd=sum(1/v(k) for k in ('R123','R132','R136','R172','R173'))
                    ea=(amp-5*yf)/(1+5*(yf+1/(v('R141')+1/(s*v('C140')))))
                    g=1/r;yc=s*c;gi=1/(rs+1/(s*cap));beta=gi*(g+yc)/(g+yc+gi)
                    h=ea*yi/(yi+gd+(1+ea)*yf+beta)*cmath.exp(-s*(.5/830507.8+150e-9))
                    print(f,h.real,h.imag,file=out)
        result=subprocess.check_output([str(exe),str(ctrl),str(valuefile),str(stage),'0',*corner_args],text=True).split()
        answer=dict(index=index,passive_scales=scales,rows=int(result[0]),failures=int(result[1]),phase_deg=float(result[2]),gain_dB=float(result[3]),stage_table_sha256=hashlib.sha256(stage.read_bytes()).hexdigest())
        (folder/'summary.json').write_text(json.dumps(answer,indent=2)+'\n')
        return answer
    scales=list(itertools.product((.99,1.01),(.95,1.05),(.95,1.05),(.99,1.01)))
    with ThreadPoolExecutor(a.jobs) as pool:allrows=list(pool.map(test,enumerate(scales)))
    (a.out/'summary.json').write_text(json.dumps({'total':sum(x['rows'] for x in allrows),'failures':sum(x['failures'] for x in allrows),'minimum_phase_deg':min(x['phase_deg'] for x in allrows),'minimum_gain_dB':min(x['gain_dB'] for x in allrows),'channel_and_gain_arguments':corner_args,'corners':allrows},indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('xml','contract','out'):p.add_argument(n,type=Path)
    p.add_argument('--jobs',type=int,default=6)
    p.add_argument("--modulator-scale",type=float,choices=[.87,1.,1.13],default=1.)
    run(p.parse_args())
