"""Reduce a continuous TPS57112C PH edge capture without decimation.

Integer nanoseconds. Each pulse belongs to one complete period. The last
rising edge closes the preceding period and carries no pulse measurements.
"""
import argparse
import base64
import binascii
import csv
import hashlib
import json
from pathlib import Path
import re
import struct
import zlib

LABELS='ph_rise_ns ph_fall_ns below_ns above_ns'.split()
RUN=struct.Struct('>I4H')  # count, period, on, longest negative and positive excess
MAX_RUNS=8000000
SCALE=1000000
LINKS='cycle clock acquisition_id'.split()
NUM=('enable_lo_ns enable_hi_ns enable_err_ns alignment_ns sw_err_ns clock_ppm ss_err_ns '
     'ph_upper_fF ss_upper_fF error_uv vin_min vin_enable vin_loaded vin_max '
     'en_min pg_min pg_max boot_abs_min ctrl_min ctrl_max rt_min rt_max '
     'en_low en_high en_max prebias_max pg_low fb_ready fb_min fb_max '
     'ph_min ph_max boot_min boot_max ss_reset ss_200_ns ss_600_ns ss_1100_ns '
     'fb_300_ns fb_550_ns fb_85_ns fb_err_ns valley_ua peak_ua current_err_ua '
     'cap_lo_pf cap_hi_pf rises lost withdrawals slips').split()


def require(ok,reason):
    if not ok:
        raise ValueError('U151 '+reason)


def encode(first,runs):
    data=bytearray()
    total=0
    for args in runs:
        require(len(data)<RUN.size*MAX_RUNS and len(args)==5 and all(type(x) is int for x in args),
                'capture size or type')
        data.extend(RUN.pack(*args))
        total+=args[0]
    return dict(first_ns=first,cycles=total,digest=hashlib.sha256(data).hexdigest(),
                periods=base64.b64encode(zlib.compress(data)).decode('ascii'))


def from_csv(source):
    def records():
        rows=csv.reader(source,strict=True)
        require(next(rows,None)==LABELS,'CSV header')
        for row in rows:
            require(len(row)==4 and all(re.fullmatch(r'(?:-?[0-9]{1,18})?',s) for s in row),'CSV fields')
            yield tuple(int(x) if x else None for x in row)
    rows=records()
    start=next(rows,None)
    require(start and start[0] is not None,'CSV start')
    def runs():
        row=start
        last=None
        n=0
        for nxt in rows:
            rise,fall,under,over=row
            require(None not in row and nxt[0] is not None and rise<fall<nxt[0] and min(under,over)>=0,
                    'CSV missing or misordered edge')
            entry=(nxt[0]-rise,fall-rise,under,over)
            if last!=entry:
                if n:
                    yield (n,*last)
                last=entry
                n=0
            n+=1
            row=nxt
        require(n and row[1:]==(None,None,None),'CSV terminus')
        yield (n,*last)
    return encode(start[0],runs())


def decode(d):
    keys={'cycles','first_ns'}
    require(type(d) is dict and set(d)==keys|{'digest','periods'}
            and all(type(d[k]) is int for k in keys) and 0<d['cycles']<=MAX_RUNS
            and type(d['periods']) is str and 0<len(d['periods'])<=2*MAX_RUNS*RUN.size,
            'packed trace')
    z=zlib.decompressobj()
    try:
        b=base64.b64decode(d['periods'],validate=True)
        data=z.decompress(b,1+RUN.size*min(MAX_RUNS,d['cycles']))
    except (binascii.Error,zlib.error,ValueError) as exc:
        raise ValueError('U151 packing') from exc
    require(z.eof and not z.unused_data and data and len(data)%RUN.size==0 and
            base64.b64encode(b).decode('ascii')==d['periods'] and
            hashlib.sha256(data).hexdigest()==d['digest'],'trace integrity')
    return RUN.iter_unpack(data)


