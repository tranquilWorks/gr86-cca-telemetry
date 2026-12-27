"""Independent A06 optical supplement, three issued modes. No release operation."""
from pathlib import Path
import argparse,csv,json,hashlib,re,sys

MODES=('MONITOR','HYBRID','WIRED')
SOURCE='id,acquired_us,visible_value'
VIEW='camera_us,oil_id,psi10,rpm_id,rpm,low'
KEYS='mode,run_id,box_sha256,logger_sha256,error_us,start_us,stop_us'
E=Path(__file__).resolve().parents[1]

def require(cond,detail):
    if not cond:raise ValueError(detail)

def entire(p,fields):
    require(p.is_file() and not p.is_symlink(),p.name+' file')
    with p.open(encoding='ascii',newline='') as f:
        it=csv.reader(f,strict=True)
        header=fields.split(',')
        require(next(it,None)==header,p.name+' header')
        for line in it:
            require(len(line)==len(header),p.name+' width')
            yield line

def whole(s):
    require(re.fullmatch(r'(0|[1-9][0-9]{0,15})',s),'whole units')
    return int(s)

def truth(path,maximum):
    result={}
    t=-1
    for row in entire(path,SOURCE):
        k,a,v=map(whole,row)
        require(k==len(result)+1 and a>t and v<=maximum,path.name+' order or range')
        result[k]=(a,v)
        t=a
    require(result,path.name+' evidence')
    return result

def margins(times,start,end):
    # Each change occurred between two camera observations, not
    # necessarily at the second one. Use the adverse ends of both
    # intervals. Only count changes entirely within the test.
    safe=[(lo,hi) for lo,hi in times if start<=lo and hi<end]
    require(len(safe)>=20,'too few distinct changes')
    # First window is [start,start+1s). After each event might
    # have passed, the twentieth next event must fit within 1s.
    gaps=[safe[19][1]-start+1,end-safe[-20][0]]
    gaps.extend(b[1]-a[0] for a,b in zip(safe,safe[20:]))
    return 1000000-max(gaps)

def assess(data,interval,camera,truths,error):
    a,b=interval
    require(0<error<=1000 and b>=a+60000000 and a>=250000,'duration or uncertainty')
    before=[0,0]
    seen=[None,None]
    events=[[],[]]
    ages=0
    previous=None
    blank=None
    last_oil=0
    earliest_oil=0
    for row in camera:
        t=whole(row[0])
        if previous is None:require(t+error<a,'camera preroll')
        else:require(previous<t and t-previous+2*error<=5000,'camera coverage')
        require(row[5]=='0','unexpected LOW on uncommissioned screen')
        for i,k in enumerate((1,3)):
            key,val=row[k:k+2]
            in_window=a<=t+error and t-error<=b
            if key==val=='':
                require(not in_window,'missing visible glyph')
                seen[i]=None
                if i==0 and t-error>b and blank is None:
                    require(last_oil>0,'no numeric oil')
                    blank=t-last_oil+2*error
                continue
            require(not (i==0 and blank is not None),'stale redisplay')
            idx,y=map(whole,(key,val))
            require(idx in truths[i] and idx>=before[i],'missing or reordered acquisition')
            source,expected=truths[i][idx]
            require(t-source>=2*error and y==expected,'glyph or causality mismatch')
            if i==0:
                if earliest_oil:
                    # Charge through this exposure even on replacement.
                    ages=max(ages,t-last_oil+2*error)
                if seen[i]!=y:
                    # The camera only proves a change of glyph. Assign
                    # each run to the earliest causal subsequence of the
                    # independent stimulus. A skipped identical candidate
                    # cannot be ruled out by relabeling with a newer ID.
                    earliest_oil+=1
                    while earliest_oil<idx and truths[i][earliest_oil][1]!=y:
                        earliest_oil+=1
                    require(earliest_oil<=idx and truths[i][earliest_oil][1]==y,
                            'ambiguous oil order')
                    last_oil=truths[i][earliest_oil][0]
                ages=max(ages,t-last_oil+2*error)
                require(ages<=250000,'stale pressure')
            if in_window:
                require(seen[i] is not None,'no numeric preroll')
                if idx!=before[i] and y!=seen[i]:
                    events[i].append((previous-error,t+error))
            before[i],seen[i]=idx,y
        previous=t
    require(previous is not None and previous-error>=b+250000,'camera postroll')
    # Cut the independent pressure stimulus at b and do not restart it.
    require(truths[0][len(truths[0])][0]+error<=b,'post-cut pressure source')
    require(blank is not None and blank<=250000,'late optical extinction')
    spare=[margins(times,a,b) for times in events]
    require(min(spare)>=0,'rolling 20 Hz')
    return dict(mode=data,changes=list(map(len,events)),rolling_spare_us=spare,
                oldest_psi_us=ages,extinction_spare_us=250000-blank)

def verify(folder):
    def sha(name):return hashlib.sha256((E/'images'/name).read_bytes()).hexdigest()
    expected=sha('dash_link.ino.bin'),sha('cca_telemetry.ino.bin')
    sessions=set()
    results={}
    for row in entire(folder/'index.csv',KEYS):
        mode,run,box,logger,e,t0,t1=row
        require(mode in MODES and mode not in results and run not in sessions and
                re.fullmatch(r'[A-Za-z0-9-]{4,64}',run) and (box,logger)==expected,'session or image')
        sessions.add(run)
        d=folder/mode
        require(d.is_dir() and not d.is_symlink(),'missing mode')
        sources=truth(d/'oil.csv',1500),truth(d/'rpm.csv',16383)
        results[mode]=assess(mode,(whole(t0),whole(t1)),entire(d/'camera.csv',VIEW),sources,whole(e))
    require(set(results)==set(MODES),'mode coverage')
    return results

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('folder',type=Path)
    try:
        print(json.dumps(verify(ap.parse_args().folder),sort_keys=True))
        print('Arithmetic only. Inspect actual captures and links to each serial. HOLD.')
    except (OSError,ValueError,csv.Error) as exc:
        sys.exit('REFUSED A06 '+str(exc))
