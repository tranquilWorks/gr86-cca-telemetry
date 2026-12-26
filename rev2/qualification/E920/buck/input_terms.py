"""Compare the complete positive terminal matrices to the frozen buck studies."""
from pathlib import Path
import csv
import json
import os
import sys
import subprocess
import tempfile
import numpy as np
from inlet import HERE,write,require
import input_board
from input_board import foil,box,artwork,resistance

PRIMARY=(('5V_SOURCE','L121.2','R128.1 C127.1 C128.1 C131.1 C136.1 C140.1 C1401.1 R123.1',.05),
         ('+5V','R128.2','R151.1 R401.1 U1401.12 R906.1',.04),
         ('3V3_VIN','U152.9','C162.1 C175.1 U151.1 U151.2 U151.16 C151.1 C152.1 R160.1 R415.1',.05),
         ('C175_RETURN','C175.2','R176.1',.04))
LINKS=(('GPS_VIN','R415.2','C408.1 C411.1 U405.1',.04),('C131_RETURN','C131.2','R131.1',.04),('C136_RETURN','C136.2','R136.1',.04),
       ('3V3_ISO_IN','R151.2','U152.1',.04),('GPS_5V_IN','R401.2','U403.1',.04),
       ('GPS_3V3','U403.5','U401.1',.04))
GROUND=(('U121.24','C140.2 C1401.2 C127.2 C128.2 R131.2 R136.2',(32,20,73,52)),
        ('U151.17','C151.2 C162.2 R176.2 U152.5 C152.2 U151.3 U151.4 C408.2 C411.2 U405.2',(25,-10,57,26)),
        ('U403.2','U401.3',(34,.1,54,14)))
TRIALS=(('hot',125,'7628B',1.,0.),('fine',125,'7628B',.8,.25),
        ('shift',125,'7628B',1.,.5),('cold',-40,'nominal',1.,0.))


def snapshot(b,solver,label,temp,stack,ratio,offset):
    comparison={}
    for name in ('copper','y-copper'):
        with (HERE/(name+'-HOLD.csv')).open()as f:
            for q in csv.DictReader(f):
                comparison[q['port1'],q['port2']]=float(q['mOhm'])
    for net,drive,nodes,base in PRIMARY+LINKS:
        pins=nodes.split()
        h=round(ratio*base,6)
        R,info=resistance(solver,b,net,drive,pins,h=h,temp=temp,corner=temp>0,
                                stack=stack,offset=offset)
        print(label,net,np.diag(R).round(4),flush=True)
        for i,a in enumerate(pins):
            for j,c in enumerate(pins):
                current=R[i,j]
                ref=comparison.get((a,c))
                yield dict(case=label,stack=stack,temperature_C=temp,pitch_mm=h,offset=offset,
                       net=net,drive=drive,port1=a,port2=c,mOhm=current,
                       between_mOhm=R[i,i]+R[j,j]-2*current,old_hot_mOhm=ref if ref is not None else '',
                       scale=current/ref if ref else '',delta_mOhm=current-ref if ref is not None else '',
                       iterations=int(info[i,0]),residual_A=info[i,1])


def grounds(b,solver):
    for drive,nodes,bounds in GROUND:
        pins=nodes.split()
        for pitch,offset in ((.12,0.),(.10,.25)):
            R,info=resistance(solver,b,'GND',drive,pins,h=pitch,temp=125,corner=True,
                                stack='7628B',offset=offset,clip=box(*bounds))
            print('return',drive,pitch,np.diag(R).round(4),flush=True)
            for i,a in enumerate(pins):
                for j,c in enumerate(pins):
                    yield dict(drive=drive,port1=a,port2=c,temperature_C=125,
                            pitch_mm=pitch,offset=offset,mOhm=R[i,j],
                            between_mOhm=R[i,i]+R[j,j]-2*R[i,j],
                            iterations=int(info[i,0]),residual_A=info[i,1])


def extract(b,dest):
    with tempfile.TemporaryDirectory()as folder:
        solver=Path(folder)/'input'
        subprocess.run([os.environ.get('CXX','g++'),'-O3','-std=c++17','-ffp-contract=off',
                    str(HERE.parent/'design'/'foil.cpp'),'-o',solver],check=True)
        terminals=[]
        for case in TRIALS:
            terminals.extend(snapshot(b,solver,*case))
            write(dest/'pwm-terminals-HOLD.csv',terminals)
        returns=list(grounds(b,solver))
        write(dest/'pwm-returns-HOLD.csv',returns)


if __name__=='__main__':
    input_board.WIDTH=float(sys.argv[3]) if len(sys.argv)>3 else .90
    require(input_board.WIDTH in (.8,.9),'etch treatment')
    artwork.toolcheck()
    extract(json.loads(Path(sys.argv[1]).read_bytes()),Path(sys.argv[2]))
