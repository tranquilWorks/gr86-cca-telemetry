"""Break the common scaling of C132, C134, C135 and C141 at the EN extrema."""
C132_PF=1500
C135_PF=22
C134_PF=1000
C141_PF=1000
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path
import os
import sys
import protection
from inlet import require,write


def solve(job):
    folder,index,number,scenario,signs=job
    work=folder/str(index)
    work.mkdir(exist_ok=True,parents=True)
    original=protection.follower
    cap_signs=signs[:4]
    values={}
    def independent(*args):
        lines=original(*args).splitlines()
        for ref,base,drift,d in zip(('C132','C134','C135','C141'),(C132_PF,C134_PF,C135_PF,C141_PF),
                                    (.02,.06,.06,.06),cap_signs,strict=True):
            found=[i for i,s in enumerate(lines)if s.startswith(ref+' ')]
            require(len(found)==1,ref)
            i=found[0]
            pf=base*(1+d*drift)
            values[ref+'_pF']=pf
            lines[i]=lines[i].rsplit(' ',1)[0]+' '+str(pf)+'p'
        if len(signs)>=5:
            for ref,ohms,sign in (('R126',2000,signs[4]),('R140',680000,-signs[4])):
                j=next(i for i,s in enumerate(lines)if s.startswith(ref+' '))
                resistance=signs[5] if len(signs)==6 and ref=="R126" else ohms*(1+.025*sign)
                lines[j]=lines[j].rsplit(' ',1)[0]+' '+str(resistance)
                values[ref+'_ohm']=resistance
        return '\n'.join(lines)+'\n'
    protection.follower=independent
    try:
        row,_=protection.ramp(work,index,scenario)
    finally:
        protection.follower=original
    (work/'forced.txt').unlink()
    return dict(parent=number,**values,**row)


def run(dest,folder):
    source=list(protection.cases())
    # E919 extremes for the upper and lower absolute and powered margins.
    jobs=[(folder,index,number,source[number],corners)
        for index,(number,*corner) in enumerate(product((60,101,105,172),(-1,1),(-1,1),(-1,1),(-1,1)))
        for corners in [tuple(corner)]]
    with ProcessPoolExecutor(max_workers=int(os.environ.get("EN_JOBS","2"))) as pool:
        data=list(pool.map(solve,jobs))
    write(dest/'tolerance-HOLD.csv',data)


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
