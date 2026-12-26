"""Stage the unmodified rearm event schedule against an explicit pad matrix."""
import csv, hashlib, os, sys
from dataclasses import replace, asdict
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path
sys.dont_write_bytecode=True
for k in ['OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS']:
    os.environ[k]='1'
from ports import HERE, Choice, network, PORTS
sys.path.insert(0,str(HERE.parent/'rearm'))
from study import precision,ranked,read,sim,require,write,assess,focus

before=sim.instrument
origbuild=sim.build
EXTRA=['delta409_mV']+['peak_'+k+'_A' for k in PORTS[:8]]

def instrument(p,s):
    src=before(p,s)
    def patch(a,b,n=1):
        nonlocal src
        require(src.count(a)==n,'bridge insertion '+a[:70])
        src=src.replace(a,b)
    def between(start,stop,text):
        patch(src[src.index(start):src.index(stop,src.index(start))],text)
    patch('struct Network {',(HERE/'bridge.hpp').read_text()+'\nstruct Network {')
    patch('    void prebias(double v)','    Bridge bridge{};\n    void prebias(double v)')
    patch('w.esr411=branch.e411;', 'w.esr411=branch.e411; w.bridge.read(branch.directory);')
    patch('std::string dest;', 'std::string dest,directory;')
    patch('dest=folder+', 'directory=folder; dest=folder+')
    between('        Source fork,hf,load;', '        // Solve with conducting', '''        y=bridge.form(h,iy,i408);
''')
    between('advance(vy,Y,cy,rbulk);','        actual415=current415;', '''residual-=bridge.advance(h,Y);
        const auto& j=bridge.current;
        const auto& v=bridge.voltage;
        vy=v[0]; currents[2]=j[0];
        v175=v[1]; currents[3]=i175=j[1];
        vyC=(bridge.c[2]*v[2]+bridge.c[3]*v[3]+bridge.c[4]*v[4])/cerY;
        v408=.5*(v[5]+v[6]);v411=v[7];
        i411=j[7]; peak411=max(peak411,abs(i411));
        pin408=bridge.gps;
        double current415=i408+j[5]+j[6]+j[7];
''')
    between('        const double remoteY=fork.node','        vg=cGPS>', '        Y=bridge.local;\n')
    between('        if(cerY>0)advance(vyC,','        err=max(err','')
    extra=','.join(f'w.bridge.{k}[{j}]' for k in ['voltage','current'] for j in range(8))
    patch('std::array<double,20>','std::array<double,36>',2)
    patch(' now={w.v411,',' now={'+extra+',w.v411,')
    patch('double peak162=0,','double delta409=0.,caps[8]{};\n    double peak162=0,')
    patch('a.e128+=dt*shunt*shunt*.04324;', '''a.e128+=dt*shunt*shunt*.04324;
                        a.delta409=max(a.delta409,1000.*abs(w.pin408-w.bridge.shifted));
                        for(int n=0;n<8;++n)a.caps[n]=max(a.caps[n],abs(w.bridge.current[n]));''')
    require(s.rms,'bank current evidence')
    patch('pg415,lateV,doneV,lastbelow,peak162,','pg415,lateV,doneV,lastbelow,delta409,'+
          ','.join(f'caps[{i}]' for i in range(8))+',peak162,')
    return src

ARMS={'pair':Choice('paired'),'solo':Choice('mixed'),'film':Choice('precision'),
      'base':Choice('paired','radial'),'old':Choice('mixed','radial'),
      'fine':Choice('paired','fine'),'shift':Choice('paired','shift'),
      'width':Choice('paired',width=.9),'single':Choice('paired',pins='far'),
      'local':Choice('paired',ret='U405'),'added':Choice('paired',term='part'),
      'esl':Choice('paired',esl=True),'pole':Choice('paired',keep_agg=True)}
for label in ['step','step2','offset','resist','edge','guard','stress','stress2','upper']:
    ARMS[label]=Choice('paired')
for label in ('plus','logic','triangle','field','floor','tall','margin'):
    ARMS[label]=Choice('paired')
ARMS['stack']=Choice('paired','fine',esl=True)
ARMS['stackfar']=Choice('paired','fine',pins='far',esl=True)
def choice(s):return ARMS[s.name.split('_')[0]]

def deck(s,p):
    z,c,r,l,a=network(choice(s),p,s)
    lines=[' '.join(format(float(x),'.17g') for x in t) for t in [*z,c,r,l,[s.quiescent]]]
    return a,'\n'.join(lines)+'\n'

def build(s,scratch,compile_cpp=True):
    prefix,d,items=origbuild(s,scratch,compile_cpp)
    totals,text=deck(s,sim.input_tps.ports(prefix,s.foil))
    (d/'paths').write_text(text)
    row,=read(d/'test.csv')
    for key,val in [('rxy','dx_mOhm'),('gpsR','gps_mOhm'),('xe','um_mOhm'),('anaR','ana_mOhm')]:
        row[key]=float(row[key])+totals[val]*.001
    write(d/'test.csv',[row])
    return prefix,d,items

