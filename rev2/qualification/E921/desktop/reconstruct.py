"""Stream validated GR1 families to separate, loss-aware boot timelines."""
import argparse,bisect,contextlib,csv,datetime as dt,hashlib,io,json,math,re,sys
from collections import defaultdict
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'firmware-source/firmware/rev1/tools'))
import read_session as gr
from analysis import Review
from clock_path import advance

def dump(p,obj):
    p.write_text(json.dumps(obj,indent=2,allow_nan=False)+'\n')

class Clock:
    """Only interpolate between adjacent, uniquely paired PPS and dated RMC observations."""
    def __init__(self,qualified):
        self.qualified=qualified
        self.decisions=defaultdict(list)
        self.conflicts=[]
        self.points=[]
        self.breaks=[]
        self.edges=[]
        self.fixes=[]
        self.sentences=defaultdict(list)
        self.retractions=defaultdict(list)
        self.disputed={}
        self.pending={}
        self.by_epoch={}
        self.utc_starts=[]
        self.intervals=[]
        self.starts=[]

    def add(self,r):
        if r['kind']=='fix_disposition':self.decisions[r['epoch_id']].append(r)
        if r['kind']=='pps':
            self.edges.append(r)
        if r['kind']=='gga' and not r['fix_quality']:
            self.retractions[r['utc_ms_of_day']].append(r['mono_us'])
        if r['kind'].startswith('rmc_'):
            self.sentences[r['epoch_id']].append(r)
        if r['kind']=='rmc_utc':
            self.fixes.append(r)

    def finish(self):
        # GGA may retract a fix before or after the RMC arrives. Pair only
        # within the firmware freshness window. Time of day alone repeats daily.
        epochs=defaultdict(list)
        for f in self.fixes:
            epochs[self.utc(f)].append(f['epoch_id'])
        has_position=any(x['kind']=='rmc_position' for g in self.sentences.values() for x in g)
        for epoch,group in self.sentences.items():
            utc=[r for r in group if r['kind']=='rmc_utc']
            if len(utc)!=1 or len({r['kind'] for r in group})!=len(group):
                self.disputed[epoch]='missing or duplicate RMC evidence'
                continue
            f=utc[0]
            self.by_epoch[epoch]=f
            if has_position and len(group)!=3:
                self.disputed[epoch]='incomplete RMC group'
            elif len(epochs[self.utc(f)])!=1:
                self.disputed[epoch]='duplicate solution time'
            elif any(r['mono_us']!=f['mono_us'] or r['fix_valid']!=f['fix_valid'] for r in group):
                self.disputed[epoch]='inconsistent RMC fragments'
            elif f['fix_valid'] and any(abs(t-f['mono_us'])<=500000 for t in self.retractions[f['utc_ms_of_day']]):
                self.disputed[epoch]='GGA reports no fix'
        for epoch in self.decisions.keys() | self.by_epoch.keys():
            z=self.decisions.get(epoch,[])
            f=self.by_epoch.get(epoch)
            if not f or not f.get('provisional') or not f['fix_valid']:
                if z:self.disputed[epoch]='orphan disposition'
                continue
            complete={'rmc_position','rmc_velocity'}<={x['kind'] for x in self.sentences[epoch]}
            if (not z and complete and epoch not in self.disputed and f is self.fixes[-1]
                and epoch==next(reversed(self.sentences))):
                self.pending[epoch]='unconfirmed final solution'
                continue
            retract=(len(z)==2 and z[0]['confirmed'] and not z[1]['confirmed']
                     and 0<=z[1]['mono_us']-z[0]['mono_us']<=500000)
            if ((len(z)!=1 and not retract) or not complete or
                any(self.utc(f)!=self.utc(d) or d['mono_us']<f['mono_us'] for d in z)):
                self.disputed[epoch]='incomplete or conflicting provisional fix'
            elif not z[-1]['confirmed']:
                self.disputed[epoch]='withdrawn by GNSS'
        observations=defaultdict(list)
        for f in self.fixes:
            if f['epoch_id'] in self.pending:continue
            if f['epoch_id'] in self.disputed:
                f=dict(f,fix_valid=False)
            if f['utc_ms_of_day']%1000==0 or not f['fix_valid']:
                observations[f['mono_us']].append(f)
        times=sorted(observations)
        previous=None
        anchor=None
        feasible=None
        seen=set()
        for edge in self.edges:
            t=edge['mono_us']
            a,b=bisect.bisect_left(times,t),bisect.bisect_right(times,t+450000)
            candidates=[f for k in times[a:b] for f in observations[k]]
            if (len(candidates)!=1 or not candidates[0]['fix_valid'] or
                    edge['edges_since_service']!=1 or not edge['cadence_plausible'] or
                    abs(edge['interval_us']-1000000)>250):
                previous=None
                continue
            f=candidates[0]
            utc=self.utc(f)
            count=edge['edge_count']
            if utc in seen or f['epoch_id'] is None:
                previous=None
                continue
            seen.add(utc)
            current=dict(boot_us=t,utc_us=utc,count=count,epoch=f['epoch_id'],
                         uncertainty_us=self.qualified+250 if self.qualified else None)
            # Losing eligibility for interpolation resets previous, never
            # the feasible interval for the same running oscillator.
            point = dict(current, uncertainty_us=(self.qualified or 0)+250)
            dt_boot = t-anchor['boot_us'] if anchor else 0
            possible = advance(feasible,point,max(0,dt_boot))
            if anchor:
                dt_utc=utc-anchor['utc_us']
                pulses=(count-anchor['count'])&0xffffffff
                if dt_boot<=0 or dt_utc<=0 or possible is None or dt_utc!=pulses*1000000:
                    self.conflicts.append(dict(left=anchor,right=current,
                        reason='empty PPS interval' if possible is None else 'PPS count, boot or UTC discontinuity'))
                    self.breaks.append(t)
                    previous=None
                    # Continue collecting diagnostics, never certify this block.
                    possible = advance(None,point,0)
            feasible=possible
            anchor=current
            if self.qualified:
                self.points.append(current)
            if previous:
                old,base,n,epoch=previous
                if (utc-base==1000000 and abs(t-old-1000000)<=250 and
                    (count-n)&0xffffffff==1 and epoch!=f['epoch_id'] and
                    not any(not x['fix_valid'] for k in times[bisect.bisect_left(times,old):a] for x in observations[k])):
                    self.starts.append(old)
                    self.utc_starts.append(base)
                    self.intervals.append(dict(run=len(self.breaks),first_count=n,last_count=count,start_us=old,end_us=t,proposed_utc_us=base,
                        drift_ppm=t-old-1000000,phase_us=f['mono_us']-t,qualified=self.qualified))
            previous=(t,utc,count,f['epoch_id'])
        if self.conflicts:
            for interval in self.intervals:
                interval.update(qualified=None,quarantined=True)

    @staticmethod
    def utc(f):
        days=(dt.date.fromisoformat(f['date'])-dt.date(1970,1,1)).days
        return days*86400000000+1000*f['utc_ms_of_day']

    def solution(self,r):
        epoch=r['epoch_id']
        reason=self.disputed.get(epoch) or self.pending.get(epoch)
        f=self.by_epoch.get(epoch)
        unknown=dict(boot_us=None,utc_us=None,uncertainty_us=None)
        if reason or not f or not r['fix_valid']:
            return dict(unknown,time_quality=reason or 'invalid fix')
        if self.conflicts:
            return dict(unknown,time_quality='clock conflict')
        utc=self.utc(f)
        if not self.qualified:
            return dict(unknown,time_quality='phase unverified')
        # Receipt time is monotonic even when civil time steps backwards.
        i=bisect.bisect_right(self.starts,r['mono_us'])-1
        while i>=0 and self.intervals[i]['end_us']>=r['mono_us']-450000:
            if 0<=utc-self.utc_starts[i]<=1000000:break
            i-=1
        if i>=0 and 0<=utc-self.utc_starts[i]<=1000000 and (
                self.intervals[i]['run']==bisect.bisect_right(self.breaks,r['mono_us'])):
            x=self.intervals[i]
            t=x['start_us']+round((utc-self.utc_starts[i])*(x['end_us']-x['start_us'])/1e6)
            if 0<=r['mono_us']-t<=450000:
                return dict(boot_us=t,utc_us=utc,uncertainty_us=self.qualified+250,time_quality='paired')
        return dict(unknown,time_quality='outside verified solution interval')

    def map(self,t):
        if self.conflicts:
            return None,None,'clock conflict'
        i=bisect.bisect_right(self.starts,t)-1
        if i>=0:
            x=self.intervals[i]
            if t<=x['end_us']:
                if self.qualified:
                    return (x['proposed_utc_us']+round((t-x['start_us'])*1e6/(x['end_us']-x['start_us'])),
                            self.qualified+250,'paired')
                return None,None,'phase unverified'
            if t-x['end_us']<=2000000:
                return None,None,'holdover unqualified'
        return None,None,'unknown'

