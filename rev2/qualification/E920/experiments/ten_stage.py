"""Rebuild one isolated higher-retention layout and its internal check films.
Do not merge the trial project, produce a fabrication bundle or upload any files.
"""
from pathlib import Path
import os
import argparse
import json
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from hashlib import sha256
from overlay import E, HERE, MARK, PCB, extract_file
import ten_native as trial

PARENT='6336da91507fb06dad61b83387dd0f436b414441b2adaa2e6e4bb6bb765d7328'
GEO='21bc922899fd204de7d38ca422f8283e97b5411ebb342e87817df407e5abfbb0'
KEY='GR86_Rev1'


def run(work,*args):
    subprocess.run(args,cwd=work,check=True)


def scratch(work):
    if not __debug__ or work.is_relative_to(E) or not (work/MARK).is_file():
        raise ValueError('Use a separate disposable directory')
    assert sha256((E/PCB).read_bytes()).hexdigest()==PARENT


def prepare(work,previous=None,precision=False,kemet=False,balance=False,spread=False,aged=False):
    if work.is_relative_to(E) or work.exists() or not __debug__:
        raise ValueError('Use a new disposable directory outside the issue')
    work.mkdir()
    assert not (balance and not kemet) and not (kemet and (previous is not None or precision))
    assert not (spread and not balance)
    assert not (aged and not spread)
    name='aged' if aged else 'spread' if spread else 'balanced' if balance else 'kemet' if kemet else 'precision' if precision else 'mixed' if previous is None else 'paired'
    assert not (precision and previous)
    (work/MARK).write_text(f'Unfitted {name} bank. HOLD. Never submit.\n')
    scratch(work)
    base=E
    if previous is not None:
        scratch(previous)
        assert sha256((previous/'sorted.json').read_bytes()).hexdigest()==GEO
        assert (previous/'audit.json').read_bytes()==(HERE/'ten-layout-HOLD.json').read_bytes()
        base=previous
    shutil.copytree(base/'cad',work/'cad')
    (work/'evidence').mkdir()
    extract_file(work/'extract.py')
    k9,k10=[os.environ[k] for k in ('K9','K10')]
    mod=HERE/('d_native.py' if aged else 'c_native.py' if spread else 'b_native.py' if balance else 'k_native.py' if kemet else 'precision_native.py' if precision else 'ten_native.py' if previous is None else 'pair_native.py')
    sch=str(Path(PCB).with_suffix('.kicad_sch'))
    run(work,sys.executable,'-B',mod,'sheet')
    for stem,path in [('native',sch),('parent',base/sch)]:
        run(work,k9,'sch','export','netlist','--format','kicadxml','-o',stem+'.xml',path)
    run(work,os.environ['PY'],'-B',mod,'board')
    run(work,os.environ['PY'],'-B','extract.py')
    for app,v,refill in [(k9,'9',[]),(k10,'10',['--refill-zones'])]:
        run(work,app,'sch','erc','--severity-all','--format','json','-o',
            'erc'+('' if v=='9' else v)+'.json',sch)
        run(work,app,'pcb','drc','--severity-all','--schematic-parity','--all-track-errors',
            *refill,'--format','json','-o','drc'+v+'.json',PCB)


