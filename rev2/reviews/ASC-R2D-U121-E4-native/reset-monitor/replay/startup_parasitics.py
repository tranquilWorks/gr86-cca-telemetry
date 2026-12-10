"""Replay vendor startup with explicit capacitor ESR and MOSFET gate resistance."""
import argparse,csv,re,subprocess,sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from vendor import generate


def run(case,a):
    resistance,gate=case
    sub=a.out/f'cap-{resistance:g}-gate-{gate:g}'
    generate(a.xml,a.contract,a.model,sub)
    deck=sub/'vendor.cir';s=deck.read_text()
    for name,pin in [('Ccc','vcc'),('Cbst','bst'),('Css','ss'),('Ccomp','comp'),('Chf','comp')]:
        s=s.replace(f'{name} {pin} ',f'R{name} {pin} {name}_in {resistance}\n{name} {name}_in ')
    s=s.replace('Shi vin sw ho sw','RgH ho gh '+str(gate)+'\nShi vin sw gh sw').replace('Slo sw ls lo ls','RgL lo gl '+str(gate)+'\nSlo sw ls gl ls').replace('Cgh ho sw','Cgh gh sw').replace('Cgl lo ls','Cgl gl ls')
    deck.write_text(s)
    command=[sys.executable,str(Path(__file__).with_name('klu.py')),str(deck),'--library',str(a.library)]
    if a.modules:command+=['--modules',str(a.modules)]
    try:
        r=subprocess.run(command,capture_output=True,timeout=a.timeout)
        log=(r.stdout+r.stderr).decode(errors='replace');code=r.returncode
    except subprocess.TimeoutExpired as e:
        log=((e.stdout or b'')+(e.stderr or b'')).decode(errors='replace');code=-1
    (sub/'run.log').write_text(log)
    abort=re.search(r'time = ([\d.+e-]+).*?trouble with node "([^"]+)',log,re.I)
    times=re.findall(r'Progress_s ([\d.+e-]+)',log)
    status='complete' if code==0 else 'timeout' if code==-1 else 'incomplete'
    measured=[re.search(r'^stdout '+k+r'\s*=\s*([^\s]+)',log,re.I|re.M) for k in ['finalv','maxv','hiccup']]
    return [resistance,gate,status,abort[1] if abort else '',abort[2] if abort else '',times[-1] if times else '',*[m[1] if m and code==0 else '' for m in measured]]


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('xml','contract','model','out','library'):p.add_argument(k,type=Path)
    p.add_argument('--modules',type=Path);p.add_argument('--timeout',type=int,default=480);a=p.parse_args()
    with ThreadPoolExecutor(2) as pool:rows=list(pool.map(lambda c:run(c,a),[(.02,1.5),(.08,3.3)]))
    with (a.out/'parasitics.csv').open('w') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow('capacitor_ESR_ohm gate_R_ohm solve abort_s reported_node last_progress_s final_V peak_V hiccup'.split());w.writerows(rows)
