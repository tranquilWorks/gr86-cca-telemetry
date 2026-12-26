"""Unfitted paired 10 µF substitutes at selected Y terminations."""
from panel import config
import ratings

# The modules are pin compatible only at the abstraction of the positive and
# negative ports of each two-terminal part. Keep existing arm R and L even
# for doubled MLCCs, and test independent split and resistance perturbations.
def endpoints():
    mini={r['temperature']:r for r in ratings.bias() if r['V']==5.10}
    for code,t in (('life',125),('low',-55)):
        row=mini[t]
        yield code,row['prior_age15_uF'],row['at10_age15_uF']
    for tag,rate in [('cross',15),('loss',30)]:
        old=min(r['prior_age%d_uF'%rate] for r in mini.values())
        new=min(r['at10_age%d_uF'%rate] for r in mini.values())
        yield tag,old,new

def positions():
    for tag,old,new,x,opts in (
       ('cold',7.70,11.,6.65,{}),
       ('bias',8.89,12.71,10.35,{}),
       ('hot',9.87,12.71,10.35,dict(esrY=.08)),
       ('plus',7.70,12.,6.65,dict(triangle=.49,logic=.0043))):
        for bits in range(16):
            a,b,c,d=tuple(new if bits&(1<<k) else old for k in range(4))
            yield config('ML_'+tag+'_'+str(bits),step_ns=15.,C408=a,C411=b,ycer=c+.077,c175=d,xcap=x,**opts)

    for tag,old,new in endpoints():
        # The temperature-matched +125 C sample covers every placement.
        # At -55 C and the crossed model minima, include baseline and
        # candidates with two, three and four extra parts.
        masks=range(16) if tag=='life' else (0,5,7,15)
        for bits in masks:
            a,b,c,d=tuple(new if bits&(1<<k) else old for k in range(4))
            yield config('ML_'+tag+'_'+str(bits),step_ns=15.,C408=a,C411=b,ycer=c+.077,c175=d,
                         xcap=10.35 if tag=='life' else 6.65,esrY=.04 if tag=='low' else .08)

def controls():
    for tag,opts in [
        ('cold',dict(logic=.0043,triangle=.49)),('single',dict(esrY=.025)),
        ('aged',dict(esrY=.05)),('pressure',dict(esrY=.05,logic=.0043,triangle=.49)),
        ('tight',dict(local_stack=1)),('strict',dict(esrY=.05,local_stack=1)),
        ('slow',dict(esrY=.08,duration=6909.,R415=3.3,quiescent=.022606)),
        ('warm',dict(esrY=.08)),('rated',dict(esrY=.04,bulkY=376.,leakage=.00047)),
        ('legacy',dict(esrY=.08,bulkY=376.,leakage=.00047,logic=.0043,triangle=.49)),
        ('double',dict(bulkY=421.12,leakage=.0094,esrY=.025)),('middle',dict(esrY=.04,logic=.0043,triangle=.49,xcap=10.35)),
        ('long',dict(esrY=.04,width=90,xcap=10.35)),
        ('C409',dict(esrY=.04,logic=.0043,triangle=.49,style='guard')),
        ('wide',dict(esrY=.04,style='ratio')),('nominal',dict(esrY=.04,duration=6909.,quiescent=.022606)),
        ('hot',dict(esrY=.05,leakage=.0094,xcap=10.35)),
        ('retry',dict(esrY=.05,logic=.0043,triangle=.49,style='retry',timing='firmware')),
        ('stack',dict(esrY=.05,logic=.0043,triangle=.49,local_stack=1)),
        ('offset',dict(esrY=.08,ESR408=.120,ESR411=.180,L411=.016)),('avg',dict(esrY=.04,eff=.82))]:
        yield config('ML_control_'+tag,step_ns=15.,C408=12.71,C411=12.71,ycer=12.787,c175=12.71,**opts)
    for suffix in ('_max','_late'):
        yield config('ML_control'+suffix,step_ns=20.,C408=31.2,C411=31.2,ycer=31.5432,c175=31.2,
          xcap=14.,esrY=.08,ESR408=.120,ESR411=.180,L411=.016,bulkY=564.,R415=3.7)
