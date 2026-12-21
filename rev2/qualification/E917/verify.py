"""Reproduce evidence, including negative controls. Never release hardware."""
import argparse
from pathlib import Path
from hashlib import sha256
from urllib.parse import unquote
import re,sys,subprocess,os,csv,json

E=Path(__file__).resolve().parent
R=E.parents[2]
review=R/'rev2/reviews/B3-E9/e6a6e9c'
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
    print('Matched',len(files),'sealed E917 files',flush=True)
def history():
    require(digest(E.parent/'E916/SHA256SUMS')=='c24523502730227b81c38f51100d1deea57cd5f4c1aa14c4378ba57f20452e74','E916 distinction')
    for name,h in [('INDEPENDENT.md','ffea31e7627352c7f2961bf0971a96d4f4de8ea5546bcb6f2b86cc84ef18ab3f'),
                   ('GR86_E916_Checks_e6a6e9c.py','c0046eb4f4584cb1356e67e595c27832b42052e5a075641edaca68808ec250d7')]:
        require(digest(review/name)==h,name)
    if (R/'.git').exists():
        for path,h in [('qualification/E913','c86669ae021b219a9b6e173f3a81fd9aea3e728e'),
                       ('qualification/E914','c4788eb2da0e4a4246e338f1e8b83dd280cc7049'),
                       ('qualification/E915','53ceb24135a8e9f851c0b8aaa4abf2d21c18c213'),
                       ('qualification/E916','934c942140c2ececceabed84948ad58d01eee080'),
                       ('reviews/B3-E9/f4c8288','ad431376cd4d80d29939f8f623d0ee01a04db22c'),
                       ('reviews/B3-E9/8d9e71d','f25ca3584c271114bc5aee528ab1c38acc60afe5')]:
            require(subprocess.check_output(['git','rev-parse','HEAD:rev2/'+path],cwd=R,text=True).strip()==h,path)
            require(not subprocess.check_output(['git','status','--porcelain','--','rev2/'+path],cwd=R),path+' changes')
    require((E/'provenance/old.txt').read_text().splitlines()[-1]=='FAIL. The gap checker accepted an impossible reset attribution in review-only mode.','old attribution')
    lines=(E/'provenance/sibling.txt').read_text().splitlines()
    require([line for line in lines if line.startswith('FINDING.')]==[
        'FINDING. Recurrent limiting during the issued 14 V write simulation.',
        'FINDING. Out-of-window synthetic CAN samples survived staged sequence review.',
        'FINDING. Same request reached pack after partial nonblank first reads on both targets.'],'updated three findings')
    require(not any('Traceback' in line for line in lines),'sibling setup')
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
    inventory();history();links()
    for script,args in [('design/compare.py',[]),('design/fit.py',[]),('factory/ledger.py',[]),
                        ('buck/verify.py',['--replay']if a.full else []),('buck/comparison.py',[]),
                        ('auxiliary/report.py',['--spice']if a.full else []),
                        ('inspection/verify.py',[]if a.full else ['--quick'])]:
        subprocess.run([sys.executable,'-B',script,*args],cwd=E,check=True,env=env,timeout=600)
    if a.full:subprocess.run(['bash','design/replay.sh'],cwd=E,check=True,env=env,timeout=600)
    inventory()
    print('Evidence checks complete. Unrouted engineering candidate. Both lots HOLD.')
if __name__=='__main__':main()
