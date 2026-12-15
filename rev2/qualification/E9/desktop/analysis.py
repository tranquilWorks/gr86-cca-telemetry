"""Offline observations and estimates. No interpolation between unrelated clock domains."""
from collections import defaultdict
from pathlib import Path
import math,csv,json

def distance(a,b):
    return 111195*math.hypot(a[0]-b[0],(a[1]-b[1])*math.cos(math.radians(a[0])))

def predict(train,t):
    # Constant velocity alpha-beta filter, forward or reverse depending on the training order.
    stamp,x,y=train[0]
    vx=vy=0
    for u,a,b in train[1:]:
        dt=(u-stamp)/1e6
        if not dt or abs(dt)>1.5:return None
        dx,dy=a-x-vx*dt,b-y-vy*dt
        x+=vx*dt+.85*dx
        y+=vy*dt+.85*dy
        vx+=.45*dx/dt
        vy+=.45*dy/dt
        stamp=u
    h=(t-stamp)/1e6
    return x+vx*h,y+vy*h

def evaluate(track,w,source):
    for n in (1,2,4,8):
        for i in range(6,len(track)-n-5,max(1,n)):
            left=track[i-6:i]
            right=track[i+n:i+n+6][::-1]
            if any(q is None for q in track[i-6:i+n+6]):continue
            length=(right[-1][0]-left[-1][0])/1e6
            if not 0<length<=10:continue
            speed=distance(left[-1][1:],left[-2][1:])/max(.001,(left[-1][0]-left[-2][0])/1e6)
            for t,a,b in track[i:i+n]:
                f=predict(left,t)
                r=predict(right,t)
                if not f or not r:continue
                weight=(t-left[-1][0])/1e6/length
                if not 0<weight<1:continue
                smooth=tuple(x*(1-weight)+y*weight for x,y in zip(f,r))
                disagreement=distance(f,r)
                envelope=3+2*length**2+disagreement
                reject=length>3 or speed<3 or speed>100 or disagreement>10
                w.writerow([source,t,n,length,*f,*smooth,distance(f,(a,b)),distance(smooth,(a,b)),envelope,
                            'reject' if reject else 'research only'])

