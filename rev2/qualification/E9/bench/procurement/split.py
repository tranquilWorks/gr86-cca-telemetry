"""Prepare a single alternate population for PCBA review. Never change the master CAD or BOM."""
import hashlib, argparse, csv, itertools, json, os, re, shutil, subprocess, tempfile, zipfile
from pathlib import Path
from quote import board, here, read, write, requests

assembly=board/'assembly'
from quote import allowed, selection

def routes():
    leads={r['mpn']:r for r in read(here/'uncoded.csv')}
    parts=read(assembly/'sourcing.csv')
    assert set(leads)=={r['MPN'] for r in parts if not r['code']}
    for r in parts:
        ref=r['refs']
        mpn=r['MPN']
        if r['code']:continue
        x=leads[mpn]
        assert x['listing'].startswith('https://')
        yield dict(refs=ref,mpn=mpn,qty25=r['net25'],qty50=r['net50'],
                   responsibility='owner' if ref=='U401' else 'assembler',
                   request='owner install only' if ref=='U401' else 'check catalog then global' if x['candidate_code'] else 'global exact MPN',
                   candidate_code=x['candidate_code'],listing=x['listing'],allocation='unconfirmed')

def check(extra):
    owner=selection(extra)
    split={}
    for name,key in [('BOM','Designator'),('CPL','Designator'),('SMT','Designator'),('manual','Designator'),
                     ('placements','Ref'),('contact-landmarks','reference')]:
        rows=read(assembly/(name+'.csv'))
        selected=[]
        for r in rows:
            keep=[s for s in r[key].split(',') if s not in owner]
            if keep:selected.append({**r,key:','.join(keep)})
        split[name]=selected
    refs=lambda k,f='Designator':{x for r in split[k] for x in r[f].split(',')}
    factory=refs('BOM')
    assert factory==refs('CPL')==refs('placements','Ref')==refs('contact-landmarks','reference')
    assert len(factory)==len(split['CPL'])==367-len(owner)
    assert factory==refs('SMT')|refs('manual') and not refs('SMT')&refs('manual')
    assert not factory&owner
    parts=json.loads((board/'parts.json').read_text())
    split['owner']=[{k:parts[r][k] for k in ('Reference','MPN','Manufacturer','Footprint','Value')} for r in sorted(owner)]
    traveler=read(here.parent/'first-article/record.csv')
    for r in traveler:
        r.update(owner_refs=' '.join(sorted(owner)),factory_qty=len(factory),
            factory_power='PROHIBITED - feedback incomplete' if owner&{'R122','R123'} else 'requires approved procedure')
    split['traveler']=traveler
    for n in (25,50):
        rows=requests(n,owner)
        assert {r['refs'] for r in rows if r['route']=='owner'}==owner
        assert sum(int(r['required']) for r in rows if r['refs']!='LOT' and r['route']!='owner')==len(factory)*n
        split['RFQ-'+str(n)]=rows
    from quote import physical,audit,terms
    import datetime
    for n in (25,50):
        now=datetime.date(2026,12,16)
        rows=[dict(r,issuer='SIM',quote_id='test',quote_date=str(now),valid_through=str(now),
              lifecycle='active',allocated=r['required'],moq=1,loss=0,buy=r['required'],unit_usd=1,
              lead_days=1,approved_route=physical(r['refs'],owner)) for r in split['RFQ-'+str(n)]]
        approvals={r:dict(ref=r,failure='synthetic',approved_by='test',approval='test') for r in extra}
        if extra:
            try:audit(rows,n,now,owner)
            except ValueError as e:assert 'approval' in str(e)
            else:raise AssertionError('exception accepted without evidence')
        assert audit(rows,n,now,owner,approvals)==367*n+13
    # Issue all three controlled schedule identities with this population.
    for label,n in [('A',25),('B',25),('pool',50)]:
        template=read(board/f'checks/46c/lot-{label}.csv')
        split['lot-'+label]=[dict(base,**line) for base,line in zip(template,split['RFQ-'+str(n)],strict=True)]
    return split

def packet(dest,extra):
    split=check(extra)
    dest.mkdir(parents=True,exist_ok=False)
    for key,rows in split.items():write(dest/(key+'.csv'),rows)
    with tempfile.TemporaryDirectory() as tmp:
        pcb='GR86_Rev1.kicad_pcb'
        shutil.copy(board/'cad/GR86_Rev1.kicad_pro',tmp)
        work=Path(tmp)/pcb
        subprocess.run([os.environ['PY'],board.parent/'stencil.py',board/'cad'/pcb,dest/'placements.csv',work,dest/'excluded.json'],check=True)
        subprocess.run([os.environ['K9'],'pcb','export','gerbers','--layers','F.Paste,B.Paste','-o',str(dest)+'/',work],check=True)
    shifted=set(extra)-{'C407'}
    assert set(json.loads((dest/'excluded.json').read_text()))==set(json.loads((board/'checks/excluded.json').read_text()))|shifted
    # Compare every aperture command, coordinate and object tag with the frozen review baseline.
    with zipfile.ZipFile(board/'checks/plots-HOLD.zip') as original:
        for side,ext in [('F','gtp'),('B','gbp')]:
            name='GR86_Rev1-'+side+'_Paste.'+ext
            expected=original.read('HOLD/'+name).decode()
            if side=='F':
                for r in shifted:
                    expected,num=re.subn(r'%TO.C,'+r+r'\*%\n(?:X-?\d+Y-?\d+D03\*\n){2}%TD\*%\n','',expected)
                    assert num==1
            def norm(s):
                return [l for l in s.splitlines() if not l.startswith(('%TF.CreationDate','G04 Created by KiCad','%ADD')) and not re.fullmatch('D[0-9]+[*]',l)]
            def flashes(s):
                aperture=None
                definitions=dict(re.findall(r"^%ADD(\d+)(.*)$",s,re.M))
                for line in s.splitlines():
                    if re.fullmatch('D[0-9]+[*]',line):aperture=definitions[line[1:-1]]
                    if line.endswith('D03*'):yield aperture,line
            actual=(dest/name).read_text()
            assert norm(actual)==norm(expected) and list(flashes(actual))==list(flashes(expected)),name
            print('PASS paste',sorted(selection(extra)),side,len(list(flashes(actual))),
                  hashlib.sha256(repr((norm(actual),list(flashes(actual)))).encode()).hexdigest())
    (dest/'HOLD.txt').write_text('Review only. Use both replacement paste layers with this population. No power or functional test before owner feedback parts are fitted and verified.\n')

if __name__=='__main__':
    if not __debug__:raise SystemExit('assertions required')
    parser=argparse.ArgumentParser()
    parser.add_argument('directory',nargs='?',type=Path)
    parser.add_argument('extra',nargs='*')
    args=parser.parse_args()
    if args.directory:packet(args.directory,args.extra)
    else:
        write(here/'assembler.csv',list(routes()))
        for size in range(3):
            for extra in itertools.combinations(sorted(allowed),size):
                with tempfile.TemporaryDirectory() as tmp:
                    packet(Path(tmp)/'out',extra)
                    print('PASS',sorted(selection(extra)),367-len(selection(extra)),'factory, matching paste')
