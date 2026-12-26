"""Reduce the equivalent Y overdrive needed at the supervisor MR input."""
from dataclasses import dataclass,replace
from pathlib import Path
from itertools import product
import sys
import split
from simulate_reverse import write,require

def ladder(pol,need=.10,line=.020,head=.005,bias=25.,r=.00235,b=.003125,w=.005):
    # Oppose the four thin films, the 360 ohm offset, the two input
    # currents and the signed differential displacement.
    tx=2000.*(1.-r*pol)
    ty=2000.*(1.+r*pol)+360.*(1.+w*pol)
    bx=33200.*(1.+b*pol)
    by=33200.*(1.-b*pol)
    gx=bx/(tx+bx);gy=by/(ty+by)
    delta=head+(tx*gx+ty*gy)*bias*1e-9
    return (gx-gy)/gy,(need+pol*(delta+line*gy))/gy,gx,gy

@dataclass(frozen=True)
class Alternative(split.Split):
    divider:str='near'
    def node(self):
        q=super().node()
        if self.divider=='near':
            k,v,*_=ladder(-self.sign,self.diff_mV*.001,self.line)
            q.update(rat=k,bias=v)
        # Identical loading for the two pickup alternatives.
        q.update(yExtra_uA=150.,added_uA=2200.)
        return q

def jobs():
    # Force the adverse monitor timing, bank and lockout of the earlier
    # 0.199 V event. Use the compliant-current split output on both arms.
    p=Alternative(label='far100',model='E4080',ref=72,sign=-1,sel=3,tracking=1,
            offDelay=50.,restart=500.,age=14000.,maxdrop=1.,capacitor_nF=.050,scale=1.,
            ct='residual',xload=2000.,load_uA=0.,valid_us=30.,pickup=0.,bleed_V=.25,
            od=.10,adverseDelay=70.,diff_mV=100.)
    yield replace(p,divider='far')
    yield replace(p,label='near100')
    yield replace(p,label='near40us',cop_delay=40.)
    yield replace(p,label='near100us',cop_delay=100.)
    yield replace(p,label='fast',model='E4080_120',od=.05,adverseDelay=0.,ct='early_wet')
    yield replace(p,label='slow',model='E4080_120',sign=1,od=.05,ct='late_wet')

stage=split.stage
def worker(task):
    h,k,n=task
    for i,p in enumerate(jobs()):
        if i%n==k:stage(h/str(k),i,p)

def static(dest):
    data=[]
    for x,od,r,b,w in product((2.5,3.72825513,3.990,4.65,5.10),(.0,.010,.020,.100),
                              (.00235,.005),(.003125,.005),(.005,.025)):
        for line,head,leak in ((.020,.005,25.),(.020,.010,100.),(.040,.010,100.)):
            q=ladder(-1,0.,line,head,leak,r,b,w)
            p=ladder(1,od,line,head,leak,r,b,w)
            tx=2000*(1.-r)+33200*(1.-b)
            ty=tx+360.*(1.-w)
            late=p[0]*x+p[1]
            ydraw=(5.1+line)/ty+leak*1.e-9
            data.append(dict(x=x,OD_mV=od*1000.,r2000=r,r33200=b,r360=w,line_mV=line*1e3,
                head_mV=head*1e3,leak_nA=leak,X_uA=(5.1+line)/tx*1.e6+leak*.001,
                Y_uA=ydraw*1e6,Yloss_mV=ydraw*4200./233.66*1.e3,
                early_mV=(q[0]*x+q[1])*1e3,late_mV=late*1e3,
                residual_mV=199.288275-late*1000.,
                X_input_V=x*q[2],Y_at_199_V=(x+.199288275+line)*q[3],
                CMR_head_mV=(x+.200-(x+.199288275+line)*q[3])*1e3,
                stored5V1_head_mV=(x+.200-(5.1+line)*q[3])*1e3))
    require(len(data)==480,'MR table')
    write(dest/'near-HOLD.csv',data)
    return data

if __name__=='__main__':
    worker((Path(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3])))

