"""Test rectification and lower-gate alternatives on the same low-line and high-line regulator inputs."""
import argparse,hashlib,itertools,json,math,re,shutil
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from gate_network_windows import solve

def rectifier(original):
    deck=original
    def rep(pattern,new):
        nonlocal deck
        deck,n=re.subn(pattern,lambda m:new,deck,flags=re.M);assert n==1,pattern
    # Retain an open measurement branch for the common channel audit.
    rep(r'^Slower .*$', 'Slower sw ls ls ls open_audit')
    rep(r'^\.model lower_channel .*$', '.model open_audit SW(Ron=1 Roff=1e12 Vt=10 Vh=.1)')
    vt=8.617333262e-5*(273.15+25);n=1.20
    rs=(.94-.84-n*vt*math.log(2))/3
    iss=3/math.expm1((.84-3*rs)/(n*vt))
    rep(r'^Dl ls sw body$',f'Dl ls sw rect\n.model rect D(Is={iss:.12g} N={n} Rs={rs:.12g} CJO=350p M=.40 VJ=.65 BV=100 IBV=1u Tnom=25)')
    rep(r'^Rgl lo gl 1.7$','Rdummy gl ls 1\nClo_pin lo 0 10p')
    for k in ('Cgl','Cgdlo','Cdslo'):rep(r'^'+k+' .*$',f'* {k} removed with low-side MOSFET')
    rep(r'^\.save (.*)$',re.search(r'^\.save .*$',deck,re.M)[0]+' @dl[id]')
    rep(r'^wrdata .*$',re.search(r'^wrdata .*$',deck,re.M)[0].replace(' v(gh,sw) v(gl,ls)',' @dl[id] v(gh,sw) v(gl,ls)'))
    return deck

def run(a):
    specs=[('weak-high','powered/lost-high','7.8-3.333-3.465-0.503-0.16-0.99-420'),('light','clock/locked','16-3.3-3.3-0.503-0.04-0.15-420'),('heavy','clock/locked','8-3.267-3.135-0.503-0.16-0.99-420')]
    outputs=[]
    def one(item):
        label,group,case,option,step=item;src=a.root/('balanced-'+group)/case;raw=(src/'trial.cir').read_text()
        assert 'Rparallel rail fb 69800.0' in raw
        if option=='rectifier':deck=rectifier(raw)
        else:
            ex=a.templates/(option+'-PMEG4010CEJ-Q-max')/'edge.cir';edge=ex.read_text()
            gate=edge[edge.index('Rrise lo padgate '):edge.index('.options ')].replace('.temp 25\n','')
            assert raw.count('Rgl lo gl 1.7')==1;deck=raw.replace('Rgl lo gl 1.7','Rgl padgate gl 1.7').replace('.options ',gate+'.options ')
        d=a.out/'input'/option/case;d.mkdir(parents=True,exist_ok=True);(d/'trial.cir').write_text(deck)
        for name in ('.spiceinit','vendor.lib'):shutil.copyfile(src/name,d/name)
        dest=a.out/('gear-'+str(step))/option/case
        r=solve(d,dest,0.,step,'gear',a.spice);r.update(option=option,fixture=label,source_sha256_before_edits=hashlib.sha256(raw.encode()).hexdigest());return r
    jobs=[(*s,opt,step) for s,opt,step in itertools.product(specs,a.options,a.steps) if s[0] in a.cases]
    with ThreadPoolExecutor(a.jobs) as pool: rows=list(pool.map(one,jobs))
    (a.out/'cases.json').write_text(json.dumps(rows,indent=2)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('root','templates','out'):p.add_argument(k,type=Path)
    p.add_argument('--options',nargs='+',required=True);p.add_argument('--cases',nargs='+',default=['weak-high','light','heavy']);p.add_argument('--steps',nargs='+',type=float,default=[2]);p.add_argument('--spice',default='ngspice');p.add_argument('--jobs',type=int,default=2);run(p.parse_args())
