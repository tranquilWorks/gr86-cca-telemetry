"""A06 controls from an independent clock. No station or hardware calls."""
import csv, hashlib, subprocess, sys
from pathlib import Path
from tempfile import TemporaryDirectory
import visibility as v

A,B=1000000,61000000
N=0
def refuse(fn,reason):
    global N
    try:fn()
    except ValueError as ex:
        if reason not in str(ex):raise
        N+=1
        return
    raise RuntimeError('accepted '+reason)

def emit(path,header,rows):
    with path.open('w',newline='') as f:
        f.write(header+'\n')
        csv.writer(f).writerows(rows)

def main(root):
    def app(name):return hashlib.sha256((v.E/'images'/(name+'.ino.bin')).read_bytes()).hexdigest()
    index=[]
    for mode in v.MODES:
        d=root/mode
        d.mkdir()
        index.append([mode,'cycle-'+mode,app('dash_link'),app('cca_telemetry'),4,A,B])
        times=list(range(A-50000,B,40000))
        truth=tuple({k:(t,bias+k%90) for k,t in enumerate(times,1)} for bias in (555,3500))
        rows=[]
        for t in range(A-20000,B+260001,4000):
            i=min(len(times),1+(t-times[0]-10000)//40000)
            oil=['',''] if t>B+20000 else [str(i),str(truth[0][i][1])]
            rows.append([str(t),*oil,str(i),str(truth[1][i][1]),'0'])
        for name,s in zip(('oil','rpm'),truth):
            emit(d/(name+'.csv'),v.SOURCE,((i,*x) for i,x in s.items()))
        emit(d/'camera.csv',v.VIEW,rows)
    emit(root/'index.csv',v.KEYS,index)
    live=[sys.executable,'-B',str(v.E/'operator'/'visibility.py'),str(root)]
    ok=subprocess.run(live,capture_output=True,text=True)
    if ok.returncode or any(mode not in ok.stdout for mode in v.MODES):raise RuntimeError(ok.stderr)
    for k,bad in ((0,'MONITOR'),(1,index[0][1]),(2,'f'*64),(3,'e'*64),(4,'0'),(5,A+1)):
        alt=[r[:] for r in index]
        alt[-1][k]=bad
        emit(root/'index.csv',v.KEYS,alt)
        refuse(lambda:v.verify(root),'session' if k<4 else 'duration')
    emit(root/'index.csv',v.KEYS,index[1:])
    refuse(lambda:v.verify(root),'mode coverage')
    emit(root/'index.csv',v.KEYS,index)
    def test(c=rows,s=truth):
        v.assess('MONITOR',(A,B),c,s,4)
    for k in range(2):
        c=[r[:] for r in rows]
        s=list(truth)
        s[k]={i:(t,500) for i,(t,_) in s[k].items()}
        for r in c:
            if r[1+2*k]:r[2+2*k]='500'
        refuse(lambda:test(c,s),'too few distinct changes' if k else 'stale pressure')
    refuse(lambda:v.margins([],A,B),'too few distinct changes')
    # Near the cut, leave an unchanged glyph and relabel it with
    # a second acquisition of the identical value. No new glyph is visible.
    z=[x[:] for x in rows]
    first,last=len(times)-4,len(times)
    agefrom,value=truth[0][first]
    same=dict(truth[0])
    same[last]=(truth[0][last][0],value)
    for r in z:
        t=int(r[0])
        if agefrom+10000<=t<=B+120000:
            r[1:3]=[str(first if t<B else last),str(value)]
    assert B+124000-agefrom>250000
    refuse(lambda:test(z,(same,truth[1])),'stale pressure')
    m=root/'MONITOR'
    emit(m/'oil.csv',v.SOURCE,((i,*x) for i,x in same.items()))
    emit(m/'camera.csv',v.VIEW,z)
    late=subprocess.run(live,capture_output=True,text=True)
    if late.returncode!=1 or 'REFUSED A06 stale pressure' not in late.stderr:raise RuntimeError(late)
    # Claim the newer sample from the first possible observation of
    # that ID. The first matching acquisition was never labeled.
    last_at=same[last][0]
    for r in z:
        t=int(r[0])
        if agefrom+10000<=t<=last_at:
            r[1:3]=[str(first-1),str(same[first-1][1])]
        elif last_at<t<=B+120000:r[1]=str(last)
    refuse(lambda:test(z,(same,truth[1])),'stale pressure')
    emit(m/'oil.csv',v.SOURCE,((i,*x) for i,x in truth[0].items()))
    emit(m/'camera.csv',v.VIEW,rows)
    stale={i:(t-260000,x) for i,(t,x) in truth[0].items()}
    refuse(lambda:test(s=(stale,truth[1])),'stale pressure')
    for n,k,bad,msg in (
            (10,1,['50000'],'missing or reordered'),(10,2,['500'],'glyph'),
            (10,1,['',''],'missing visible'),(100,3,['',''],'missing visible'),
            (4,1,['',''],'preroll'),(10,5,['1'],'LOW'),(6,0,[rows[7][0]],'coverage'),
            (-2,1,rows[-70][1:3],'stale redisplay')):
        c=[r[:] for r in rows]
        c[n][k:k+len(bad)]=bad
        refuse(lambda:test(c),msg)
    s=dict(truth[0])
    s[1]=(int(rows[0][0])+1,s[1][1])
    refuse(lambda:test(s=(s,truth[1])),'causality')
    c=[r[:] for r in rows]
    for r in c:
        if not r[1]:r[1:3]=[str(len(times)),str(truth[0][len(times)][1])]
    refuse(lambda:test(c),'stale pressure')
    for r in c:
        if int(r[0])>=B+240000:r[1:3]=['','']
    refuse(lambda:test(c),'late optical extinction')
    refuse(lambda:test(rows[:-5]),'camera postroll')
    for n in range(1020,1100):rows[n][3:5]=rows[1019][3:5]
    refuse(test,'rolling 20 Hz')
    # Exactly 20 Hz with perfect phase versus 1 us too late.
    events=[(t,t) for t in range(10000,2000000,50000)]
    if v.margins(events,0,2000000)!=0:raise RuntimeError('equality')
    events[21]=(events[21][0],events[21][1]+1)
    if v.margins(events,0,2000000)!=-1:raise RuntimeError('overrun')
    emit(d/'camera.csv',v.VIEW,rows)
    bad=subprocess.run(live,capture_output=True,text=True)
    if bad.returncode!=1 or 'REFUSED A06 rolling 20 Hz' not in bad.stderr:raise RuntimeError(bad)
    print(f'PASS three 60 s A06 camera controls, {N} refusals, boundary and live CLI. Synthetic HOLD.')

if __name__=='__main__':
    with TemporaryDirectory() as tmp:main(Path(tmp))
