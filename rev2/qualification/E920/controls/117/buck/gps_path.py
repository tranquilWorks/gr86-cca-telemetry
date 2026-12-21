"""Evaluate R401 and R906 drops and shunt interaction in the switched circuit."""
from itertools import product
from pathlib import Path
import sys
from physical import case,solve
from inlet import write


def examples():
    for n,g,rx,xy,x,era,bulk in product(('hot16','crankLow','upperLowC16'),(.001,.010,.1055,.4418,.570,1.10),
                (.03666,.04534),(.141,.23),(6.65,31.2),(.04418,.098),(128,288)):
        yield case('R401 comparison',n,1,'X',28.,era,ns=50,pwm=460,phase=.5,
                    rtx=rx,rxy=xy,xu=x,xe=.001,pe=.010,cap175=7.7,ohm175=.065,nH175=16,
                    powerModel=6,xv=4.65,gpsC=15.6,anaC=9.516,gpsR=g,anaR=1.10,
                    opts=dict(poly_uF=bulk,cap3_uF=173.206))


def run(dest,folder):
    write(dest/'gps-path-HOLD.csv',solve(folder,list(examples())))


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