def films(work,pair=None,precision=None,kemet=None):
    assert not (kemet and (pair or precision))
    assert not (pair and precision)
    scratch(work)
    # Use the ordinary stencil gate with a separate, exact population.
    base=json.loads((E/'parts.json').read_bytes())
    balance=getattr(kemet,'CHANGES',{})
    for item in ET.parse(work/'native.xml').findall('components/comp'):
        ref=item.get('ref')
        if kemet and ref in kemet.BASE+kemet.EXTRA:
            fields={f.get('name'):f.text or '' for f in item.findall('fields/field')}
            if ref in balance:
                pn,code,value=balance[ref]
                if getattr(kemet,'FULL_SIZE',False):
                    fp=kemet.MID if ref=='C216' else kemet.SMALL
                    want='1.90' if ref=='C216' else '2.8'
                elif hasattr(kemet,'MID'):
                    fp=kemet.SMALL if ref=='C185' else kemet.MID
                    want='1.40' if ref=='C185' else '1.90'
                else:
                    fp=kemet.SMALL
                    want='1.45'
                assert item.findtext('value')==value
                assert fields['Height']==want+' mm review envelope'
            else:
                import k_native
                pn,code,fp=k_native.PART,'C1893295',k_native.FOOT
                assert fields['Height']=='2.8 mm review envelope'
            assert fields['Assembly']=='FACTORY_SMT' and fields['LCSC']==code
            assert fields['MPN']==fields['SupplierMPN']==pn and fields['Manufacturer']=='KEMET'
            assert fields['ProcurementRoute']=='JLC_LIBRARY_RECHECK'
            assert item.findtext('footprint')=='RevB:'+fp
            fields.update(Footprint=item.findtext('footprint'))
            fields.update(dnp=False,Value=item.findtext('value'))
            base[ref]=fields
        elif precision and ref in precision.ALL:
            fields={f.get('name'):f.text or '' for f in item.findall('fields/field')}
            assert fields['Assembly']=='FACTORY_SMT'
            assert fields['MPN']==(precision.PART if ref=='R415' else 'TNPW08051M00BEEA')
            assert fields['LCSC']==('C3956729' if ref=='R415' else base[ref]['LCSC'])
            assert item.findtext('footprint')=='RevB:'+precision.FOOT
            fields.update(dnp=False,Value=item.findtext('value'))
            base[ref]=fields
        elif pair and ref=='C409':
            fields={f.get('name'):f.text or '' for f in item.findall('fields/field')}
            assert fields['Assembly']=='FACTORY_SMT' and fields['LCSC']=='C3853302'
            assert fields['MPN']==pair.PART and fields['Manufacturer']=='TDK'
            assert fields['ProcurementRoute']=='JLC_LIBRARY_RECHECK'
            assert item.findtext('footprint')=='RevB:E920_CGA4'
            fields.update(dnp=False,Value=item.findtext('value'))
            base[ref]=fields
        elif not (precision or kemet) and (ref in trial.BASE+trial.EXTRA or (pair and ref in pair.BASE+pair.EXTRA)):
            fields={f.get('name'):f.text or '' for f in item.findall('fields/field')}
            assert fields['Assembly']=='FACTORY_SMT' and not fields['LCSC']
            assert fields['MPN']==trial.PART and fields['Manufacturer']=='Taiyo Yuden'
            assert fields['ProcurementRoute']=='GLOBAL_UNCONFIRMED'
            assert item.findtext('footprint')=='RevB:'+trial.FOOT
            fields.update(dnp=False,Value=item.findtext('value'))
            base[ref]=fields
    assert len(base)==(508 if balance else 506 if kemet else 498 if precision else 509 if pair else 507)
    pop={k for k,v in base.items() if v.get('Assembly','').startswith('FACTORY_') and not v['dnp']}
    assert len(pop)==(460 if balance else 458 if kemet else 450 if precision else 461 if pair else 459) and 'U401' not in pop
    (work/'parts.json').write_text(json.dumps(base,sort_keys=True))
    (work/'refs.csv').write_text('Ref\n'+''.join(k+'\n' for k in sorted(pop)))
    (work/'factory').mkdir()
    (work/'stencil').mkdir()
    shutil.copyfile(E/'factory/stencil.py',work/'factory/stencil.py')
    mask='F.Mask,B.Mask'
    output='stencil/'+KEY+'.kicad_pcb'
    run(work,os.environ['PY'],'-B','factory/stencil.py',PCB,'refs.csv',output,'excluded.json')
    for version in ('9','10'):
        k=os.environ['K'+version]
        out='read'+version
        run(work,k,'pcb','export','pos','--format','csv','--units','mm','--exclude-dnp',
            '-o',out+'.csv',PCB)
        for layers,source in [(mask,PCB),('F.Paste,B.Paste',output)]:
            run(work,k,'pcb','export','gerbers','--precision','6','--layers',layers,
                '-o',out+'/',source)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    a=p.parse_args()
    work=a.work.resolve()
    prepare(work)
    films(work)
    run(work,os.environ['CAM'],'-B',HERE/'ten_read.py',work)
    scratch(work)
    assert (work/'audit.json').read_bytes()==(HERE/'ten-layout-HOLD.json').read_bytes()


if __name__=='__main__':
    main()
