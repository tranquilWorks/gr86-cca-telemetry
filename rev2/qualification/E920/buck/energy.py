"""Avoid assigning full 3.46 V times charging current at zero volts.

The 3.46 V load allocation, 250+3 mA startup, 80% conversion, and 4.55 V
input floor are retained. Calculate instantaneous capacitor energy using
the end of each integration period as an upper bound on its voltage. Keep
the deliberately constant high-power control and both Y sensitivities.
"""
from itertools import product
from pathlib import Path
import sys
from physical import case,solve
from inlet import write


def stimuli():
    for f,c,x,y,z in product((580,460),(173.206,166.9,162.580),(31.2,16.44,6.65),
                            (.141,.23),(1,3,4,5)):
        yield case('energy',attempts=1,ns=25,pwm=f,rtx=.03666,rxy=y,xu=x,xe=.001,
                   powerModel=z,gpsC=15.6,anaC=9.516,gpsR=.001,anaR=.96,
                   pe=.010,cap175=7.7,nH175=16,ohm175=.065,P=28,era=.098,
                   opts=dict(cap3_uF=c,poly_uF=128))


def run(dest,folder):
    write(dest/'energy-HOLD.csv',solve(folder,list(stimuli())))


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
