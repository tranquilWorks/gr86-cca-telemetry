"""Replay the issued compensated regulator sweep with the fitted port network and measured four-layer copper."""
import argparse,csv,hashlib,itertools,json,os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from native import read,value
from rail_transfer import solve
from sensor_feedback import run as simulate

PORTS = ('J701','J702','J703','J704')
def write(p,rows):
    with p.open('w') as file:
        out=csv.DictWriter(file,fieldnames=list(rows[0]),lineterminator='\n')
        out.writeheader();out.writerows(rows)

def run(a):
    parts=read(a.board/'candidate.xml')
    required={'R1401':'RNCF0603TKY4K99','R1402':'PTFR0603B360RN9','R1403':'PTFR0603Q1K00N9',
              'R1404':'RT0603BRB0714R3L','R507':'WSL2512R0200FEA','C507':'10SVPE220M',
              'C1409':'GRM188R71E224KA88D','U1401':'TPS63070RNMR','U501':'TPS26600PWPR'}
    for ref,mpn in required.items():
        if parts[ref][1]!=mpn or ref in parts.unfitted:raise ValueError(ref)
    banks={n:sum(value(parts,r) for r,v in parts.items() if r.startswith('C') and r not in parts.unfitted
                 and r!='C507' and v[2].get('1')==n and v[2].get('2')=='GND')
           for n in ('SENSOR_REG','OIL_EFUSE_OUT','OIL_5V')}
    assert value(parts,'C507')==220e-6 or abs(value(parts,'C507')-220e-6)<1e-16
    assert parts['C1409'][2]=={'1':'SENSOR_REG','2':'EXC_FB'} and abs(value(parts,'C1409')-220e-9)<1e-16
    assert parts['R507'][2]=={'1':'OIL_EFUSE_OUT','2':'OIL_5V'} and value(parts,'R507')==.020
    g=json.loads((a.board/'geometry.json').read_text());pads=json.loads((a.board/'pads.json').read_text())
    ground=list(csv.DictReader(a.ground.open()))
    def diag(net,source):
        rows,opens=solve(g,pads,net,source,a.hot_width_fraction,a.hot_plating_mm)
        if opens:raise ValueError((net,opens))
        return {r['observation']:r['hot_mohm']*.001 for r in rows if r['observation']==r['load']}
    # Select the larger single-pin voltage drop where the physical component has parallel contacts.
    feed=max(diag('SENSOR_REG','U1401.8')[s] for s in ('U501.1','U501.2'))
    post=max(diag('OIL_EFUSE_OUT',s)['R507.1'] for s in ('U501.15','U501.16'))
    port=diag('OIL_5V','R507.2')
    z={(r['observation'],r['load']):float(r['hot_mohm'])*.001 for r in ground}
    rows=[]
    for ref in PORTS:
        ret=ref+'.2';sense='R1404.2'
        # Z is referred either to R1404.2 or to a common board reference.
        rtn=z[ret,ret] if ground[0]['source']==sense else z[ret,ret]+z[sense,sense]-2*z[ret,sense]
        rows.append(dict(port=ref,feed_ohm=feed,post_efuse_ohm=post,positive_branch_ohm=port[ref+'.1'],ground_ohm=rtn,loop_branch_ohm=port[ref+'.1']+rtn))
    a.out.mkdir(exist_ok=True,parents=True);write(a.out/'copper.csv',rows)
    worst=max(rows,key=lambda r:r['loop_branch_ohm']);copper=dict(feed_ohm_100C=feed,post_efuse_ohm_100C=post)
    jobs=list(itertools.product(('compensated',),(.35,1.),(.001,.25),(2500,10000,40000),(.5,1.),('load','release'),(176.,242.),(160.,264.),(.075,.18),(20.,120.)))
    names='variant C_fraction efuse_ohm frequency_Hz damping edge lead_nF bulk_uF series_ohm loop_nH low_V high_V settled_error_V phase_margin_deg passed'.split()
    decks=a.out/'decks';decks.mkdir(exist_ok=True);os.environ['NGSPICE']=a.spice
    def one(pair):
        i,job=pair;f=decks/(str(i)+'.cir');v=simulate(job,banks,copper,worst['loop_branch_ohm'],f)
        row=dict(zip(names,v,strict=True));row.update(index=i,port=worst['port'],deck_sha256=hashlib.sha256(f.read_bytes()).hexdigest(),remote_conservative_low_V=row['low_V']-.095,remote_conservative_high_V=row['high_V'])
        return row
    with ThreadPoolExecutor(a.jobs) as pool:results=list(pool.map(one,enumerate(jobs)))
    write(a.out/'sensor.csv',results)
    print(len(results),sum(r['passed'] and r['phase_margin_deg']>0 for r in results),min(r['low_V'] for r in results),max(r['high_V'] for r in results))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('board','ground','out'):p.add_argument(n,type=Path)
    p.add_argument('--hot-width-fraction',type=float,default=.90);p.add_argument('--hot-plating-mm',type=float,default=.020)
    p.add_argument('--spice',default='ngspice');p.add_argument('--jobs',type=int,default=4);run(p.parse_args())