def measurements(d):
    """Infer foldback by mutually exclusive guarded frequencies. Check all cycles."""
    trace=d['trace']
    first=t=trace['first_ns']
    total=steady=0
    ppm=d['clock_ppm']
    err=d['sw_err_ns']
    mode=4
    modes={}
    shortest=[]
    longest=[]
    bottom=top=0
    def lo(p):
        return (p-2*err)*(SCALE-ppm)
    def hi(p):
        return (p+2*err)*(SCALE+ppm)
    for n,p,h,under,over in decode(trace):
        require(n>0 and p>h>0,'empty run or edge order')
        # At RT=232 kOhm normalized periods span 917.4 to 1754.4 ns.
        # Quarter/half frequency is a startup protection mode only.
        div=1 if p<1800 else 2 if p<3600 else 4
        require(570000*hi(p)<=div*10**15<=1090000*lo(p),'PH frequency')
        require(div<=mode,'late foldback')
        if div!=mode or not shortest:
            shortest.append([div,p])
            longest.append([div,p])
        shortest[-1][1]=min(shortest[-1][1],p)
        longest[-1][1]=max(longest[-1][1],p)
        mode=div
        if div==1:
            if not steady:
                start=t
            steady+=n
        require(lo(h)>0 and lo(p-h)>0,'pulse uncertainty')
        if div==1:
            require(lo(h)>=135*SCALE and lo(p-h)>=100*SCALE,'PH pulse')
        bottom=max(bottom,under)
        top=max(top,over)
        modes[div]=t+(n-1)*p
        t+=n*p
        total+=n
    require(total==trace['cycles'] and steady>0,'incomplete trace or no steady switching')
    require(not max(bottom,top) or hi(max(bottom,top))<=10*SCALE,'PH transient duration')
    u=d['error_uv']
    require((d['ph_min']-u < -600000)==bool(bottom) and
            (d['ph_max']+u > 7000000)==bool(top),'PH transient accounting')
    # Compare each reciprocal period (normalized for the measured foldback
    # divisor) to the independent steady mean with both endpoint errors.
    ml,mh=lo(t-start),hi(t-start)
    require(580000*mh<=steady*10**15<=1075000*ml,'mean frequency')
    for (div,p),(other,q) in zip(shortest,longest,strict=True):
        require(div==other and 99*steady*hi(q)<=100*ml*div and
                100*mh*div<=101*steady*lo(p),'PH modulation')
    return first,start,t,modes


