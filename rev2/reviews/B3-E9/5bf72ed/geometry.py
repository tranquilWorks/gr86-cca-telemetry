"""Optional E9.4 spacing experiment. No files are written to the checkout."""
from pathlib import Path
import hashlib, shutil, subprocess, sys, tempfile
root = Path(sys.argv[1]).resolve() / 'rev2/qualification/E9/cad'
manifest = root.parent/'SHA256SUMS'
assert hashlib.sha256(manifest.read_bytes()).hexdigest()=='413954eb8e5ae71da9300bfa72639ec12aeed0824cc03fa9ae20b8e2e0bd92ac'
print('KiCad',subprocess.check_output(['kicad-cli','version'],text=True).strip(), flush=True)
with tempfile.TemporaryDirectory() as temp:
    for mode in ('as_drawn','wider','outward'):
        c = Path(temp)/mode
        shutil.copytree(root,c)
        path = c/'GR86_Rev1.kicad_pcb'
        text = path.read_text()
        for ref,old_cent,old_width,height,ext in [('R1401',.825,.8,.95,.4),('R1403',.95,.9,1.2,.3)]:
            a = text.index('property "Reference" "'+ref+'"')
            b = text.index('\n\t)',a)
            part = text[a:b]
            size = f'(size {old_width:g} {height:g})'
            assert part.count(size)==2 and part.count(f'{old_cent:g} 0')==2,ref
            if mode=='wider' and ref=='R1401':
                part = part.replace(size,'(size 0.9 1.2)').replace('0.825 0)','0.95 0)')
            if mode=='outward':
                part = part.replace(size,f'(size {old_width+ext:g} {height:g})').replace(f'{old_cent:g} 0',f'{old_cent+ext/2:g} 0')
            text = text[:a]+part+text[b:]
        path.write_text(text)
        report = c/'drc.txt'
        subprocess.run(['kicad-cli','pcb','drc','--refill-zones','--all-track-errors','--severity-all','--schematic-parity','-o',str(report),str(path)],check=True,stdout=subprocess.PIPE)
        print(mode, report.read_text(), sep='\n ', flush=True)
print('Spacing only. Paste, mask, footprint library, production tolerance and contact reliability have no approval.')
