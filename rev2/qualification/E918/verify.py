"""Reproduce evidence, including negative controls. Never release hardware."""
import argparse
from pathlib import Path
from hashlib import sha256
from urllib.parse import unquote
import re,sys,subprocess,os,csv,json

E=Path(__file__).resolve().parent
R=E.parents[2]
review=R/'rev2/reviews/B3-E9/54cac7d'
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
    print('Matched',len(files),'sealed E918 files',flush=True)
def history():
    require(digest(E.parent/'E916/SHA256SUMS')=='c24523502730227b81c38f51100d1deea57cd5f4c1aa14c4378ba57f20452e74','E916 distinction')
    require(digest(E.parent/'E917/SHA256SUMS')=='32f71f82dc9284a93c47adc5f9afb8d489fb0dd1ac9317a0c92ae3e9c4544020','E917 inputs')
    for name,h in [('PERSISTENT.md','a5f3d436c47e5d778a312965694625ecb02d859e3350203a25f4eac08c0f0646'),
                   ('INDEPENDENT.md','da3182be8f1d57f9e3841edfc76dc595582d84b30f4b8bc376ea8b07cb59389a'),
                   ('GR86_E917_Checks_54cac7d.py','5297497b2990cdcf6c87d83320a8cd653b1eff570bbefb1255081c6a19b1c36a')]:
        require(digest(review/name)==h,name)
    if (R/'.git').exists():
        for path,h in [('qualification/E913','c86669ae021b219a9b6e173f3a81fd9aea3e728e'),
                       ('qualification/E914','c4788eb2da0e4a4246e338f1e8b83dd280cc7049'),
                       ('qualification/E915','53ceb24135a8e9f851c0b8aaa4abf2d21c18c213'),
                       ('qualification/E916','934c942140c2ececceabed84948ad58d01eee080'),
                       ('qualification/E917','fb71ea19dfed5e7b4e50a9693d5caa1132e65089'),
                       ('reviews/B3-E9/e6a6e9c','60d5956a3f33c109df767fa6ef732d33ed1a0910'),
                       ('reviews/B3-E9/f4c8288','ad431376cd4d80d29939f8f623d0ee01a04db22c'),
                       ('reviews/B3-E9/8d9e71d','f25ca3584c271114bc5aee528ab1c38acc60afe5')]:
            require(subprocess.check_output(['git','rev-parse','HEAD:rev2/'+path],cwd=R,text=True).strip()==h,path)
            require(not subprocess.check_output(['git','status','--porcelain','--','rev2/'+path],cwd=R),path+' changes')
    require('Matched 541 sealed E917 files' in (E/'provenance/preflight.txt').read_text(),'preflight')
    lines=(E/'provenance/reproduction.txt').read_text()
    for marker in ['-5.337 / -4.725 mV','mV 0.62034','mV 15.6713','3.475942 V',
                   '3.511611 V','um -28.668','after_i04 reused True Pack','Review evidence only. HOLD.']:
        require(marker in lines,marker)
    require('Traceback' not in lines,'historical controls')
    require(digest(E/'cad/GR86_Rev1.kicad_pcb')=='3b471e125da322533aa67cd65d43598c4593fc36c95a2a2042048dbfd5eca7b1','PCB identity')
    require(digest(E/'checks/native.xml')=='1a68f6381827620f2682865e7ef13b02c9f63dc85cbb0f0b1cb9e04a66ee290c','netlist identity')
    require(digest(E/'parts.json')=='1d68d8073ec822d196caf7ce0cd70e96614cbd6e33439c015cc9771850ca1cba','BOM identity')
def links():
    n=0
    for p in [*E.rglob('*.md'),review/'RESULTS.md',review/'PROGRESS.md',R/'rev2/reviews/CURRENT.md']:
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
                        ('buck/verify.py',['--replay']if a.full else []),
                        ('auxiliary/report.py',['--spice']if a.full else []),
                        ('inspection/verify.py',[]if a.full else ['--quick'])]:
        subprocess.run([sys.executable,'-B',script,*args],cwd=E,check=True,env=env,timeout=1200)
    if a.full:subprocess.run(['bash','design/replay.sh'],cwd=E,check=True,env=env,timeout=1200)
    inventory()
    print('Evidence checks complete. Unrouted engineering candidate. Both lots HOLD.')
if __name__=='__main__':main()
