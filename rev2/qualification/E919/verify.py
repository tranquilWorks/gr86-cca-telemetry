"""Reproduce evidence, including negative controls. Never release hardware."""
import argparse
from pathlib import Path
from hashlib import sha256
from urllib.parse import unquote
import re,sys,subprocess,os,csv,json

E=Path(__file__).resolve().parent
R=E.parents[2]
review=R/'rev2/reviews/B3-E9/4633528'
def require(x,why):
    if not x:raise SystemExit('Verification failed at '+str(why))
def digest(p):return sha256(p.read_bytes()).hexdigest()
def inventory():
    files=sorted(p for p in E.rglob('*')if p.is_file()and p!=E/'SHA256SUMS'
             and '__pycache__' not in p.parts and p.suffix not in ('.pyc','.kicad_prl')
             and not p.name.endswith('.lck'))
    require(all(not p.is_symlink()for p in files),'unexpected link')
    result=''.join(f'{digest(p)}  {p.relative_to(E)}\n'for p in files)
    require(result==(E/'SHA256SUMS').read_text(),'candidate inventory or local changes')
    print('Matched',len(files),'sealed E919 files',flush=True)
def history():
    require(digest(E.parent/'E916/SHA256SUMS')=='c24523502730227b81c38f51100d1deea57cd5f4c1aa14c4378ba57f20452e74','E916 distinction')
    require(digest(E.parent/'E917/SHA256SUMS')=='32f71f82dc9284a93c47adc5f9afb8d489fb0dd1ac9317a0c92ae3e9c4544020','E917 inputs')
    require(digest(E.parent/'E918/SHA256SUMS')=='c237d14357a41fa3fbbe8141c2efc9fe376cf47a09f1927426cf501ce0710912','E918 inputs')
    for name,h in [('PERSISTENT.md','3e2ff06354b3b46e169ea8d7859153d6a33507aae805781e4d4ce64766adf555'),
                   ('INDEPENDENT.md','d59e052fd7cb859fe075464604f235d55867a70c7dd1f7fe950e14bfe744200c'),
                   ('GR86_E918_Checks_4633528.py','4ef33d7a29721a366fa655c1b684a18f8107abddd4a84e3288fbffc26500c5f1')]:
        require(digest(review/name)==h,name)
    if (R/'.git').exists():
        for path,h in [('qualification/E918','bf6eb7ee88afca31bd975e3e44716900ba6991bd'),
                       ('qualification/E9/firmware-source','9bf970e7fa18a0eea42b33212136529eceb22982'),
                       ('reviews/B3-E9/54cac7d','08f6577c1450208bfb833171bd1624c328818ece'),
                       ('qualification/E913','c86669ae021b219a9b6e173f3a81fd9aea3e728e'),
                       ('qualification/E914','c4788eb2da0e4a4246e338f1e8b83dd280cc7049'),
                       ('qualification/E915','53ceb24135a8e9f851c0b8aaa4abf2d21c18c213'),
                       ('qualification/E916','934c942140c2ececceabed84948ad58d01eee080'),
                       ('qualification/E917','fb71ea19dfed5e7b4e50a9693d5caa1132e65089'),
                       ('reviews/B3-E9/e6a6e9c','60d5956a3f33c109df767fa6ef732d33ed1a0910'),
                       ('reviews/B3-E9/f4c8288','ad431376cd4d80d29939f8f623d0ee01a04db22c'),
                       ('reviews/B3-E9/8d9e71d','f25ca3584c271114bc5aee528ab1c38acc60afe5')]:
            require(subprocess.check_output(['git','rev-parse','HEAD:rev2/'+path],cwd=R,text=True).strip()==h,path)
            require(not subprocess.check_output(['git','status','--porcelain','--','rev2/'+path],cwd=R),path+' changes')
    require('Matched 596 sealed E918 files' in (E/'provenance/preflight.txt').read_text(),'preflight')
    lines=(E/'provenance/reproduction.txt').read_text()
    for marker in ['fsync at 1672 ms, PG=0','I05 reproduced.', 'A03 U405 powered throughout outage accepted',
                   '1.25432410 A','Misses 108/108','-0.336519 V','Clearance pairs 48, tracks 40, pins 20',
                   'Selected historical observations reproduced. No hardware approval.']:
        require(marker in lines,marker)
    require('Traceback' not in lines,'historical controls')
    require(digest(E/'cad/GR86_Rev1.kicad_pcb')=='8b2a4518eb2b04822e65ea62d78296465465d0555f618cf90699eb1575421b5d','PCB identity')
    require(digest(E/'checks/native.xml')=='8041b9380412e5baa6f84c1f9979c0e78215310454f8e5f55b647a09bd337336','netlist identity')
    require(digest(E/'parts.json')=='5db8777acd5378d6dec1d839a470139f5c4711a9c5590ec69d279b82fd777df9','BOM identity')
    require(digest(E/'inspection/inspection-HOLD.sha256')=='a4ce6fda1a6ad569abdcecd78bc6cf65bbf08b7fab0d374ae9e8c8eea401ccc9','inspection identity')
    require('36 fresh core tables match byte for byte' in (E/'provenance/converter.txt').read_text(),'power replay')
    require('PASS 13 offline command replays' in (E/'provenance/inspection.txt').read_text(),'inspection replay')
    require('Native evidence reproduced. Unconnected board. HOLD.' in (E/'provenance/native.txt').read_text(),'CAD replay')
