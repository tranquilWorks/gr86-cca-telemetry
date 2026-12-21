"""Map the charge cliff on both the full-power and end-ramp energy models."""
from itertools import product
from pathlib import Path
import sys
from inlet import write
from physical import case,solve


def trials():
    for cap,source,mode in product((162.580,171.70,172.,172.320,172.582,173.,173.206,174.,185.,197.36,197.98),
                            ('upperLowC16','hot16','service14','crankLow','crankLate'),(1,6)):
        yield case('full allocation' if mode==1 else 'integrated',source,attempts=1,
                     ns=10 if source=='upperLowC16'else 50,pwm=460,rtx=.03666,rxy=.141,
                     powerModel=mode,xv=4.65,xe=.020,xu=31.2,pe=.010,era=.098,gpsC=15.6,
                     gpsR=.1055,anaC=9.516,anaR=1.10,opts=dict(cap3_uF=cap,poly_uF=128))


def run(dest,folder):
    jobs=list(trials())
    data=solve(folder,jobs)
    write(dest/'bias-HOLD.csv',[dict(uF=x['changes']['cap3_uF'],**y)for x,y in zip(jobs,data,strict=True)])


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
