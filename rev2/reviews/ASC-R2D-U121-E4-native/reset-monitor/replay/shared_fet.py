"""Use the fitted, lower-charge Q122 device in both switch positions and compare using unchanged gate charge laws."""
from pathlib import Path
import argparse,re,json,hashlib,shutil
def write(a):
    f=a.src/'trial.cir';s=f.read_text();lines=s.splitlines()
    line=lambda expr:next(x for x in lines if x.startswith(expr+' '))
    old=line('Mupper');s=s.replace(old,old.replace('upper_channel','lower_channel'))
    def expr(k):return line(k).split(' I=',1)[1]
    for hi,lo,renames in [('Bqshi','Bqslo',(('v(gl,ls)','v(gh,sw)'),('v(cqslo)','v(cqshi)'))),('Bqhi','Bqlo',(('v(sw,gl)','v(vin,gh)'),('v(cqlo)','v(cqhi)')))]:
        body=expr(lo)
        for old,new in renames:body=body.replace(old,new)
        s=s.replace(line(hi),line(hi).split(' I=',1)[0]+' I='+body)
    s=s.replace(line('Rgh'),line('Rgh').rsplit(' ',1)[0]+' '+line('Rgl').split()[-1])
    s=s.replace(line('Cdshi'),line('Cdshi').rsplit(' ',1)[0]+' '+line('Cdslo').split()[-1])
    a.out.mkdir(parents=True,exist_ok=True);(a.out/'trial.cir').write_text(s);shutil.copyfile(a.src/'vendor.lib',a.out/'vendor.lib')
    assert 'Mupper vin gh sw sw lower_channel' in s and 'Mlower sw gl ls ls lower_channel' in s
    (a.out/'binding.json').write_text(json.dumps(dict(Q121='BUK9M120-100EX',Q122='BUK9M120-100EX',parent_sha256=hashlib.sha256(f.read_bytes()).hexdigest(),deck_sha256=hashlib.sha256(s.encode()).hexdigest()),indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('src','out'):p.add_argument(n,type=Path)
    write(p.parse_args())
