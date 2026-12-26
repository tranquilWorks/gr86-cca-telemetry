"""Positive and return transfer of the unissued supervisors. All units mm and milliohms."""
from pathlib import Path
import csv
from hashlib import sha256
import io
import json
import math
import os
import sys
import subprocess
from tempfile import TemporaryDirectory

import parts
from ten_stage import E, scratch
from k_routes import UV

HERE=parts.HERE
SPLIT='9f9c379f5e6baf99f8316436d811842d9283ea1f166d38847fa98dbfdd732264'
BRIDGE='cb76ab91f3fea1ddf9ae40ca4d4409a89b380ca4cb1b760ee807ff99de709289'
STITCH='e52d205116a81c3120a2632390811bb513da570f4ebb1e3afc35997fb4ec442e'
TAGS={'single':UV,'split':SPLIT,'bridge':BRIDGE,'stitch':STITCH}
DIRECT=('5V_SOURCE','L121.2','R128.1 C127.1 C128.1 C131.1 C136.1 C140.1 C1401.1 R123.1',.05)
PATHS=(DIRECT,('3V3_ISO_IN','R151.2','U152.1',.04),
        ('3V3_VIN','U152.9','C162.1 C175.1 U151.1 U151.2 U151.16 C151.1 C152.1 R160.1 R415.1',.05),
        ('GPS_5V_IN','R401.2','U403.1',.04),('GPS_3V3','U403.5','U401.1',.04))
CORNERS=(('hot',125,'7628B',1.,0.),('fine',125,'7628B',.8,.25),
         ('shift',125,'7628B',1.,.5),('cold',-40,'nominal',1.,0.))


def matrix(b,tag,solver,which):
    sys.path.insert(0,str(E/'design'))
    import foil
    from shapely.geometry import box
    def solve(port,base,width,name,temp,stack,offset,clip=None):
        net,ref,loads=port
        nodes=loads.split()
        kwargs=dict(h=base,temp=temp,corner=temp>0,stack=stack,offset=offset,clip=clip,track_width=width)
        r,info=foil.resistance(solver,b,net,ref,nodes,**kwargs)
        print(tag,which,width,name,net,base,r.diagonal().round(6),flush=True)
        for i,p in enumerate(nodes):
            for j,q in enumerate(nodes):
                yield dict(layout=tag,geometry=TAGS[tag],sweep=which,width=width,case=name,
                    stack=stack,temp_C=temp,pitch=base,phase=offset,net=net,drive=ref,source=p,read=q,
                    mOhm='%.10g'%r[i,j],between_mOhm='%.10g'%(r[i,i]+r[j,j]-2*r[i,j]),
                    iterations=int(info[i,0]),residual_A='%.9g'%info[i,1])
    extra=' U156.2' if tag!='single' else ''
    main=('+5V','R128.2','R151.1 R401.1 U1401.12 R906.1 U155.2'+extra,.04)
    if which=='loaded':
        for width in (.8,.9):
            for key,temp,stack,ratio,offset in CORNERS:
                for net,ref,loads,pitch in (main,*PATHS):
                    yield from solve((net,ref,loads),round(pitch*ratio,6),width,key,temp,stack,offset)
    elif which=='tap':
        for h in (.11,.075,.06):
            yield from solve(main[:3],h,.8,'access',125,'7628B',0.)
    elif which=='return':
        # Keep both protected regulator grounds, switch input and detector
        # electrodes independent. This is a clipped DC foil observation.
        assert tag=='split'
        g=('GND','U123.2','U156.1 U156.3 U156.5 U155.5 R141.2 U152.5 C142.2 C186.2')
        for h,offset in ((.12,0.),(.10,.25)):
            yield from solve(g,h,.8,'return',125,'7628B',offset,box(18,-8,70,42))
    else:
        raise AssertionError(which)


def save(data):
    out=io.StringIO()
    writer=csv.DictWriter(out,list(data[0]),lineterminator='\n')
    writer.writeheader()
    writer.writerows(data)
    return out.getvalue().encode()


def perform(work,tag,which,dest):
    scratch(work)
    b=(work/'sorted.json').read_bytes()
    assert sha256(b).hexdigest()==TAGS[tag]
    assert not dest.is_relative_to(E.parents[2])
    with TemporaryDirectory() as d:
        solver=Path(d)/'foil'
        subprocess.run([os.environ.get('CXX','g++'),'-std=c++17','-O3','-ffp-contract=off',
                        E/'design/foil.cpp','-o',solver],check=True)
        result=list(matrix(json.loads(b),tag,solver,which))
    dest.write_bytes(save(result))
    print('Completed',len(result),tag,which)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=5:
        raise SystemExit('Supply a verified scratch project, label, sweep and scratch output file.')
    perform(Path(sys.argv[1]).resolve(),*sys.argv[2:4],Path(sys.argv[4]).resolve())
