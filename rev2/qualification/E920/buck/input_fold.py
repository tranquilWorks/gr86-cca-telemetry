"""U151 foldback clock and charge sensitivity reflected to the true shunt."""
from itertools import product
from pathlib import Path
import sys
import input_tps as t
import input_socket as slot
from inlet import require,write


def cases(label):
    for charge,fs,style in product((208.618,233.392,247.8,249.6,254.,268.),(.44,.56),
                                  ('hot','flat','quarter')):
        yield ('1V8',True,.5 if fs==.44 else 0.,16.,570.,'resonant',3.,25.,'none'),style,charge,0,fs,376.,.08,0.
    for charge,fs,style,x in product((197.992,208.618,233.392),(.44,.56),
                                     ('lower','upper'),(0.,.0013)):
        yield ('1V8',True,.5 if fs==.44 else 0.,16.,570.,'resonant',3.,25.,'none'),style,charge,0,fs,376.,.08,x


def run(where,scratch):
    old=t.STYLES
    try:
        t.STYLES=dict(old)
        # At .79 V, .30/.55 V for the typical shifts, then .40/.68 V
        # held to 86% of regulation. The original forced-quarter challenge
        # remains active through the end of startup.
        for k,a,b in (('lower',.30,.55),('upper',.40,.68)):
            t.STYLES[k]=(*old['hot'][:6],a/.79,b/.79,4.352)
        data=slot.solve(where,scratch,'hot',cases,False)
    finally:
        t.STYLES=old
    for q in data:
        q['design']=q['cap3_high_uF']<=233.392 and q['style']!='quarter'
    write(where/'pwm-fold-HOLD.csv',data)
    for key in sorted({r['style']for r in data}):
        s=[r for r in data if r['style']==key]
        print(key,len(s),sum(not r['conditional_screen']for r in s),
            min(float(r['shunt_spare_mA'])for r in s),max(float(r['reg_peak_mA'])for r in s))


if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]))

