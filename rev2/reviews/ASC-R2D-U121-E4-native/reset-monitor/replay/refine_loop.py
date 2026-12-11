"""Independently recompute the limiting return-ratio curves on a 4,097-point grid."""
import argparse,cmath,csv,gzip,json,math
from pathlib import Path
from native import read,verify,value
import stability


def trial(parts,row,scales,mode,out,label,injection=None,modulator_scale=1.):
    v=lambda k:value(parts,k)
    n=lambda k:float(row[k])
    rc,cc,ch,cf,rf=[v(key)*s for key,s in zip(('R124','C125','C126','C138','R133'),scales)]
    freq=[10*math.exp(i*math.log(415250/10)/4096) for i in range(4097)]
    stability.F=freq
    total=[]
    for f in freq:
        s=2j*math.pi*f
        paths=[]
        for i in (1,2):
            impedance=n(f'ESR{i}_ohm')+s*n(f'ESL{i}_nH')*1e-9+1/(s*n(f'C{i}_F'))
            if mode==0:impedance+=v('R174' if i==1 else 'R175')*n(f'R{i}_scale')+s*n(f'lead{i}_nH')*1e-9
            paths.append(1/impedance)
        polymer=sum(paths)
        if mode:polymer=1/(v('R174')*n('common_R_scale')+s*n('common_L_nH')*1e-9+1/polymer)
        ceramic=n('ceramic_scale')
        y=s*sum(v(k) for k in ('C127','C128','C149','C150'))*ceramic+polymer
        y+=1/(.10+1/(s*v('C401')*ceramic))+1/(.10+1/(s*sum(v(k) for k in ('C1401','C1402','C1408'))*ceramic))
        if n('bank'):y+=1/(.15+1/(s*(v('C162')*.8+11e-6)))
        plant=15*modulator_scale/(1+(s*v('L121')*n('L_scale')+n('DCR_ohm')+v('R142')+n('Rsw_ohm'))*(y+n('load_S')))
        yi=1/(v('R122')+1/(1/.275+1/v('R129')+s*v('C130')))+1/(v('R135')+v('R150'))+1/v('R171')+1/(rf+1/(s*cf))
        yf=1/(rc+1/(s*cc))+s*ch
        gd=sum(1/v(k) for k in ('R123','R132','R136','R172','R173'))
        a=10**(94/20)/(1+s/(2*math.pi*6.5e6/10**(94/20)))
        a=(a-5*yf)/(1+5*(yf+1/(v('R141')+1/(s*v('C140')))))
        drive=plant*yi
        feedback_load=0
        if injection:
            resistor,cap,couple,series,excitation=injection
            g=1/resistor;yc=s*cap;gi=1/(series+1/(s*couple))
            den=g+yc+gi
            # Eliminate the ramp node. Only SW contains a duty perturbation.
            # The oscillator/divider is an independent source in the clock-driven trial.
            feedback_load=gi*(g+yc)/den
            if excitation=='sw':
                vsw=15-n('Rsw_ohm')*(y+n('load_S'))*plant
                drive+=gi*g/den*vsw
        total.append(a*drive/(yi+gd+(1+a)*yf+feedback_load)*cmath.exp(-s*(.5/830507.8+150e-9)))
    with (out/(label+'.csv')).open('w') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(['Hz','magnitude_dB','phase_principal_deg']);w.writerows((round(f,6),round(20*math.log10(abs(z)),6),round(math.degrees(cmath.phase(z)),6)) for f,z in zip(freq,total))
    return stability.margins(total)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for s in ('xml','contract','summary','out'):p.add_argument(s,type=Path)
    p.add_argument('--mode',type=int,default=0);a=p.parse_args()
    parts=read(a.xml);verify(parts,json.loads(a.contract.read_text()));data=json.loads(a.summary.read_text());a.out.mkdir(exist_ok=True,parents=True)
    res={}
    for key in ('phase','gain'):
        row=data[key+'_case']
        res[key]=dict(zip(('crossings','unity_Hz','phase_deg','gain_dB'),trial(parts,row,data['compensation_profiles'][int(row[key+'_profile'])],a.mode,a.out,key+'-bode')))
    (a.out/'refined.json').write_text(json.dumps(res,indent=2)+'\n')
