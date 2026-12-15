"""Exercise the fitted E9 network in ngspice. No licensed receiver model required."""
import csv, itertools, math, os, re, subprocess, tempfile
from pathlib import Path
import xml.etree.ElementTree as ET

here=Path(__file__).resolve().parent
root=here.parents[1]

def contract():
    tree=ET.parse(root/'checks/native.xml')
    wires={(p.get('ref'),p.get('pin')):n.get('name') for n in tree.findall('.//nets/net') for p in n}
    for net,points in {'/GPS/VBACKUP':'U401.4 R412.2 C406.1','/GPS/GPS_STORE':'R412.1 C407.1',
                       'GND':'C406.2 C407.2 TP405.1','GPS_3V3':'U401.1 TP404.1','GPS_PPS_RAW':'TP403.1'}.items():
        for point in points.split():
            assert wires[tuple(point.split('.'))]==net
    with (root/'assembly/sourcing.csv').open() as f:
        parts={r:x['MPN'] for x in csv.DictReader(f) for r in x['refs'].split()}
    for r,mpn in {'C407':'FMR0H104ZF','C406':'GCM188R71H104KA57D','R412':'CRCW0603100RFKEA','U401':'PA1616D'}.items():
        assert parts[r]==mpn

def trial(params,intervals,tmp):
    rail,vf,cap,esr,ua,sense=params
    drain=ua*1e-6
    pwl=[]
    t=0
    core=0
    resistance=470+sense+esr
    for on,pause in intervals:
        off=t+on
        end=off+pause
        pwl.extend([f'{t} 0 {t+1e-5} {rail} {off-1e-5} {rail} {off} 0'])
        target=rail-vf-drain*470
        core=target+(core-target)*math.exp(-on/(cap*resistance))
        core=max(0,core-drain*pause/cap)
        t=end
    pwl=' '.join(pwl)
    step=min(.5,end/1000)
    text=(here/'e9.cir').read_text()
    for k,v in locals().copy().items():
        if '@'+k in text:text=text.replace('@'+k,str(v))
    assert '@' not in text
    f=tmp/'run.cir'
    f.write_text(text)
    out=subprocess.run([os.environ.get('NGSPICE','ngspice'),'-n','-b',str(f)],cwd=tmp,
                       capture_output=True,text=True,check=True).stdout
    def value(key):
        m=re.search('^'+key+r'\s*=\s*([-+0-9.eE]+)',out,re.M)
        if not m:raise ValueError(out[-1200:])
        return float(m[1])
    end_v,minimum,peak=map(value,['last_v','lowest_v','peak_a'])
    simple=max(0,core-drain*(sense+esr))
    # Independent 1-pole comparison above the modeled depletion region.
    if simple>.05:assert abs(end_v-simple)<.001,(params,intervals,end_v,simple)
    return [end_v,minimum,peak*1000,simple,minimum>=2]

profiles={'first':[(2,10)],'repeat':[(2,10)]*5,'pit':[(300,1800)],
          'precharged_crank':[(300,10)]+[(2,10)]*4,'brief_stop':[(300,300)]}
cases={'nominal':(3.3,.30,.10,50,28,100),'slow':(3.15,.50,.18,100,28,101),
       'cold':(3.15,.50,.056,200,45,101),'hot_aged':(3.15,.35,.06,100,75,101),
       'high':(3.465,.15,.08,10,18,99),'drain_stress':(3.3,.30,.10,50,168,100)}
def generate():
    yield from ((k,p,c) for k,c in cases.items() for p in profiles)
    for c in itertools.product([3.15,3.3,3.465],[.15,.30,.50],[.056,.08,.1,.18],[10,50,200],[18,28,45,75,168],[99,101]):
        yield 'grid','pit',c

if __name__=='__main__':
    contract()
    with tempfile.TemporaryDirectory() as d, (here/'results.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow('case profile supply_V drop_V effective_F ESR_ohm total_uA R412_ohm end_V final_outage_min_V peak_mA RC_end_V retained'.split())
        for name,p,c in generate():
            w.writerow([name,p,*c,*trial(c,profiles[p],Path(d))])
