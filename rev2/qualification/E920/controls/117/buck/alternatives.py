"""Alternative bank screen. The 47 uF / 56 mOhm pair is not fitted."""
import csv
from pathlib import Path
import sys
from inlet import write, HERE
from envelope import test
from recorder import case,compile_sim,solve


def run(dest,folder):
    ac=[]
    for label,cap,esrs in (('65mOhm upper',(15.4,68.64),(.04418,.065)),
                              ('qualified 28uF floor',(28.,68.64),(.04418,.098)),
                              ('47uF study',(32.9,146.64),(.056*.97,.056*1.03+.065)),
                              ('47uF low retention',(18.8,146.64),(.056*.97,.056*1.03+.065))):
        ac+=test(label,(128,288),cap,esrs,(36.66,41.34))
    write(dest/'alternatives-HOLD.csv',ac)
    words=['hot16','upper16','upperLowC16','crankLow','service14','crankLate','lowerDuty']
    binary=compile_sim(folder)
    jobs=[case(x,3,'X',forced_P_uF=cap,Rpoly_plus_link_ohm=esr,poly_uF=poly)
          for x in words for cap,esr,poly in ((15.4,.065,128),(28,.098,288),(32.9,.12268,128),
          (146.64,.05432,288),(18.8,.12268,128))]
    results=solve(folder,binary,jobs)
    write(dest/'alternative-switched-HOLD.csv',
          [dict(P_uF=job['changes']['forced_P_uF'],poly_uF=job['changes']['poly_uF'],**row)
           for job,row in zip(jobs,results,strict=True)])


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
