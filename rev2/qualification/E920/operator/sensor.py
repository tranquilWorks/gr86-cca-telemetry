"""Qualification of the U1402 delay, U1401 EN and TP505 on independent calibrated edges."""

RISE="vdd_min vdd_max core_min en_min en_max blocked_max tp_min tp_max remote_min remote_max".split()
TIME="vdd_lo vdd_hi mr_lo mr_hi en_lo en_hi tp_ready through".split()
DROP="core_hi_ns core_lo_ns en_hi_ns en_lo_ns core_error_ns en_error_ns".split()
STOP="run_lost_ns buck_en_low_ns ph_stop_ns shunt_strong_ns stop_err_ns overlap_ns overlap_err_ns buck_en_peak_uv".split()
LOW="exc_err_uv exc_peak_uv core_peak_uv".split()


def expect(ok,why):
    if not ok:
        raise ValueError('U1402 '+why)


def verify(bus,edge,tick):
    """Times in ns on the reset trace clock. Every rise endpoint includes voltage uncertainty."""
    d=bus.get('excitation')
    links=('cycle','clock','acquisition_id')
    fields=('vdd_err_ns','core_err_ns','en_err_ns','tp_err_ns','error_uv','node_upper_fF',
            'source_dc_min','source_min','source_max','source_ripple','source_err_uv','pin_rising',
            'enable_rises','lost','withdrawn','load_low_uA','load_high_uA')
    keys=set((*TIME,*RISE,*fields))
    expect(type(d) is dict and set(d)==keys|set(links) and all(d[k]==bus[k] for k in links)
           and all(type(d[k]) is int for k in keys),'capture identity or fields')
    expect(d['enable_rises']==1 and not d['lost'] and not d['withdrawn'],'chatter or missing edges')
    u=d['error_uv']
    v,c,e,p=(d[n+'_err_ns'] for n in ('vdd','core','en','tp'))
    expect(u>0 and min(v,c,e,p)>0 and max(v,c,e,p)<=tick*1000,'uncertainty')
    expect(0<d['node_upper_fF']<=50000,'probe loading')
    expect(0<=d['load_low_uA']<=d['load_high_uA']<=75000,'load range')
    # Two independent start channels. Protect both possible trip points.
    # VDD bounds 3.023950 and 3.19395125 V, MR is 30 to 70 percent of local VDD.
    a,b,h,k,r,s,t,z=(d[n] for n in TIME)
    first=max(a-v,h-c)
    last=max(b+v,k+c)
    expect(a<=b and h<=k and r<=s and first<=last,'threshold order')
    expect(r-e-last>=12000000,'early excitation')
    expect(s+e-first<=28010000,'late excitation')
    expect(t-p>=s+e and z-p>=t+p and z-p>=1000*(edge['recording_ready']+tick)
           and t+p<=1000*(edge['recording_ready']-tick),'TP505 time coverage')
    # Include every interval before release and every low-to-high crossing.
    # A slow F1 rise can cross 12 V after the regulated rails are already valid.
    if 'gate' in edge:
        expect(first>=1000*(edge['gate']-tick),'pre-ignition qualification')
    expect(s+e<=1000*(edge['worker']-tick),'worker without qualification')
    v0,v1,core,m,n,off,l,j,o,q=(d[name] for name in RISE)
    # R153.1 is the source node. U1402.5 is the supervised bus after
    # R153, R177 and distribution losses, as is U202.5 on its own path.
    # Retain every source bound, check rising and held limits locally too.
    du=d['source_err_uv']
    expect(du>0 and 3250000+du<=d['source_min']<=d['source_dc_min']<=d['source_max']<=3460000-du
           and d['source_dc_min']>=3280000+du and 0<=d['source_ripple']<=30000-du,'source supply')
    expect(3116050+u<v0<=d['pin_rising']<=v1<=3460000-u and
           d['pin_rising']-u>=3193952,'local supply')
    expect(10*(core-u)>=7*(v1+u) and core<=v1+2*u,'MR level')
    expect(0<=off and off+u<670000 and 900000+u<=m<=n<=v1+2*u,'enable level')
    expect(4900000+u<=l<=j<=5100000-u,'TP505 envelope')
    expect(4750000+u<=o<=q<=5250000-u,'remote envelope')
    # U202 and U1402 both monitor the local +3V3 rail. The separately
    # observed local crossings have to support the claimed reset delay.
    reset=1000*edge['reset_n']
    expect(reset-tick*1000-(b+v)>=180000000 and
           reset+tick*1000-(a-v)<=420000000,'inconsistent reset release')
    if 'sense' in edge:
        expect(a-v<=1000*(edge['sense']+tick) and b+v>=1000*(edge['sense']-tick),
               'inconsistent SENSE edge')
    from clock_capture import verify as verify_clock
    verify_clock(bus,d,edge,tick)


def drops(rows):
    """Verify measured falling thresholds and all disabled intervals across six cuts."""
    from itertools import groupby
    for _,seq in groupby(rows,lambda row:row['phase']):
        for i,row in enumerate(seq):
            vals=[]
            for k in (*DROP,*LOW):
                x=row.get(k,'')
                expect(x.isascii() and x.isdigit() and len(x)<=10,'shutdown fields')
                vals.append(int(x))
            a,b,r,s,c,e,u,y,x=vals
            stop=[]
            for field in STOP:
                v=row.get(field,'')
                expect(v.isascii() and v.isdigit() and len(v)<=10,'converter shutdown fields')
                stop.append(int(v))
            run,disable,halt,strong,err,overlap,pair,peak=stop
            if i==0:
                expect(err>0 and run>=err and run+2*err<=disable and run+2*err<=halt
                       and max(disable,halt)+2*err-run<30000,'converter stop')
                expect(max(disable,halt)+2*err<=strong and strong+2*err-run<=150000,
                       'converter discharge shunt')
                expect(pair>0 and overlap+pair<100,'converter overlap')
                expect(1650000<=peak-u and peak+u<=7000000,'converter enabled level')
            else:
                expect(not any(stop[:-1]) and peak+u<=900000,'converter rebound')
            expect(u>0,'shutdown uncertainty')
            if i==0:
                # Captured worst-case upper bound through switch-off, then
                # continue on the independently guarded interval maximum rows.
                expect(a<=b and r<=s and min(c,e)>0 and min(a-c,r-e)>=0
                       and max(b+c,s+e)<=100000,'shutdown order')
                expect(s+e-(a-c)<=20000,'late shutdown')
                expect(900000<=y-u and y+u<=3460000 and 2296000<=x-u and x+u<=3460000,
                       'shutdown powered baseline')
            else:
                expect(not any((a,b,r,s,c,e)) and y+u<670000 and x+u<=600000,
                       'false enable on shutdown')
