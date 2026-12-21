"""Find the startup charge cliff without erasing the 1.56x controls."""
from pathlib import Path
import sys
from inlet import write
from recorder import case,compile_sim,solve


def run(dest,folder):
    jobs=[case(name,1,'X',cap3_uF=c,maxstep_us=.010 if name=='upperLowC16' else .10)
          for c in (171.70,172.,172.582,173.,174.,197.36)
          for name in ('upperLowC16','hot16','service14','crankLow','crankLate')]
    rows=solve(folder,compile_sim(folder),jobs)
    write(dest/'bias-HOLD.csv',[dict(uF=x['changes']['cap3_uF'],**y)for x,y in zip(jobs,rows,strict=True)])


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
