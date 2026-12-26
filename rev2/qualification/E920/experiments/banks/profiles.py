"""Define deterministic layouts and physical vs crossed stress profiles."""
from dataclasses import dataclass, replace
import model as m

BASE=((),())
PAIR=(('C155',),('C201',))
PAIRS=[((x,), (y,)) for x in m.LOCAL for y in m.REMOTE]
SINGLE=[(PAIR[0],()),((),PAIR[1])]
FITTED=(19100.,1800.)
TEMPS=(-55,-40,0,25,60,85,125)


@dataclass(frozen=True)
class Test:
    name: str
    cap: tuple
    sites: tuple
    temp: int
    age: float
    small: float
    k801: float
    hz: int
    rc: tuple
    source: str
    card: str

    def variant(self,r,z):
        return replace(self,name=self.name+f"-{r:g}-{z:g}",rc=(float(r),float(z)))

    def summary(self):
        a,b,c=m.margin(self.cap)
        return dict(test=self.name,local47=''.join(self.sites[0]) or '-',remote47=''.join(self.sites[1]) or '-',
                    source=self.source,socket=self.card,caps_C=self.temp,age=self.age,small=self.small,
                    k801=self.k801,Hz=self.hz,R183_ohm=self.rc[0],C177_pF=self.rc[1],
                    local_uF=a+53.,remote_uF=b+38.,C803_bank_uF=c+12.,
                    local_spare_uF=a,remote_spare_uF=b,socket_spare_uF=c,all_floors=min(a,b,c)>=0.)


def tag(sites):
    L,R=sites
    return '-'.join(k[1:] for k in L+R) or 'issued'


def bank(data,key,sites=BASE,temp=-40,age=.9,small=.6,k801=.8,hz=1000,rc=FITTED,card="self",bias=3.46):
    cap=m.low(data,*sites,temp=temp,age=age,k801=k801,small=small,hz=hz,bias=bias)
    return Test(key+"-"+tag(sites),cap,sites,temp,age,small,k801,hz,rc,'TY',card)


def panels(data):
    for sites in (BASE,PAIR):
        yield bank(data,'mid',sites)
        yield bank(data,'aged',sites,age=.85,k801=.4,hz=50000)
        yield bank(data,'age70',sites,age=.70,k801=.4,hz=50000)
        yield bank(data,'colder',sites,temp=-55)
        yield bank(data,'room',sites,temp=25)
        yield bank(data,'hot',sites,temp=125)
        yield bank(data,'card-ends',sites,card='original')
        yield bank(data,'socket12',sites,card='floor')
        yield Test("upper-"+tag(sites),m.high(*sites),sites,0,1.,1.,1.,0,FITTED,'1.56x','self')
    for sites in SINGLE:
        yield bank(data,'mid',sites)
    for sites in PAIRS[1:]:
        yield bank(data,'mid',sites)
        yield bank(data,'aged',sites,age=.85,k801=.4,hz=50000)
        yield Test("upper-"+tag(sites),m.high(*sites),sites,0,1.,1.,1.,0,FITTED,'1.56x','self')
    # In a corner where one part retains more charge, preserve all port
    # locations. Include new small and older large, and the converse.
    for sites in (PAIR,PAIRS[-1]):
        for typ in ('47fresh','22fresh'):
            a=bank(data,'aged',sites,age=.85,k801=.4,hz=50000)
            caps=list(a.cap)
            for i,k in enumerate(m.LOCAL+m.REMOTE):
                if (k in sites[0]+sites[1])==(typ=='47fresh'):
                    p=m.M47 if typ=='47fresh' else m.M22
                    caps[i]+=(1.10-.90*.85)*data[p,-40,3.46,50000][1]
            yield replace(a,name=typ+'-'+tag(sites),cap=tuple(caps),source='mixed')
    for sites in (BASE,PAIR):
        for rc in ((16500,1800),(18200,1800),(20000,1800),(19100,1500),(19100,2200)):
            yield bank(data,'mid',sites).variant(*rc)
            yield bank(data,'aged',sites,age=.85,k801=.4,hz=50000).variant(*rc)


def cases(t,ac=False,custom=None,step=None):
    sd={'floor':12.,'self':'self','original':None}[t.card]
    return list(m.commands(t.cap,ac,*t.rc,sd=sd,custom=custom,step=step))


def crossed():
    # Opposed capacitor and resistor signs, gm, slope, frequency, voltage,
    # load and L bounds carried forward from the extracted controller study.
    rows=[]
    for name,k,_,x in m.b_sweep.variation(True):
        if k=='cross':
            rows.append((name+str(len(rows)),x))
    m.require(len(rows)==256,"crossed deck")
    return rows


def floors(data,base):
    rows=m.read(base/'bias-floor-HOLD.csv')
    m.require(len(rows)==7*6*6*24,'floor history')
    for r in rows:
        lo=m.LOCAL[:int(r['local47'])]
        far=m.REMOTE[:int(r['remote47'])]
        cap=m.low(data,lo,far,temp=int(r['degC']),age=float(r['age']),small=float(r['small']),
                  k801=float(r['k801']),hz=int(r['Hz']))
        cmp=m.margin(cap)
        m.require(max(abs(v-float(r[key])) for v,key in
                     zip(cmp,('low_local_uF','low_remote_uF','low_card_uF')))<1e-6,'manufacturer-ledger mismatch')
    return rows
