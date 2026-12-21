"""Re-evaluate the upstream E912 path using actual KiCad 9 geometry and foil solver."""
from pathlib import Path
import os
import sys
import subprocess
import tempfile
import json
from common import E,compare,require

sys.path.insert(0,str(E/'design'))
import foil

# Include the load and display branch simultaneously on the common trace.
PATHS={
 'RAW_12V':('F1.3',{'F101.1':.8,'F1101.1':.9}),
 'FUSED_12V':('F101.2',{'D101.2':.8}),
 'REV_BLOCKED_12V':('D101.1',{'Q101.2':.8}),
 'PROTECTED_12V':('Q101.3',{'R109.1':.8}),
 'BUCK_FEED':('R109.2',{'R110.1':.8}),
 '5V_VIN':('R110.2',{'U121.21':.8}),
 'DISPLAY_FUSED_RAW':('F1101.2',{'D1111.2':.9}),
 'DISPLAY_RECTIFIED':('D1111.1',{'Q1103.2':.9}),
 'DISPLAY_LIMITED':('Q1103.3',{'U1101.1':.9}),
 'DISPLAY_VIN_PROTECTED':('U1101.15',{'J705.1':.9})}


def cases(b,solver):
    for tag,temp,stack,h,corner,offset in (
          ('nominal',25,'nominal',.05,False,0.),
          ('hot',125,'nominal',.05,True,0.),
          ('process',125,'7628B',.05,True,0.),
          ('shift',125,'7628B',.05,True,.5),
          ('fine',125,'7628B',.04,True,0.),
          ('hot80',125,'nominal',.05,True,0.),
          ('process80',125,'7628B',.05,True,0.),
          ('shift80',125,'7628B',.05,True,.5),
          ('fine80',125,'7628B',.04,True,0.)):
        line=.80 if tag.endswith('80')else(.90 if corner else 1.)
        for net,(drive,loads) in PATHS.items():
            resistance,details=foil.resistance(solver,b,net,drive,list(loads),
                           h=h,temp=temp,corner=corner,stack=stack,offset=offset,track_width=line)
            amps=foil.np.array(list(loads.values()))
            drops=resistance@amps
            for i,(pin,current) in enumerate(loads.items()):
                hi=1-i if len(loads)==2 else i
                yield dict(case=tag,temperature_C=temp,stack=stack,pitch_mm=h,line_width=line,
                   offset_fraction=offset,net=net,source=drive,port=pin,A=current,
                   self_mOhm=float(resistance[i,i]),
                   transfer_mOhm=float(resistance[i,hi]) if hi!=i else 0.,
                   drop_mV=float(drops[i]),net_mW=float(drops@amps),steps=int(details[i,0]),
                   residual_A=float(details[i,1]),energy_mW=float(details[i,2]))


def run(b,write=False):
    require(__debug__,'enable assertions')
    with tempfile.TemporaryDirectory()as folder:
        solver=Path(folder)/'supply'
        subprocess.run([os.environ.get('CXX','g++'),'-O3','-std=c++17','-ffp-contract=off',
                        str(E/'design/foil.cpp'),'-o',solver],check=True)
        compare('supply-HOLD.csv',cases(b,solver),write)


if __name__=='__main__':
    run(json.loads(Path(sys.argv[1]).read_bytes()),sys.argv[2:]==['--write'])
