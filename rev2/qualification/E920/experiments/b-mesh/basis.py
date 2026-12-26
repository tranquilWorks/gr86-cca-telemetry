"""Eighteen capacitor electrodes. C185 is local and C216 returns to the logic rail."""
from dataclasses import dataclass
from functools import lru_cache
import keeper
from keeper import h,CHECK
import routes as r
from routes import m,np
import integrator as ig
import network as ac
import mixed
import tens
import profiles
import transfer
import opening

ORIGINAL=r.CAP
r.CAP+=('C185',)
r.N=len(r.CAP)
r.UP+=(17,)
r.TERMS={x:(x+'.1',x+'.2')for x in r.CAP}|r.PIN
r.INDEX={p:i for i,p in enumerate(r.TERMS)}
r.I=np.eye(len(r.TERMS))
r.K=np.eye(r.N)
r.K[0,1:]=-1.
r.K[0,list(r.SW)]=0.
r.K[3,list(r.SW)]=-1.
CHECK(r.N==18 and r.CAP[16:]==('C817','C185')and list(r.TERMS)[:18]==list(r.CAP),'18 terminals')
CHECK(set(r.UP+r.DOWN+r.SW)==set(range(r.N)) and
      np.array_equal(r.K.sum(axis=0),np.eye(r.N)[0]) and
      set(r.CAP)==set(h.LOCAL+h.REMOTE+h.SOCKET),'branch sums')


# Rebuild only the line surrogate to accommodate C185. The sheet case
# still uses its physical pads on the new positive and return meshes.
@lru_cache(None)
def geometry(grid,places):
    CHECK(grid in (.04,.05),'grid')
    loc='local40'if grid==.04 else 'local'
    card='card40'if grid==.04 else 'card'
    lp,ld,sd=(r.matrix(x)[0]for x in (loc,'load',card))
    hi,lo=zip(*r.TERMS.values())
    CHECK(all((p in lp)+(p in ld)+(p in sd)==1 for p in hi),'positive paths')
    src=tuple(p if p in lp else 'R153.1' for p in hi)
    bus=tuple(p if p in ld else 'U801.1' if p in sd else 'R177.2'for p in hi)
    slot=tuple(p if p in sd else 'U801.6' for p in hi)
    ret=tuple(places.cpu_ret if n=='U201.1' else n or places.pgnd for n in lo)
    a=np.outer([float(x not in lp)for x in hi],[float(x not in lp)for x in hi])
    b=np.outer([float(x in sd)for x in hi],[float(x in sd)for x in hi])
    R,H=r.select(loc,src)
    rb,lb=r.select('load',bus)
    rs,ls=r.select(card,slot)
    g,_=r.select('ground',ret+(places.pgnd,))
    ret=g[:-1,:-1]-g[-1:,:-1]-g[:-1,-1:]+g[-1,-1]
    position=dict(zip(m.s.SOURCE,(21.25,5.46,10.56,15.66,18.2,20.15,2.5,22.5,20.15),strict=True))
    position.update({'L151.2':0.,'C180.1':12.5,'C181.1':17.5,'C182.1':12.5,'C183.1':17.5,
                     'C185.1':12.5})
    ladder=np.array([position[x]for x in src])
    CHECK(np.max(abs(ret-ret.T))<1.e-12,'return symmetry')
    return (R+rb+(rs if places.wired else 0)+places.gscale*ret,H,np.minimum.outer(ladder,ladder),
            lb+r.bare('bridge','R177.1',kind=2)*a+(ls if places.wired else 0),a,b)


r.geometry=geometry


@dataclass(frozen=True)
class Bank:
    name: str
    t: profiles.Test
    unit: float
    site: float
    little: float
    ref: str
    part: str='C1210C106J3RACAUTO'
    remote_aux: float | None=None

    @property
    def second(self):
        return self.site if self.remote_aux is None else self.remote_aux

    def summary(self):
        a=self.t.summary()
        del a['local47'],a['remote47']
        return a|dict(part=self.part,unit_uF=self.unit,C185_uF=self.little,C801_uF=self.site,
                      C216_uF=self.second,reference=self.ref,local_sites='3 1 1 3 + 1',
                      remote_sites='3 2 + 1',socket_sites=2)


def compiled(stage,tight=False):
    home=h.HERE
    try:
        h.HERE=keeper.PROOF
        r.CAP=ORIGINAL
        r.N=17
        if stage in ('switch','reduced'):
            code=ig.motion(stage=='reduced')
        elif stage=='start':
            code=ig.startup()
        elif stage=='feed':
            code=transfer.code(17)
        elif stage=='open':
            code=opening.code(tight)
        else:
            raise ValueError('unknown integration')
    finally:
        r.N=18
        r.CAP=ORIGINAL+('C185',)
        h.HERE=home

    def rewrite(old,new,count):
        nonlocal code
        CHECK(code.count(old)==count,old+' source anchor')
        code=code.replace(old,new)
    rewrite('N=17, M=14','N=18, M=14',1)
    if stage=='start':
        rewrite('e.u[11]','e.u[11],e.u[17]',2)
    elif stage in ('switch','reduced'):
        rewrite('C817_lo,C817_hi,','C817_lo,C817_hi,C185_lo,C185_hi,',1)
        rewrite('C817_peak_A,C817_rms_A,','C817_peak_A,C817_rms_A,C185_peak_A,C185_rms_A,',1)
    elif stage=='open':
        rewrite('n!=17','n!=18',1)
    CHECK('N=17'not in code and 'j==4||j==16'in code,'split service and input networks')
    return code

