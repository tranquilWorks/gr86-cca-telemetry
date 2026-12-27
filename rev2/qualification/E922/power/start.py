"""Cold pickup, loaded retention and re-arm, passive and active UVLO.
All resistances in ohms, V, A. Additional 50 nA board leakage.
"""
from itertools import product
import math
signs=(-1,1)
def chk(a,b,f,u,err=.003,leak=.05e-6):
 up=[];down=[];window=[];run=[]
 for i,j,h,p,t,e,g in product(signs,repeat=7):
  r=a*(1+i*err);l=b*(1+j*err);s=u*(1+h*(err*4+.01));z=f*(1+p*(err*4+.01))
  th=.800+.008*t
  ih=(100e-9+leak)*e
  od=g*(.2e-6+.3e-6+leak)
  # UV threshold with open drain released and pull-up in series with the feedback leg
  rth=r*(s+z)/(r+s+z)
  off=th*(1+rth/l)+rth*(ih+od*s/(s+z))
  oh=off-s*((off-th+od*z)/(s+z))
  down.append(off);run.append(oh)
  for vol,m in product((0,.30),signs):
   on=(th+.016*(1+.015*m))*(1+r/l+r/z)+r*(ih-vol/z)
   window.append(on-off)
   up.append(on)
 return [min(up),max(up),min(down),max(down),min(window),min(run)]
def direct(a,b,err=.003):
 return [(v*(1+a*(1+err*s)/(b*(1-err*s)))+s*2e-7*a*(1+err*s)) for v,s in zip((1.43,1.6,1.35,1.47),(-1,1,-1,1))]
if __name__=='__main__':
 print('rise min,max / fall min,max / min hysteresis, released EN')
 for err in [.003,.0052]:
  print('divider',err,*[round(x,4)for x in direct(102000,16700,err)])
  for b in [8250,8200]:
   for z in [1.30e6,1.80e6]:
    print('active',err,b,z,*[round(x,4)for x in chk(102000,b,z,22000,err)])
 # Installed. Wider case includes aging. Slow slew, released pin leakage,
 # 0.30 V asserted OL, external and comparator bias opposed, +/-1.5% HYS.
 amin,amax,dmin,dmax,window,en=chk(102000,8200,1.3e6,22000,.0052)
 hold=12.-.75-.60*(.12+.24+.47*1.05+.075)-.0182*1.80
 idle=12.-.60-.002*(.12+.24+.47*1.05+.075)-.0182*.90
 low=-math.log(.31)*.877*22.*.94
 high=-math.log(.25)*1.147*22.*1.06
 print('DC V reserve, pickup / hold',round(idle-amax,5),round(hold-dmax,5))
 print('CTR delay ms, plus no-cap delay',round(low,2),round(high,2))
 print('Max programmed on ns at static cutoff',round(23.2*1.0052/(dmin*2.5)*1e3,2))
 assert idle>amax and hold>dmax and window>.70 and en>1.60
 assert 23.2*1.0052/(dmin*2.5)<1 and low>4.2
 print('Wider 200 nA board leakage and 1.15 V diode countermodel')
 print('worst cold spare V',round(idle-.55-chk(102000,8200,1.3e6,22000,.0052,.20e-6)[1],4))