def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1<<20),b''):
            h.update(block)
    return h.hexdigest()

def decode(parts,root,phase,alignment,windows):
    state=gr.FamilyState(filename_family=parts[0][0].stem.upper() if parts.get(0) else None)
    report=dict(decoder='E9.21',clock_points=[],segments=[],gaps=[],end='unknown, no clean-stop marker',
                alignment=alignment,clock_bound_us=phase)
    clocks=defaultdict(lambda:Clock(phase))
    block=0
    with (root/'observations.jsonl').open('w') as raw:
        for i in range(max(parts)+1):
            if i not in parts or len(parts[i])!=1:
                report['gaps'].append(dict(segment=i,reason='missing or ambiguous segment',duration_us=None))
                break
            p=parts[i][0]
            record=dict(name=p.name,sha256=sha(p),size=p.stat().st_size)
            report['segments'].append(record)
            errors=io.StringIO()
            class Sink:
                last=0
                def write(self,s):
                    nonlocal block
                    if not s.strip():return
                    r=json.loads(s)
                    if r['kind']=='header':report['header']=r
                    elif r['kind']=='identity':
                        if r['family']!=p.stem.upper():raise ValueError('filename vs recording family')
                        report.setdefault('identity',r)
                    else:
                        if errors.tell()!=self.last:
                            block+=1
                            self.last=errors.tell()
                            report['gaps'].append(dict(segment=i,sequence=r['sequence'],reason='sequence gap',duration_us=None))
                        t=r['mono_us']
                        report['boot_min']=min(t,report.get('boot_min',t))
                        report['boot_max']=max(t,report.get('boot_max',t))
                        clocks[block].add(r)
                        raw.write(json.dumps(dict(r,segment=i,block=block,source=p.name))+'\n')
            with p.open('rb') as f,contextlib.redirect_stderr(errors):
                try:bad=gr.read(f,None,Sink(),family=state)
                except ValueError as e:
                    print(str(e),file=errors);bad=True
            record.update(valid_bytes=state.verified_bytes,
                          diagnostics=errors.getvalue().splitlines())
            record['tail_bytes']=record['size']-record['valid_bytes']
            if bad:
                report['gaps'].append(dict(segment=i,reason='invalid or truncated',duration_us=None))
                break
    report['unjoined']=[p.name for files in parts.values() for p in files
                        if p.name not in {x['name'] for x in report['segments']}]
    if 'identity' not in report:report['review']='unit and boot unknown, never join by filename alone'
    # Only negative evidence may cross a lost-record boundary. Clocks in
    # this call belong to a single identity-checked mount chain. Mark every
    # plausible match before selecting anchors. Positive decisions stay local.
    withdrawn=defaultdict(list)
    no_fix=defaultdict(list)
    for c in clocks.values():
        for epoch,decisions in c.decisions.items():
            for d in decisions:
                if not d['confirmed']:
                    withdrawn[epoch,c.utc(d)].append(d['mono_us'])
        for tod,times in c.retractions.items():
            no_fix[tod].extend(times)
    for c in clocks.values():
        for f in c.fixes:
            epoch=f['epoch_id']
            utc=c.utc(f)
            times=[f['mono_us']]+[d['mono_us'] for d in c.decisions.get(epoch,())
                                 if d['confirmed'] and c.utc(d)==utc]
            if any(0<=stamp-t<=500000 for stamp in withdrawn.get((epoch,utc),()) for t in times):
                c.disputed[epoch]='withdrawn by GNSS'
            if any(abs(stamp-f['mono_us'])<=500000 for stamp in no_fix.get(f['utc_ms_of_day'],())):
                c.disputed[epoch]='GGA reports no fix'
    last_pair=None
    for number,c in clocks.items():
        c.finish()
        if c.conflicts:
            report['review']='clock discontinuity'
            report.setdefault('clock_conflicts',[]).extend(dict(block=number,identity=report.get('identity'),**x) for x in c.conflicts)
        else:
            report['clock_points'].extend(dict(block=number,**p) for p in c.points)
        if c.pending:
            report.setdefault('unconfirmed_tail',[]).extend(dict(block=number,epoch_id=e,reason=v)
                                                            for e,v in c.pending.items())
        if c.disputed:
            report.setdefault('fix_conflicts',[]).extend(dict(block=number,epoch_id=e,reason=v)
                                                         for e,v in c.disputed.items())
        for interval in c.intervals:
            if not interval['qualified']:continue
            pair=interval['start_us'],interval['proposed_utc_us']
            if last_pair and (pair[0]<=last_pair[0] or pair[1]<=last_pair[1]):
                report['clock_reversal']=True
            last_pair=pair
    dump(root/'anchors.json',{b:c.intervals for b,c in clocks.items()})
    if alignment and (not alignment.get('version') or not alignment.get('unit') or
                      alignment.get('unit')!=report.get('identity',{}).get('unit')):
        raise ValueError("alignment needs a version and matching unit")
    review=Review(root,alignment,windows)
    with (root/'observations.jsonl').open() as raw,(root/'timeline.jsonl').open('w') as rows:
        last=None
        latest={}
        endpoints={}
        for line in raw:
            r=json.loads(line)
            clock=clocks[r['block']]
            r['source_block']=r['block']
            r['block']+=sum(len(c.breaks) for i,c in clocks.items() if i<r['source_block'])+bisect.bisect_right(clock.breaks,r['mono_us'])
            if r['block']!=last and last is not None:
                print(json.dumps(dict(kind='gap',duration_us=None)),file=rows)
            last=r['block']
            # Producers enqueue asynchronously. Compare against the high-water
            # mark, not just the preceding record (a chain can drift backwards).
            high=latest.get(last,0)
            # One 10 Hz interval plus 25 ms service allowance for the
            # legacy recorder, which grouped GNSS ahead of queued ADC.
            budget=125000 if any(not x.get('provisional') for x in clock.fixes[:1]) else 20000
            if r['mono_us']+budget<high:
                report['clock_reversal']=True
                report.setdefault('queue_conflicts',[]).append(dict(block=last,high_us=high,observed_us=r['mono_us']))
            latest[last]=max(high,r['mono_us'])
            utc,error,q=clock.map(r['mono_us'])
            r.update(utc_us=utc,uncertainty_us=error,time_quality=q,boot_us=r['mono_us'])
            if r['kind'].startswith('rmc_'):
                stamp=clock.solution(r)
                if r['epoch_id'] in clock.disputed or r['epoch_id'] in clock.pending:
                    r['fix_valid']=False
                    for key in ('latitude_deg','longitude_deg','speed_m_s','course_deg'):
                        if key in r:r[key]=None
                r['timing']=dict(solution=stamp,receipt=dict(boot_us=r['mono_us'],utc_us=utc,
                    uncertainty_us=error,time_quality=q))
                r['solution_latency_us']=None if stamp['boot_us'] is None else r['mono_us']-stamp['boot_us']
            if r['kind']=='oil':
                inputs=r.get('inputs',{})
                times=dict(signal=inputs.get('signal_us'),reference=inputs.get('reference_us'),
                           calculation=r.get('filter',{}).get('mono_us'),publication=r['mono_us'])
                r['timing']={}
                for key,stamp in times.items():
                    u,e,quality=clock.map(stamp) if stamp is not None else (None,None,'missing')
                    if stamp is not None and bisect.bisect_right(clock.breaks,stamp)!=bisect.bisect_right(clock.breaks,r['mono_us']):
                        u,e,quality=None,None,'clock break'
                    r['timing'][key]=dict(boot_us=stamp,utc_us=u,uncertainty_us=e,time_quality=quality)
                r['filter_latency_us']=None  # response is frequency dependent
            if utc is not None:
                entry=dict(utc_us=utc,uncertainty_us=error,block=last,boot_us=r['mono_us'])
                bounds=endpoints.setdefault(last,dict(first=entry,last=entry))
                if utc<bounds['first']['utc_us']:bounds['first']=entry
                if utc>bounds['last']['utc_us']:bounds['last']=entry
            review.observe(r)
            print(json.dumps(r,separators=(',',':')),file=rows)
        for gap in report['gaps']:
            if 'sequence' not in gap:print(json.dumps(dict(kind='gap',**gap)),file=rows)
    report['verified_blocks']=endpoints
    if endpoints and not report.get('clock_reversal'):
        report['first_verified']=endpoints[min(endpoints)]['first']
        report['last_verified']=endpoints[max(endpoints)]['last']
    review.finish()
    dump(root/'manifest.json',report)
    return report