class Review:
    def __init__(self,root,alignment,windows):
        self.root=root
        self.alignment=alignment
        self.windows=windows
        self.series=defaultdict(list)
        self.track=defaultdict(list)
        self.last={}
        self.run=defaultdict(int)
        self.counts=defaultdict(int)
        self.out=(root/'channels.csv').open('w',newline='')
        self.w=csv.writer(self.out)
        self.w.writerow('block boot_us utc_us uncertainty_us stream value unit quality sequence segment timing_basis signal_us reference_us calculation_us publication_us filter_latency_us'.split())
        self.summary=[]
        self.events=[]
        self.generation=None
        self.lateral=None
        self.braking=False
        self.lastBlock=None

    def observe(self,r):
        b,t,k=r['block'],r['mono_us'],r['kind']
        if self.lastBlock!=b:
            self.lastBlock=b
            self.lateral=None
            self.braking=False
        def add(name,value,unit,limit=250000,quality='observed'):
            if value is None:quality='invalid'
            timing=r.get('timing',{})
            basis={'raw':'signal','filtered':'calculation'}.get(name,'publication')
            if 'solution' in timing:basis='solution'
            instant=timing.get(basis,{}) if timing else r
            t=instant.get('boot_us')
            if t is None:value=None;quality=instant.get('time_quality','missing timing')
            self.w.writerow([b,t,instant.get('utc_us'),instant.get('uncertainty_us'),name,value,unit,
                quality,r['sequence'],r['segment'],basis,
                *(timing.get(key,{}).get('boot_us') for key in ('signal','reference','calculation','publication')),
                r.get('filter_latency_us')])
            key=(name,unit)
            prior=self.last.get(key)
            if value is None or not prior or b!=prior[0] or not 0<t-prior[1]<=limit:
                self.run[key]+=1
            self.last[key]=(b,t)
            if value is None:
                self.last.pop(key,None)
                return
            # Bounded 10 ms plot buckets. Keep extrema, preserve all rows on disk.
            data=self.series[key]
            if data and data[-1][0]==self.run[key] and t//10000==data[-1][1]//10000:
                data[-1][2]=min(data[-1][2],value)
                data[-1][3]=max(data[-1][3],value)
            else:data.append([self.run[key],t,value,value])
            for w in self.summary:
                if w['block']==b and w['start_us']<=t<w['end_us']:
                    stats=w['channels'].setdefault(name,dict(min=value,max=value,n=0))
                    stats.update(min=min(stats['min'],value),max=max(stats['max'],value),n=stats['n']+1)
        if not self.summary:self.summary=[dict(w,channels={}) for w in self.windows]
        if k=='oil':
            valid=not r['fault_bits'] and r['psi'] is not None
            add('filtered',r['psi'] if valid else None,'psi',80000,'derived')
            add('raw',r.get('filter',{}).get('raw_psi') if valid else None,'psi',80000,'derived')
            point=r['timing']['calculation']
            t=point['boot_us']
            if valid and t is not None and self.lateral and 0<=t-self.lateral[1]<=50000 and t-self.lateral[0]>=300000:
                self.events.append([b,t,'sustained lateral >0.5 g',r['psi'],point['utc_us']])
        if k=='can1' and not r['extended'] and not r['rtr']:
            d=bytes.fromhex(r['data_hex'])
            ident=int(r['can_id'],16)
            if ident==0x40:add('rpm',int.from_bytes(d[2:4],'little')&16383 if len(d)>=4 else None,'rpm',100000)
            if ident==0x345:
                add('oil temperature',d[3]-40 if len(d)>3 else None,'C',500000)
                add('coolant',d[4]-40 if len(d)>4 else None,'C',500000)
            if ident==0x139:
                value=d[5] if len(d)>5 else None
                add('brake',value,'counts')
                if value and not self.braking:self.events.append([b,t,'brake raw rising',value,r['utc_us']])
                self.braking=bool(value)
        if k=='imu_fifo':
            if r['discontinuity'] or self.generation!=r['stream_generation']:
                self.last.clear()
                self.lateral=None
            self.generation=r['stream_generation']
            if 'axes_mg' in r:
                a=r['axes_mg']
                if self.alignment:
                    x=self.alignment
                    a=[sum((v-bias)*factor for v,bias,factor in zip(a,x['bias_mg'],row)) for row in x['matrix']]
                    if abs(a[1])>=500 and not r['discontinuity']:
                        if not self.lateral or not 0<t-self.lateral[1]<=50000:self.lateral=[t,t]
                        self.lateral[1]=t
                    else:self.lateral=None
                for i,label in enumerate(['longitudinal','lateral'] if self.alignment else ['sensor X','sensor Y']):
                    add(label,None if r['discontinuity'] else a[i],'mg',50000,'transformed' if self.alignment else 'observed')
        if k=='fix_disposition' and not r['confirmed']:self.track[b].append(None)
        if k=='rmc_velocity':add('GNSS speed',r['speed_m_s'],'m/s',1500000)
        if k=='rmc_position':
            a,c=r['latitude_deg'],r['longitude_deg']
            add('latitude',a,'deg',1500000)
            add('longitude',c,'deg',1500000)
            t=r['timing']['solution']['boot_us']
            track=self.track[b]
            if t is None:track.append(None);return
            if track and track[-1] and not 0<t-track[-1][0]<=1500000:track.append(None)
            track.append((t,a,c) if a is not None else None)
        if k=='pps':
            self.events.append([b,t,'PPS camera candidate',r['edge_count'],r['utc_us']])

    def finish(self):
        self.out.close()
        (self.root/'comparisons.json').write_text(json.dumps(self.summary,indent=2)+'\n')
        with (self.root/'events.csv').open('w',newline='') as f:
            w=csv.writer(f)
            w.writerow(['block','boot_us','event','psi_or_raw_or_edge','utc_us'])
            w.writerows(self.events)
        with (self.root/'masked.csv').open('w',newline='') as f:
            w=csv.writer(f)
            w.writerow('block boot_us hidden_fixes span_s forward_lat forward_lon smoother_lat smoother_lon forward_error_m smooth_error_m assumed_envelope_m verdict'.split())
            for block,track in self.track.items():evaluate(track,w,block)
        self.plot()

    def plot(self):
        data=[p[1] for seq in self.series.values() for p in seq]
        low=min(data,default=0)
        high=max(data,default=1)
        h=76+115*len(self.series)
        with (self.root/'trace.svg').open('w') as f:
            def emit(s):print(s,file=f)
            emit(f'<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="{h}" font-family="sans-serif" fill="#162945">')
            emit('<rect width="100%" height="100%" fill="#f6f9fc"/>')
            emit(f'<text x="20" y="30" font-size="19">E9   /   Boot seconds    {low/1e6:.3f} – {high/1e6:.3f}     •     Gaps break traces</text>')
            for j,((name,unit),seq) in enumerate(self.series.items()):
                top=60+115*j
                v=min(x[2] for x in seq)
                m=max(x[3] for x in seq)
                emit(f'<text x="20" y="{top+22}">{name} ({unit})</text><text x="20" y="{top+48}" font-size="12">{v:.7g} – {m:.7g}</text>')
                coords=[]
                last=None
                for run,t,a,b in seq:
                    x=207+970*(t-low)/max(1,high-low)
                    for val in (a,b):
                        y=top+80-72*(val-v)/(m-v) if m!=v else top+45
                        coords.append(('M' if last!=run else 'L')+f'{x:.2f} {y:.2f}')
                        last=run
                color='#b94519' if name in ('raw','filtered') else '#006e78'
                emit(f'<path fill="none" stroke="{color}" stroke-width="1.6" stroke-linecap="round" d="{" ".join(coords)}"/>')
            emit('</svg>')