def verify(bus,sensor,edge,tick):
    d=bus.get('regulator')
    require(type(d) is dict and set(d)==set(LINKS+NUM+['trace'])
            and all(d[k]==bus[k] for k in LINKS) and all(type(d[k]) is int for k in NUM),
            'capture identity or fields')
    require(d['rises']==1 and not (d['lost'] or d['withdrawals'] or d['slips']),'interrupted capture')
    require(0<d['ph_upper_fF']<=5000 and 0<d['ss_upper_fF']<=25000,'probe loading')
    u=d['error_uv']
    require(0<u and 4580000+u<=d['vin_min']<=min(d['vin_enable'],d['vin_loaded']) and
            d['vin_enable']>=4670000+u and d['vin_loaded']>=4700000+u and
            max(d['vin_enable'],d['vin_loaded'])<=d['vin_max']<=5100000-u,'supply')
    require(-300000+u<=d['en_min']<=d['en_low'] and -300000+u<=d['pg_min']<=d['pg_low']<=d['pg_max']<=7000000-u
            and d['boot_abs_min']>=-300000+u and -300000+u<=d['ctrl_min']<=d['ctrl_max']<=3000000-u
            and -300000+u<=d['rt_min']<=d['rt_max']<=7000000-u,'control pin rating')
    require(0<=d['en_low']<=900000-u and 1650000+u<=d['en_high']<=d['en_max']<=7000000-u and
            0<=d['prebias_max']<=100000-u,'enable or prebias')
    iu=d['current_err_ua']
    require(iu>0 and -750000+iu<=d['valley_ua']<=d['peak_ua']<2900000-iu and
            d['peak_ua']>iu,'L151 current')
    # SLVSDU5A pp.4–6. Vref 0.790–0.811 V. Once settled require the
    # inner 95..107% band. PWRGD is only one sink on CORE_RAILS_GOOD.
    require(0<=d['pg_low']<=300000-u and 93*811000<=100*(d['fb_ready']-u)
            and 100*(d['fb_ready']+u)<=107*790000
            and 95*811000<=100*(d['fb_min']-u)<=100*(d['fb_max']-u)
            and 100*(d['fb_max']+u)<=107*790000,'PG qualification')
    require(-2000000+u<=d['ph_min']<=d['ph_max']<=10000000-u
            and -300000+u<=d['boot_min']<=d['boot_max']<=7000000-u,'PH or bootstrap rating')
    require(2*(d['ph_min']+u)<d['vin_min']-u and 2*(d['ph_max']-u)>d['vin_max']+u,'missing PH swing')
    # BOOT(t)=PH(t)+(BOOT-PH)(t). A minimum of a sum is at least
    # the sum of minima. Either minimum plus the other maximum is an
    # upper bound. Allow the three measured voltages their full errors.
    require(d['boot_min']+d['ph_min']-3*u<=d['boot_abs_min']<=
            min(d['boot_max']+d['ph_min'],d['boot_min']+d['ph_max'])+3*u,
            'inconsistent bootstrap extrema')
    require(d['pg_max']+u>=sensor['core_min']-sensor['error_uv'],'inconsistent PG levels')
    c,e,a=(d[k+'_err_ns'] for k in ('sw','enable','ss'))
    j=d['alignment_ns']
    ppm=d['clock_ppm']
    require(min(a,c,e,j)>0 and max(a,c,e)+j<=1000*tick and 0<ppm<SCALE,'uncertainty')
    lo,hi=d['enable_lo_ns']-j-e,d['enable_hi_ns']+j+e
    require(d['enable_lo_ns']<=d['enable_hi_ns'] and
            hi<=sensor['vdd_lo']-sensor['vdd_err_ns'] and
            ('gate' not in edge or lo>=1000*(edge['gate']+tick)),'enable order')
    # SS current in uA = C[pF] * dV[mV] / dt[ns]. Two independent
    # threshold errors and the timebase are included in both bounds.
    x,y,z=(d[k] for k in ('ss_200_ns','ss_600_ns','ss_1100_ns'))
    m,n=d['cap_lo_pf'],d['cap_hi_pf']
    # TI SLVSDU5A p.16 is stricter than pp.6,14,18 (overload/reset).
    require(9400<=m<=n<=10600 and 0<=d['ss_reset']<40000-u,'soft start reset or capacitor')
    require(hi<=x-a-j and x+2*a<y and y+2*a<z and z+a+j<=sensor['en_lo']-sensor['en_err_ns'],
            'soft start order')
    require(m*400*SCALE>=(y-x+2*a)*(SCALE+ppm)
            and n*400*SCALE<=3*(y-x-2*a)*(SCALE-ppm),'soft start current')
    require(m*500*SCALE>=(z-y+2*a)*(SCALE+ppm)
            and n*500*SCALE<=3*(z-y-2*a)*(SCALE-ppm),'soft start crossover current')
    # Earliest possible EN and latest SS=200 mV yield the most generous
    # interval. Unknown IC latency can only further reduce charging time.
    require(m*(200000-d['ss_reset']-u)*SCALE<=3000*(x+j+a-lo)*(SCALE+ppm),
            'impossible soft start onset')
    require(d['ctrl_min']<=min(d['ss_reset'],d['fb_min'],d['fb_ready'])+2*u
            and d['ctrl_max']+u>=1100000,'inconsistent control extrema')
    first,full,end,modes=measurements(d)
    require(('capture_start' not in edge or lo>=1000*(edge['capture_start']+tick)) and
            end+c+j<=1000*(edge['closing_end']-tick),'capture window')
    require(first-c-j>=hi and full+c+j<=min(sensor['mr_lo']-sensor['core_err_ns'],
                                             sensor['en_lo']-sensor['en_err_ns']),'PH startup order')
    require(end-c-j>=max(sensor['through']+sensor['tp_err_ns'],1000*(edge['recording_ready']+tick)),
            'clock coverage')
    # Independent VSENSE crossings include voltage thresholds and the
    # qualifying steady value's uncertainty. Permit the last qualifying
    # cycle in each reduced mode to straddle its own threshold once.
    a,b,f=(d[k] for k in ('fb_300_ns','fb_550_ns','fb_85_ns'))
    h=d['fb_err_ns']
    require(h>0 and h+j<=1000*tick and first+c+j<=a-h-j and
            a+2*h<=b and b+2*h<=f and f+h+j<=sensor['mr_lo']-sensor['core_err_ns'],
            'foldback threshold order')
    require(all(modes[div]+c+j<=threshold-h-j
                for div,threshold in ((4,a),(2,b)) if div in modes)
            and full+c+j<=f-h-j,'foldback too late')


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('edges',type=Path)
    args=cli.parse_args()
    with args.edges.open(encoding='ascii',newline='') as handle:
        print(json.dumps(from_csv(handle),sort_keys=True,separators=(',',':')))
