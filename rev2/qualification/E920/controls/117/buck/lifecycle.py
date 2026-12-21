"""Apply actual R128, R401, R906 and Y networks to all media operations."""
import csv
from pathlib import Path
import sys
from inlet import HERE,write
from physical import network,solve
from recorder import scenarios


def trials():
    with (HERE/'stimuli.csv').open()as f:
        sources={q['case']:q for q in csv.DictReader(f)}
    for group,j in scenarios():
        if group in ('control','sensitivity'):
            continue
        src=sources[j['source']]
        upper=int(src['divider_extreme'])>0
        ch=j['changes']
        ch['forced_P_uF']=68.64 if upper and float(src['TDK_uF'])>40 else 28
        ch['cap3_uF']=173.206
        ch['Rpoly_plus_link_ohm']=max(.04418,float(ch.get('Rpoly_plus_link_ohm',src['Rpoly_plus_link_ohm'])))
        ch['digital_duty']=float(ch.get('digital_duty',src['digital_duty']))
        ch['pwm_kHz']=float(ch.get('pwm_kHz',src['pwm_kHz']))
        ch['phase_cycles']=float(ch.get('phase_cycles',src['phase_cycles']))
        ch['maxstep_us']=float(ch.get('maxstep_us',src['maxstep_us']))
        j['network']=network(powerModel=6,xv=4.65,rtx=.04534,rxy=.23,xu=6.65,xe=.110,
                    pe=.010,gpsC=3.5,anaC=2.135,gpsR=.1055,anaR=1.10,
                    nH175=16,ohm175=.065)
        j['card']=34.632
        j['group']=group
        yield j


def run(dest,folder):
    write(dest/'lifecycle-HOLD.csv',solve(folder,list(trials())))


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
