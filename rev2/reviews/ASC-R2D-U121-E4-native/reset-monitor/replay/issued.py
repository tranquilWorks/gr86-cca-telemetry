"""Replay the issued load and tolerance rows against the averaged E4.11 native circuit."""
import argparse
import csv
import gzip
import hashlib
import json
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from channel_loss import resistance
from averaged import deck
from native import read, verify, value

HASHES={'main':'d36b84aecce3cf542226d480ce74bf924da38eff6e58e064ed32ba40920bf9e7','timing':'8423ca1b07047907bb653e4ef5ed9786f132ae7582f714172313dec89991e299'}

def fixture(parts,r):
    v=lambda ref:value(parts,ref)
    n=lambda key:float(r[key])
    profile='cold' if n('reference_V')<1.2 else 'hot'
    source=n('source_V'); load=n('step_A'); initial=.15 if load==.99 else .6
    src=deck(parts,source,source,load,initial,0,profile)
    # A 470 milliohm source is external to R110. The issued stimulus ramps up in 1 ms.
    src=re.sub(r'(?m)^Vsrc .*',f'Vsrc ext 0 PWL(0 0 1m {source})\nRsource ext src .47',src)
    def elem(name,num):
        nonlocal src
        src,count=re.subn(r'(?mi)^('+name+r'\s+\S+\s+\S+)\s+[^\n]+',lambda m:m[1]+' '+str(num),src)
        if count!=1:raise ValueError(name)
    cf=n('C_fraction')
    winding=v('L121')*n('L_fraction')
    used=v('L121')*(.72 if profile=='cold' else 1.2)
    src=src.replace(f'/(2*{used}*',f'/(2*{winding}*')
    elem('Lpower',winding);elem('Rdcr',.037*n('coil_DCR_ohm')/.0165)
    elem('Ccer',sum(v(k) for k in ('C127','C128','C149','C150'))*cf);elem('Cin',sum(v(k) for k in ('C121','C122','C123','C129'))*cf)
    elem('Caux',sum(v(k) for k in ('C1401','C1402','C1408'))*cf);elem('Cgps',v('C401')*cf)
    for suffix in ('','2'):
        elem('Cpoly'+suffix,n('poly_uF')*1e-6*v('C148' if suffix else 'C131')/220e-6);elem('Rpoly'+suffix,n('poly_ESR'));elem('Lpoly'+suffix,n('loop_nH')*1e-9)
    elem('Rloss',resistance(parts,n('switch_ohm')))
    elem('Rcomp',v('R124')*(1+.0225*n('RA_sign')))
    elem('Ccomp',v('C125')*{-1:.65,0:1,1:1.25}[n('CA_sign')])
    elem('Chf',v('C126')*(1+.05*n('CB_sign')));elem('Cshunt',n('shunt_cap_nF')*1e-9*(v('C130')/1e-8))
    # The old catch-diode axis becomes a sweep of body-diode V_F at 1 A.
    sat=1/__import__('math').expm1((n('diode_V')-.04)/.03104)
    src=src.replace('D(Is=100p N=1.2 Rs=.04)',f'D(Is={sat} N=1.2 Rs=.04)')
    # The clocked converter has no RON. For timing rows vary its clock over a
    # free-run study range. Never infer individual switching periods from this deck.
    clk={.85:904000,1:847500,1.15:830500}[n('ton_scale')]
    src=src.replace('847500',str(clk)).replace('0.8305,',str(1-200e-9*clk)+',')
    vz=2.49 if profile=='cold' else 2.51
    delay=n('shunt_delay_us')*1e-6
    if delay:
        # First threshold crossing latches a timer. Its state remains set for the rest of the run.
        src=src.replace('Bshunt rail za I={max(0,',f'''Czt zt 0 1u
Bzt 0 zt I={{(v(rail,za)>{vz} || v(zt)>.0001) ? max(0,1-v(zt)/1.001)*1u/{delay/6.90875478} : 0}}
Bshunt rail za I={{(v(zt)>.999999)*max(0,''')
    rate=n('slew_us')*1e-6 or 1e-9
    src=re.sub(r'(?m)^Vtarget .*',f'Vtarget target 0 PWL(0 {initial} .006 {initial} {.006+rate} {load} .008 {load} {.008+rate} {initial})',src)
    iscc=r['model']=='constant_current'
    src=re.sub(r'(?m)^Bload rail .*',"Bload rail 0 I={v(target)*"+("(time<.0058 ? max(0,v(rail)/5) : 1)" if iscc else "max(0,v(rail)/5)")+"}",src)
    b=n('bank_ohm');kind=r['bank_start']
    start,end=src.index('Vbank connect'),src.index('Vtarget')
    bank=''
    if b:
        starttime=.0058 if kind=='precharged' else .0061
        slew=.01157*(.5 if kind=='controlled_fast' else 2)
        avail='v(rail)' if not kind.startswith('controlled') else f'min(v(rail),max(0,(time-.0066)/{slew}))'
        bank=f'Cbank bank 0 {v("C162")*.8+11e-6}\nRbleed bank 0 1e12\nBbank rail bank I={{(time>={starttime})*({avail}-v(bank))/{b}}}\n'
        if kind=='precharged':bank+='Bpre 0 bank I={(time<.0058)*(v(rail)-v(bank))/.02}\n'
    src=src[:start]+bank+src[end:]
    stop=.130 if kind.startswith('controlled') else .009
    src=src.replace('.tran .25u 42m 0 .75u',f'.tran .25u {stop} 0 .75u')
    shunt=next(line for line in src.splitlines() if line.startswith('Bshunt rail za I='))
    src=src.replace(shunt,shunt+'\nBmonitor zcurrent 0 V='+shunt.partition(' I=')[2])
    src=src.replace('v(duty) v(act) v(rail,za)','v(duty) v(act) v(rail,za) v(zcurrent)')
    return src,stop,clk,vz

