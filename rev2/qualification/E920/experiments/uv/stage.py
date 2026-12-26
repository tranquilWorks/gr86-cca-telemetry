"""Generate the separate U155 or U155/U156 board, in a new directory only."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import shutil
import sys
import xml.etree.ElementTree as ET
import parts as p

from ten_stage import E, PCB, MARK, KEY, scratch, run, extract_file
from k_routes import plot

HERE=p.HERE
def project(work,dual=False):
    if not __debug__ or work.is_relative_to(E) or work.exists():
        raise ValueError('New scratch path required outside the candidate')
    work.mkdir()
    (work/MARK).write_text('Unfitted UV supervisor, HOLD. Never submit.\n')
    scratch(work)
    shutil.copytree(E/'cad',work/'cad')
    (work/'evidence').mkdir()
    extract_file(work/'extract.py')
    sch=str(Path(PCB).with_suffix('.kicad_sch'))
    run(work,sys.executable,'-B',HERE/('tap.py' if dual else 'parts.py'),'sheet')
    for stem,path in [('new',sch),('parent',E/sch)]:
        run(work,os.environ['K9'],'sch','export','netlist','--format','kicadxml',
            '-o',stem+'.xml',path)
    run(work,os.environ['PY'],'-B',HERE/('tapboard.py' if dual else 'board.py'))
    run(work,os.environ['PY'],'-B','extract.py')
    run(work,os.environ['K9'],'sch','export','pdf','-o','review-HOLD.pdf',sch)
    for v,refill in [('9',[]),('10',['--refill-zones'])]:
        app=os.environ['K'+v]
        run(work,app,'sch','erc','--severity-all','--format','json','-o',
            'erc'+('' if v=='9' else v)+'.json',sch)
        run(work,app,'pcb','drc','--severity-all','--schematic-parity','--all-track-errors',
            *refill,'--format','json','-o','drc'+v+'.json',PCB)

def stencils(work,dual=False):
    import tap
    q=tap if dual else p
    scratch(work)
    base=json.loads((E/'parts.json').read_bytes())
    for item in ET.parse(work/'new.xml').findall('components/comp'):
        r=item.get('ref')
        if r not in q.ALL:
            continue
        f={k.get('name'):k.text or '' for k in item.findall('fields/field')}
        assert f['Assembly']=='FACTORY_SMT' and f['MPN']==f['SupplierMPN']
        assert f['LCSC'] and f['Height']
        f.update(Footprint=item.findtext('footprint'),Value=item.findtext('value'),dnp=False)
        base[r]=f
    assert len(base)==(509 if dual else 505)
    pop={r for r,d in base.items()if d.get('Assembly','').startswith('FACTORY_') and not d['dnp']}
    assert len(pop)==(461 if dual else 457) and 'U401' not in pop
    (work/'parts.json').write_text(json.dumps(base,sort_keys=True))
    (work/'refs.csv').write_text('Ref\n'+''.join(k+'\n' for k in sorted(pop)))
    (work/'factory').mkdir()
    (work/'stencil').mkdir()
    shutil.copyfile(E/'factory/stencil.py',work/'factory/stencil.py')
    output='stencil/'+KEY+'.kicad_pcb'
    run(work,os.environ['PY'],'-B','factory/stencil.py',PCB,'refs.csv',output,'excluded.json')
    for version in ('9','10'):
        app=os.environ['K'+version]
        out='read'+version
        (work/out).mkdir()
        run(work,app,'pcb','export','pos','--format','csv','--units','mm','--exclude-dnp',
            '-o',out+'.csv',PCB)
        for layers,source in [('F.Mask,B.Mask',PCB),('F.Paste,B.Paste',output)]:
            run(work,app,'pcb','export','gerbers','--precision','6','--layers',layers,
                '-o',out+'/',source)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work',type=Path)
    parser.add_argument('--split',action='store_true')
    args=parser.parse_args()
    work=args.work.resolve()
    project(work,args.split)
    stencils(work,args.split)
    plot(work)
