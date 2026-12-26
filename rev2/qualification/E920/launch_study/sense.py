"""Actual supply and sense pickoff transfer. No credit for a lifted-source change."""
import csv
from itertools import product
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
sys.path.insert(0,str(BASE/'buck'))
import input_board as board
from inlet import require

PAIRS=(((36.788736,70.177864),(37.1666,69.8)),((37.1666,69.8),(37.925,69.8)))
SIGNAL=('R1401.1','C1409.1','U501.1','C1404.1','C1405.1','C1406.1',
        'C1407.1','R1409.1','R531.1')
RETURN=('R1404.2','U1401.10','U1401.1','C1408.2','C1404.2',
        'C1405.2','C1406.2','C1407.2','C502.2','C504.2','Q1402.2',
        'C503.2','C507.2','C534.2','C535.2','C536.2','C537.2','J701.2','J702.2','J703.2','J704.2')


def extract(work):
    # Read the release exactly as stored using the established layer list.
    source=BASE.parents[1]/'reviews/ASC-R2D-B3-E6-engineering/tools/extract.py'
    raw=source.read_text()
    require(raw.count('k.In2_Cu,k.B_Cu')==1,'layer list')
    script=work/'extract.py'
    script.write_text(raw.replace('k.In2_Cu,k.B_Cu','k.In2_Cu,k.In3_Cu,k.In4_Cu,k.B_Cu'))
    (work/'evidence').mkdir()
    shutil.copytree(BASE/'cad',work/'cad')
    subprocess.run([os.environ['PY'],script],cwd=work,check=True)
    b=json.loads((work/'evidence/board.json').read_bytes())
    with (BASE/'thermal/geometry-HOLD.csv').open()as f:
        r,=csv.DictReader(f)
    require(r['filled_K9_copper_sha256']==board.artwork.signature(b),'direct copper')
    return b


def sweep():
    board.artwork.toolcheck()
    with tempfile.TemporaryDirectory()as d:
        work=Path(d)
        solver=work/'electrodes'
        subprocess.run([os.environ.get('CXX','g++'),'-O3','-std=c++17','-ffp-contract=off',
            BASE/'design/foil.cpp','-o',solver],check=True)
        b=extract(work)
        def new(t):
            return (t['n']=='SENSOR_REG' and t['l']==0 and t['w']==.38 and
                    (tuple(t['a']),tuple(t['b']))in PAIRS)
        prior=dict(b,t=[t for t in b['t'] if not new(t)])
        require(len(prior['t'])==len(b['t'])-2,'route deletion control')
        clip=board.box(7.,17.,77.,84.)
        for kind,h,offset,w,correction in (
                ('open',.04,.50,.80,True),('thin',.05,.25,.80,True),
                ('fine',.04,.50,.80,True),('ordinary',.05,0.,.90,True),
                ('cold',.04,.50,1.,False)):
            for net,common,pins,n in (('SENSOR_REG','U1401.8',SIGNAL,2),('GND','U1401.4',RETURN,10)):
                g=net=='GND'
                if kind=='open' and g:continue
                pitch=h*2.5 if g else h
                params=dict(temp=125. if correction else -40.,h=pitch,offset=offset,
                      track_width=w,corner=correction,stack='7628B' if correction else 'nominal')
                if g:params['clip']=clip
                try:
                    R,data=board.foil.resistance(solver,prior if kind=='open' else b,net,common,
                                     pins,runs=range(n),**params)
                except ValueError as err:
                    require(kind=='open' and str(err)=='open electrode',str(err))
                    yield dict(case=kind,net=net,common=common,pitch=pitch,width=w,offset=offset,
                            drive='R1401.1',read='R1401.1',transfer_mOhm='open',residual_A='NA')
                    print('Disconnected pickup caught',flush=True)
                    continue
                require(kind!='open','deleted strap did not open')
                print(kind,net,R.diagonal().round(5),flush=True)
                for i,p in enumerate(pins[:n]):
                    for j,q in enumerate(pins):
                        yield dict(case=kind,net=net,common=common,pitch=pitch,width=w,offset=offset,
                            drive=p,read=q,transfer_mOhm=R[i,j],residual_A=data[i,1])


def read():
    with (HERE/'copper-HOLD.csv').open()as s:
        return list(csv.DictReader(s))


def estimates():
    records=read()
    for tag in ('thin','fine','ordinary','cold'):
        m={(q['drive'],q['read']):float(q['transfer_mOhm']) for q in records if q['case']==tag}
        for j,off,current,local,xpulse,ratio in product(
                range(701,705),(0.,10e-6,100.e-6),(.00055,.07585),(.0,.00207),
                (-.48,0.,.48),(5.25,5.30)):
            # Compare the previously simulated PS/SYNC return with PGND as
            # the current path, using U1401.4 as a common signal reference.
            port=f'J{j}.2'
            pg='U1401.10'
            ps='U1401.1'
            neg='R1404.2'
            plus='R1401.1'
            hf='C1408.2'
            fb=.00081
            sense=m[plus,'U501.1']*(current+local)+m[plus,plus]*fb
            # I_o enters the plane at J and leaves PGND. The divider current
            # enters R1404.2. Local x-pulse independently enters PGND and
            # exits at C1408.2, in both directions. All products are mV.
            chip=current*(m[neg,port]-m[neg,pg])+(fb+off)*(m[neg,neg]-m[neg,pg])
            pulse=xpulse*(m[neg,pg]-m[neg,hf])
            # Historical return drop = (Rjj−2RjPS+RpsPS)*Io.
            # Actual J voltage versus pin 4 subtracts RjPG*Io from Rjj*Io.
            delta_i=current*(m[pg,port]-2*m[ps,port]+m[ps,ps])
            delta_s=(fb+off)*(m[pg,port]-m[neg,port])
            delta_x=xpulse*(m[hf,port]-m[pg,port])
            delta_reg=sense-ratio*(chip+pulse)
            delta_j=delta_reg+delta_i+delta_s+delta_x
            yield dict(case=tag,port=port,off_uA=off*1e6,output_A=current,local_A=local,
                       Xdisturbance_A=xpulse,gain=ratio,top_mV=sense,foot_mV=chip+pulse,
                       return_mV=delta_i+delta_s+delta_x,command_mV=delta_reg,
                       terminal_mV=delta_j,slow=xpulse==0.)