AWK="""BEGIN{lo=99;sh=99;ilow=99;vinlo=99;} NR>1{t=$1;en=$4>.5;
if(en&&!last)starts++;if(!en&&last)stops++;last=en;
if(t<.006&&$2>initial)initial=$2;if($2>whole)whole=$2;
if($8<ilow)ilow=$8;if($8>ihigh)ihigh=$8;
if(t>=.006){if($2<lo)lo=$2;if($2>hi)hi=$2;if($3<vinlo)vinlo=$3;z=1000*$12;if(z<sh)sh=z}
if(NR>2&&en&&$9-$10>.001){len+=t-prev;if(len>lim)lim=len}else len=0;prev=t}
END{if(t<end-1e-6)exit 2;print initial,lo,hi,whole,ilow,ihigh,sh,vinlo,starts,stops+0,lim*clk}"""
FIELDS='startup_peak_V reg_min_V reg_max_V whole_peak_V winding_min_A winding_max_A min_shunt_mA min_local_V starts stops limited_clock_equivalents'.split()

def simulate(item,args):
    key,(src,stop,clk,vz)=item;out=args.work/key;out.mkdir(parents=True,exist_ok=True)
    f=out/'board.cir';f.write_text(src)
    z=subprocess.run([args.spice,'-b',f.name],cwd=out,capture_output=True,timeout=180)
    log=z.stdout+z.stderr;(out/'run.log').write_bytes(log)
    if z.returncode or b'Data Rows' not in log or re.search(rb'aborted|timestep too small|^Error:',log,re.I|re.M):return key,['incomplete']+['']*(len(FIELDS)+1)
    m=subprocess.check_output(['awk','-v',f'end={stop}','-v',f'clk={clk}','-v',f'vz={vz}',AWK,'wave.dat'],cwd=out,text=True).split()
    pk,lo,hi,whole,ineg,ipos,sh,vin,ns,ne,lim=map(float,m)
    ok=pk<=5.1 and lo>=4.9 and hi<=5.1 and whole<=5.1 and max(abs(ineg),abs(ipos))<3.7 and sh>=.120 and ns==1 and ne==0 and lim<128
    # All cases retain their exact input deck. Keep raw waves for a separate limiting replay.
    (out/'wave.dat').unlink()
    return key,['complete',*m,int(ok)]

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    for field in ['xml','contract','issued_directory','work']:ap.add_argument(field,type=Path)
    ap.add_argument('--spice',default='ngspice');ap.add_argument('--jobs',default=8,type=int);args=ap.parse_args()
    parts=read(args.xml);verify(parts,json.loads(args.contract.read_text()));args.work.mkdir(parents=True,exist_ok=True)
    cases={};idx=[]
    for name,sha in HASHES.items():
        path=args.issued_directory/(name+'.csv')
        if hashlib.sha256(path.read_bytes()).hexdigest()!=sha:raise ValueError('Unknown source '+str(path))
        with path.open() as handle:
            for i,row in enumerate(csv.DictReader(handle),1):
                src,stop,clk,vz=fixture(parts,row);key=hashlib.sha256(src.encode()).hexdigest();cases[key]=(src,stop,clk,vz)
                idx.append([name,i,row['bank_start'],key])
    print(f'{len(idx)} issued rows; {len(cases)} distinct fitted averaged decks',flush=True)
    with ThreadPoolExecutor(args.jobs) as pool:results=dict(pool.map(lambda v:simulate(v,args),cases.items()))
    with (args.work/'issued.csv').open('w') as handle:
        w=csv.writer(handle,lineterminator='\n');w.writerow(['source','source_row','bank','deck_sha256','solve',*FIELDS,'averaged_screen'])
        for row in idx:w.writerow(row+results[row[-1]])
