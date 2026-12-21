"""Apply the nonlinear Q121 charge sensitivity to the physical input model."""
from pathlib import Path
import sys
from inlet import spice,write
from protection import follower


def run(dest,folder,monitor=1.,name="coupled"):
    data=[]
    for k,args in enumerate([(9.9,.95,'junction',.8,0.,.10,.003),
                             (20,1.05,'junction',2.0,30e-6,.04,.005),
                             (20,1.05,'junction',2.4,0.,.04,.010)]):
        trials,_,_=spice(folder/str(k),subset=(0,5,6,16,17,23),power=.930*5.10/.80+.100,
                         overlay=follower(*args),monitor_mA=monitor)
        data.extend(dict(delay_us=args[0],scale=args[1],threshold_V=args[3],leak_A=args[4],
                         KP=args[5],sink_A=args[6],**trial) for trial in trials)
    write(dest/(name+'-HOLD.csv'),data)


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
    run(Path(sys.argv[1]),Path(sys.argv[2])/'R126',0.,'r126-only')
