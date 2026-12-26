"""Additional DC sensitivity for local divider ground differences.

Background (ground common to the two lower arms) stays inside the existing
wire and common-mode allocation. The term evaluated here is (NG-1)*(gB-gD)
on each channel. Standard board correlations, deliberately opposed
redistributions and a zero-to-full step are reported separately.
"""
from gain import P, fid, base, other, TINY, trial, result, noise, options, choice, short, series, split
import csv
from itertools import product
phases=(("acquire",.130,.120,0.),("mount",.240,.230,.244),("mount-veto",.240,.2313,.244),("write",.240,.235,.1836),("write-veto",.240,.236,.1836),("no-card",.240,.235,0.),("over",.400,.235,.244))
def responses(path):
    q={r[0]:tuple(map(float,r[1:])) for r in list(csv.reader(path.open()))[1:]}
    assert len(q)>70
    for pr in (("U201.1","C204.2"),("U201.40","C204.2"),("U201.40","U201.40"),("U201.1","U1001.7"),("U201.1","U1002.2")):
        for supply,voltage in product(("U151.3","U151.4","U151.17"),(8.,12.,16.)):
            for kind,cpu,dig,sd in phases:
                digital=cpu+dig+.003+sd
                # Model either a momentary capacitive closure or cascaded DC conversion.
                for target in (('local','system','display','display-peak') if 'J705.2' in q else ('local','system')):
                        legs=[(a,supply,i) for a,i in ((pr[0],cpu),(pr[1],dig),("J801.6",sd),("U804.4",.003))]
                        if target!='local':
                                ctrl=digital*3.46/(4.55*.80)
                                sensor=.085*5.1/(4.65*.70)+.005
                                main=(ctrl+sensor+.024106)*5.1/(voltage*.80)
                                legs.extend([(supply,'U121.14',ctrl),('U401.8','U121.14',.024106),
                                            ('U1401.4','U121.14',sensor),('U121.14','F1.1',main)])
                                legs.extend([(f'J70{j}.2','U1401.4',i) for j,i in enumerate((.01,.025,.020,.020),1)])
                        if target.startswith('display'):legs.append(('J705.2','F1.1',.750 if target=='display' else .900))
                        v=[sum((q[h][ix]-q[l][ix])*i for h,l,i in legs)*1000 for ix in range(4)]
                        ds=v[0]-v[1];de=v[2]-v[3]
                        normal=kind!="over" and target!='display-peak' and pr[1]!='U201.40'
                        yield dict(mesh=path.stem,phase=kind,model=target,cpu=pr[0],logic=pr[1],return_pad=supply,source=voltage,
                                    signed_uV=ds,exc_uV=de,primary=normal,signal_B_uV=v[0],exc_B_uV=v[2])


def summary(emit):
    files=sorted(P.glob('oil-ground-0.*.csv'))
    assert len(files)==4
    all_rows=[]
    selected=((base,(5,2,2,2)),(other,(5,2,2,2)),(other,TINY),(trial,TINY),
              (series,TINY),(split,TINY),(short,TINY),(choice,TINY))
    limits=[]
    for x,g in selected:
        delta=result(x,g,60)
        m=delta['noisegain']-1.
        penalty=noise(x,g,1000)['white_output_RMS_uV']*3e-6
        after=result(x,g,60,fnoise=penalty)['spare_ppm']
        limits.append((fid(x,g),m,delta['spare_ppm'],after))
    for f in files:
        cases=list(responses(f))
        def key(c):
            return (c['cpu'],c['logic'],c['return_pad'],c['source'])
        bases={(key(c),c['model']):c for c in cases if c['phase']=='acquire'}
        for cfg,m,spare,after in limits:
            for criterion in ('floating','acquire','no-display'):
                worst={}
                for c in cases:
                    model=c['model'] if criterion=='acquire' or c['model']=='local' else 'system'
                    start=None if criterion=='floating' else bases[(key(c),model)]
                    signed=m*(c['signed_uV']-(start['signed_uV'] if start else 0.))
                    excite=m*(c['exc_uV']-(start['exc_uV'] if start else 0.))
                    ratio=(abs(signed)+.94*abs(excite))/(4.9*.8-abs(excite)*1.e-6)
                    stage='analyzed' if c['primary'] else 'overload'
                    if stage not in worst or ratio>worst[stage]['shift_ppm']:
                        worst[stage]=cfg|c|dict(start=criterion,signed_delta_uV=signed,
                            exc_delta_uV=excite,shift_ppm=ratio,spare_ppm=spare-ratio,
                            noise_spare_ppm=after-ratio)
                assert len(worst)==2
                all_rows.extend(worst.values())
    emit('ground-transfer',all_rows)
    return all_rows