def seed(prefix,d):
    return dict(**sim.seed(prefix,d),paths_sha256=hashlib.sha256((d/'paths').read_bytes()).hexdigest())

sim.LABELS+=EXTRA
sim.instrument=instrument
sim.build=build
def schedule(s):
    rows=[r[1:] for r in precision.trials(s)]
    for ph,lag in product(range(8),(0.,4.,8.,10.,11.,12.,13.,14.,15.,16.,17.,18.,20.,25.)):
        age=16100.+ph/s.primary+(ph%4)*.08
        gap=.4
        pre=3.42
        amp=.500-s.quiescent
        cap=7.332
        q=cap*(3.78-pre+.4*3.83/163.8)+(pre/163.8+.000010)*(lag+gap)
        stop=max(25.,gap+lag+q/amp)+86.
        rows.append((0,age,25.,gap,lag,q,amp,stop,cap,pre,'installed'))
    # Explicit adverse history at the same opening, and late suffix controls.
    # Keep C409=7.332 and the independent full 27.72 uC step.
    for cap in [4.1745,7.332]:
        for peak in [.500,.525]:
            for lag in [0.,25.,425.,1000.]:
                q=27.72 if cap==7.332 else cap*3.78
                amp=peak-s.quiescent
                end=.4+lag+q/amp
                rows.append((0,16100.,25.,.4,lag,q,amp,end+2010.,cap,0.,'empty'+str(int(peak*1000))))
    for i,row in enumerate(sorted(rows)):yield i,*row
sim.trials=assess.trials=schedule

def sweep(label,tag,n):
    arm=ARMS[label]
    basis={s.name:s for s in focus.selections()}
    bits=5 if arm.arm=='paired' else 0
    pick='life' if tag in ('aged','both','original') else tag
    s=basis[f'dose_{pick}_{bits}']
    opts=dict(name=f'{label}_{tag}_{n}',R415=n*.01)
    if tag in ('aged','both'):opts['esrY']=.2
    if tag=='both':opts['leakage']=.0094
    if tag=='original':opts.update(esrY=.04,leakage=.00047)
    if label=='resist':opts.update(ESR408=.120,ESR411=.180,L411=.016)
    if label=='step':opts.update(step_ns=7.5)
    if label=='step2':opts.update(step_ns=3.75)
    if label=='offset':opts.update(phase=.25)
    if label=='edge':opts.update(phase=.75)
    if label=='guard':opts.update(logic=.0043,triangle=.49)
    if label=='stress':opts.update(C408=9.89163254,ycer=9.89163254+.077,c175=7.7,C411=7.7)
    if label=='stress2':opts.update(c175=7.7,C411=7.7)
    if label in ('plus','logic','triangle','field','floor','tall','margin'):
        # Separate charging load, ripple and ageing. 7.5 ns is a time-step
        # challenge relative to the 15 ns reference on these selected rows.
        opts.update(step_ns=7.5, logic=.003 if label=='triangle' else .0043,
                    triangle=.38 if label=='logic' else .49)
        if label=='field':opts.update(phase=.25,ESR408=.120,ESR411=.180,L411=.016)
        if label=='floor':opts.update(C408=9.89163254,ycer=9.89163254+.077,c175=7.7,C411=7.7)
        if label=='tall':opts.update(phase=.75,source=8.,secondary=1090.,primary=.56)
        if label=='margin':opts.update(esrY=.05)
    if label=='upper':opts.update(ESR408=.120,ESR411=.180,L411=.016,
                                  C408=31.2,C411=34.32,ycer=31.2+.077,c175=34.32)
    return replace(s,**opts)

def plan():
    # The issued X arms and primary controller remain fixed. 'old' and
    # 'base' are the same radial reference on single and paired capacitance.
    for tag,n in product(('critical','life','aged'),(316,300,330,355,370)):
        for arm in ('base','pair','old','solo','film'):
            yield sweep(arm,tag,n)
    for tag in ('original','hot','both'):
        for arm,n in product(('pair','solo'),(300,316,370)):
            yield sweep(arm,tag,n)
    for arm in ('fine','shift','single','esl','width','added','pole','local',
                'step','step2','resist','stress','stress2','upper','guard',
                'offset','edge','stack','stackfar'):
        for tag,n in [('critical',316),('life',300),('aged',370)]:
            yield sweep(arm,tag,n)
    for tag,n in [('critical',309),('critical',318),('life',309),('aged',362)]:
        for arm in ('base','pair'):yield sweep(arm,tag,n)

    for arm,n in product(('plus','logic','triangle','field','floor','tall','margin'),(300,330,370)):
        yield sweep(arm,'life',n)
    for n in (300,316,355):
        yield sweep('margin','critical',n)

def worker(args):
    root,slot,workers=args
    for i,s in enumerate(plan()):
        if i%workers==slot:sim.simulate(s,root/str(slot))

def run(root,workers):
    if workers==1:worker((root,0,1))
    else:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            list(pool.map(worker,[(root,i,workers) for i in range(workers)]))

if __name__=='__main__':run(Path(sys.argv[1]),int(sys.argv[2]))
