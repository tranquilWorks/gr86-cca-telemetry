"""Settled CCM return ratio. Enumerate independent passive corners up to half the slowest clock."""
import argparse,cmath,csv,gzip,itertools,json,math
from pathlib import Path
from native import read,value,verify

F=[10*math.exp(i*math.log(415250/10)/320) for i in range(321)]
S=[2j*math.pi*f for f in F]
A=[10**(94/20)/(1+s/(2*math.pi*6.5e6/10**(94/20))) for s in S]

def margins(z):
    prev_phase=None;cross=[];gain_clearance=[]
    for i,(f,v) in enumerate(zip(F,z)):
        mag=20*math.log10(abs(v));ph=math.degrees(cmath.phase(v))
        if prev_phase is not None:
            ph-=360*round((ph-prev_phase)/360)
            if (prev_mag>=0)!=(mag>=0):
                alpha=-prev_mag/(mag-prev_mag)
                cross.append((prev_f*(f/prev_f)**alpha,180+prev_phase+alpha*(ph-prev_phase)))
            if (prev_phase>=-180)!=(ph>=-180):
                alpha=(-180-prev_phase)/(ph-prev_phase)
                gain_clearance.append(-prev_mag-alpha*(mag-prev_mag))
        prev_phase,prev_mag,prev_f=ph,mag,f
    return (len(cross),*min(cross,key=lambda c:c[1],default=(0,-180)),min(gain_clearance,default=math.inf))

def analyze(xml,contract,out):
    p=read(xml);verify(p,json.loads(contract.read_text()));out.mkdir(exist_ok=True,parents=True)
    v=lambda ref:value(p,ref)
    cc_nom=[v(k) for k in ('R124','C125','C126','C138','R133')]
    comp=list(itertools.product([.9775,1.0225],[.65,1.25],[.95,1.25],[.945,1.055],[.9775,1.0225]))
    paths=[]
    for mult in comp:
        rc,cc,ch,cf,rf=[x*y for x,y in zip(cc_nom,mult)]
        response=[]
        for s,a in zip(S,A):
            yi=1/(v('R122')+1/(1/.275+1/v('R129')+s*v('C130')))+1/(v('R135')+v('R150'))+1/v('R171')+1/(rf+1/(s*cf))
            yf=1/(rc+1/(s*cc))+s*ch
            gd=sum(1/v(k) for k in ('R123','R132','R136','R172','R173'))
            ym=1/(v('R141')+1/(s*v('C140')))
            a=(a-5*yf)/(1+5*(yf+ym))
            response.append(a*yi/(yi+gd+(1+a)*yf)*cmath.exp(-s*(.5/830507.8+150e-9)))
        paths.append(response)
    # Series resistance and lead inductance sum for each individual branch.
    # Passivity makes permutations of the two identical fitted branches equivalent.
    polymers=list(itertools.product([v('C131')*160/220,v('C131')*1.2],[0,.010,.040,.12],[15e-9,100e-9]))
    pairs=itertools.combinations_with_replacement(polymers,2)
    stages=(main+left+right+(bank,load,damping_scale,land_nH) for left,right in pairs for main in itertools.product([.72,1.2],[.02775,.05518],[.035,.20],[.35,1.10]) for bank,load,damping_scale,land_nH in itertools.product([0,1],[0,.99/4.9],[.980625,1.019375],[.5,5]))
    worst_pm=180;worst_gm=math.inf;n=fail=0;worst={};fmin=math.inf;fmax=0
    with (out/'loop-grid.csv.gz').open('wb') as binary, gzip.GzipFile(fileobj=binary,mode='wb',filename='',mtime=0) as gz:
        def put(line):gz.write((','.join(map(str,line))+'\n').encode())
        put('L_fraction DCR_ohm switch_ohm mlcc_fraction C131_F C131_ESR C131_ESL C148_F C148_ESR C148_ESL bank load_S damping_scale damper_nH R124_scale C125_scale C126_scale C138_scale R133_scale crossings unity_Hz phase_deg gain_dB'.split())
        for st in stages:
            lf,rd,rds,cer,poly,esr,esl,poly2,esr2,esl2,bank,load,damping_scale,land_nH=st
            h=[]
            for s in S:
                polymers=1/(esr+v('R174')*damping_scale+s*(esl+land_nH*1e-9)+1/(s*poly))+1/(esr2+v('R175')*damping_scale+s*(esl2+land_nH*1e-9)+1/(s*poly2))
                y=s*sum(v(k) for k in ('C127','C128','C149','C150'))*cer+polymers
                y+=1/(.10+1/(s*v('C401')*cer))+1/(.10+1/(s*sum(v(k) for k in ('C1401','C1402','C1408'))*cer))
                if bank:y+=1/(.15+1/(s*(v('C162')*.8+11e-6)))
                h.append(15/(1+(s*v('L121')*lf+rd+v('R142')+rds)*(y+load)))
            for mult,g in zip(comp,paths):
                z=[a*b for a,b in zip(h,g)];count,fc,pm,gm=margins(z)
                put((*st,*mult,count,round(fc,3),round(pm,4),round(gm,4)))
                n+=1;fail+=count!=1 or pm<45 or gm<6
                fmin=min(fmin,fc);fmax=max(fmax,fc)
                for key,smaller in [('phase',pm<worst_pm),('gain',gm<worst_gm)]:
                    if smaller:
                        worst[key]={'stage':st,'passive_scales':mult,'phase_deg':pm,'gain_dB':gm,'unity_Hz':fc}
                        with (out/(key+'-bode.csv')).open('w') as dest:
                            w=csv.writer(dest,lineterminator='\n');w.writerow(['Hz','mag_dB','principal_phase_deg'])
                            for f,resp in zip(F,z):w.writerow([round(f,3),round(20*math.log10(abs(resp)),5),round(math.degrees(cmath.phase(resp)),5)])
                worst_pm=min(worst_pm,pm);worst_gm=min(worst_gm,gm)
    (out/'loop-summary.json').write_text(json.dumps(dict(rows=n,failures=fail,min_unity_Hz=fmin,max_unity_Hz=fmax,worst=worst),indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('xml',type=Path);p.add_argument('contract',type=Path);p.add_argument('out',type=Path)
    args=p.parse_args();analyze(args.xml,args.contract,args.out)