def links():
    n=0
    for p in [*E.rglob('*.md'),review/'RESULTS.md',review/'PROGRESS.md',R/'rev2/reviews/CURRENT.md']:
        if (E/'firmware-source') in p.parents:continue # Unmodified upstream documentation may assume a full project checkout.
        for link in re.findall(r'\]\(([^)\n]+)\)',p.read_text()):
            if link.startswith(('https://','http://')):continue
            name,_,anchor=unquote(link).partition('#')
            dest=(p.parent/name).resolve() if name else p
            require(dest.is_relative_to(R) and dest.exists(),(p,link))
            if anchor and dest.suffix=='.md':
                headings=re.findall(r'^#+\s+(.+)$',dest.read_text(),re.M)
                require(anchor in [re.sub(r'[^\w -]','',h.lower()).replace(' ','-')for h in headings],(p,link))
            n+=1
    print('Checked',n,'local links and anchors',flush=True)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--full',action='store_true',help='include fresh CAD, simulator and offline inspection replays')
    a=p.parse_args()
    require(__debug__ and not os.environ.get('PYTHONOPTIMIZE'),'Python assertions required')
    env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1','OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1'}
    env.pop('GR86_I05_CUSTODY',None)
    os.environ.pop('GR86_I05_CUSTODY',None)
    inventory();history();links()
    subprocess.run(['sha256sum','--quiet','-c','inspection/inspection-HOLD.sha256'],cwd=E,env=env,check=True)
    for script,args in [('design/compare.py',[]),('design/fit.py',[]),('factory/ledger.py',[]),
                        ('recorder/dropouts.py',[]),('images/verify.py',[]),
                        ('buck/verify.py',['--replay']if a.full else []),
                        ('auxiliary/report.py',['--spice']if a.full else []),
                        ('inspection/verify.py',[]if a.full else ['--quick'])]:
        subprocess.run([sys.executable,'-B',script,*args],cwd=E,check=True,env=env,timeout=1200)
    if a.full:
        for job in ['design/replay.sh','firmware-source/firmware/rev1/check.sh']:
            subprocess.run(['bash',job],cwd=E,check=True,env=env,timeout=1200)
    inventory()
    print('Evidence checks complete. Unrouted engineering candidate. Both lots HOLD.')
if __name__=='__main__':main()