def run(files,out,phase=None,alignment=None,windows=()):
    if phase is not None and (type(phase) is not int or phase<=0):
        raise ValueError('positive measured phase bound required')
    out.mkdir()
    families=defaultdict(lambda:defaultdict(list))
    for p in files:
        if re.fullmatch(r'[0-9a-fA-F]{8}\.(GR1|[0-9a-fA-F]{3})',p.name,re.I):
            if p.suffix=='.000' or not p.is_file():raise ValueError('invalid segment '+p.name)
            i=0 if p.suffix.upper()=='.GR1' else int(p.suffix[1:],16)
            families[(p.parent.resolve(),p.stem.upper())][i].append(p)
    if not families:raise ValueError('no GR1 families')
    results=[]
    for j,((directory,name),parts) in enumerate(sorted(families.items())):
        folder=out/f'{j:03}-{name}'
        folder.mkdir()
        report=decode(parts,folder,phase,alignment,windows)
        results.append(dict(folder=folder.name,manifest_sha256=sha(folder/'manifest.json'),identity=report.get('identity'),review=bool(report.get('review') or report['gaps'] or report.get('clock_reversal') or report.get('fix_conflicts') or report['unjoined']),
                            gap_to_other_sessions_us=None))
    dump(out/'index.json',results)
    entries=[]
    for session in results:
        identity=session.get('identity')
        if identity:
            report=json.loads((out/session['folder']/'manifest.json').read_text())
            entries.append(dict(trip='',folder=session['folder'],boot=identity['boot'],
                                sha256=[x['sha256'] for x in report['segments']]))
    dump(out/'trip-template.json',dict(trip='',unit='',sessions=entries))
    return results

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('input',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--verified-edge-bound-us',type=int)
    p.add_argument('--alignment',type=Path)
    p.add_argument('--windows',type=Path)
    p.add_argument('--trip',type=Path)
    a=p.parse_args()
    if a.verified_edge_bound_us is not None and a.verified_edge_bound_us<=0:p.error('positive bound required')
    load=lambda path:json.loads(path.read_text()) if path else None
    result=run(a.input.rglob('*.*'),a.out,a.verified_edge_bound_us,load(a.alignment),load(a.windows) or [])
    if a.trip:
        from trip import coverage
        try:
            intervals=coverage(a.out,load(a.trip))
        except (ValueError,KeyError,TypeError) as error:
            dump(a.out/'join-rejected.json',dict(status='rejected',reason=str(error)))
            p.error('session join rejected: '+str(error))
        if any(g['duration_us'] is None for g in intervals):sys.exit(1)
    sys.exit(int(any(v['review'] for v in result)))
