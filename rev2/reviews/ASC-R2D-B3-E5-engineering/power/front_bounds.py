"""Bracket behavioral series resistance and distinguish R101 nominal and stress."""
from refine import *
import input_study
base=input_study.deck
def task(args):
    r1,rs,job=args
    def variant(*p):
        s,*timing=base(*p)
        s=replace(s,'PROTECT_CTRL_VIN 11374.0','PROTECT_CTRL_VIN '+str(r1))
        return replace(s,'Rq101 qsrc PROTECTED_12V {0.075*RDS_SCALE}',f'Rq101 qsrc PROTECTED_12V {rs}'),*timing
    input_study.deck=variant
    return dict(R101_ohm=r1,extra_series_ohm=rs,**solve(job))
if __name__=='__main__':
    jobs=[('article',k,.99,.25,1,d,v) for k,d,v in product(['low','stress','high'],['rising','falling'],[8.26,10.75,11.25,12,16])]
    with ProcessPoolExecutor(6) as pool:
        emit(pool.map(task,product((11374,12100),(.075,.2505),jobs)),Path('../review/input.csv'))
