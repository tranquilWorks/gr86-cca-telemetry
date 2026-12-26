"""The fifteen 1210s and C801 form one sixteen-port passive network."""
from dataclasses import dataclass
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

# Use the original solver in this process and remove the physical C216
# electrode. Do not terminate an extra zero-capacitance branch.
ORIGINAL=r.CAP
r.CAP=tuple(q for q in ORIGINAL if q!='C216')
r.DOWN=(1,2,3,12,13,14)
r.SW=(4,15)
r.N=len(r.CAP)
r.TERMS={k:v for k,v in r.TERMS.items() if k!='C216'}
r.INDEX={p:i for i,p in enumerate(r.TERMS)}
r.I=np.eye(len(r.TERMS))
r.K=np.delete(np.delete(r.K,15,axis=1),15,axis=0)
CHECK(r.N==16 and r.CAP[-1]=='C817' and list(r.TERMS)[:16]==list(r.CAP),'16 terminals')
CHECK(set(r.UP+r.DOWN+r.SW)==set(range(r.N)) and
      np.array_equal(r.K.sum(axis=0),np.eye(r.N)[0]) and
      set(r.CAP)==set(h.LOCAL+h.REMOTE+h.SOCKET),'complete incidence')


@dataclass(frozen=True)
class Bank:
    name: str
    t: profiles.Test
    unit: float
    site: float
    ref: str
    part: str='C1210C106J3RACAUTO'
    passive_l: bool=False

    def summary(self):
        a=self.t.summary()
        del a['local47'],a['remote47']
        return a|dict(part=self.part,unit_uF=self.unit,C801_uF=self.site,reference=self.ref,
                      local_sites='3 1 1 3',remote_sites='3 2',socket_sites=2)


def compiled(stage,tight=False):
    # Generate the established 17-port source once in its original
    # register order and then remove precisely the one absent electrode.
    # Every remaining current array and terminal index is shared.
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
        r.N=16
        r.CAP=tuple(q for q in ORIGINAL if q!='C216')
        h.HERE=home

    def rewrite(old,new,count):
        nonlocal code
        CHECK(code.count(old)==count,old+' source anchor')
        code=code.replace(old,new)
    rewrite('N=17, M=14','N=16, M=14',1)
    rewrite('j==4||j==16','j==4||j==15',1)
    if stage=='start':
        rewrite(',e.u[15]','',2)
    elif stage in ('switch','reduced'):
        rewrite('C216_lo,C216_hi,','',1)
        rewrite('C216_peak_A,C216_rms_A,','',1)
    elif stage=='open':
        rewrite('n!=17','n!=16',1)
    rewrite('[16]','[15]',dict(start=0,switch=4,reduced=4,feed=3,open=10)[stage])
    CHECK('C216' not in code and 'N=17' not in code and
          'j==16' not in code,'stale compiled sensor port')
    return code

