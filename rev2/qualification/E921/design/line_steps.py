"""Replay conditional fast-edge controls on the extracted expansion SPI and USB paths.

The receiver and source resistance ranges are hypotheses. The linear, lossless
network permits exact scaling of full swings and complementary falling edges.
It does not include clamp diodes or guarantee real silicon or cable behavior.
"""
from pathlib import Path
from collections import defaultdict
import math
import itertools
import subprocess
import os
import sys
import json
import tempfile
import numpy as np
from plotted import authority,check,E
from pathways import routes
from channel import batch,build,trace_pairs

SPI=('CAN2-SCK','CAN2-MOSI','CAN2-CS','CAN2-MISO')
USB=tuple(f'USB-{plug}-{pol}' for plug in 'AB' for pol in ('DP','DM'))
PINS=dict(zip(SPI,('R1008','R1007','R1010','R1009'),strict=True))
VDD=3.46
EDGES=(1,3,6)
SOURCES=(15,30,45,60)
LOADS=(2,5,15,50)

def sections(b):
    _,s=routes(b)
    selected=defaultdict(list)
    for r in s:
        if r['channel'] in SPI+USB:selected[r['channel']].append(r)
    assert set(selected)==set(SPI+USB)
    parts=json.loads((E/'parts.json').read_text())
    for key,(a,c) in selected.items():
        ref=PINS.get(key,'R1204' if key.endswith('DP') else 'R1203')
        assert a['end'].split('.')[0]==c['start'].split('.')[0]==ref
        assert {a['end'][-1],c['start'][-1]}=={'1','2'}
        assert parts[ref]['MPN']==('CRCW040256R0FKED' if key in SPI else 'CRCW060322R0FKEA')
        assert a['mm']<4.46
    return selected

def decompose(row):
    # Carry through the final pad and the full via flight, plus 0.5 pF
    # at the via exit. Short land segments keep the adjacent section's Z.
    runs=[]
    pending=0.
    for token in row['sections_mm'].split():
        layer,mm=token.split('=')
        mm=float(mm)
        if layer=='land':
            if runs:runs[-1][1]+=mm
            else:pending+=mm
        elif layer=='via':
            assert runs and not runs[-1][-1]
            runs[-1][2]=mm
        else:
            assert layer in ('F.Cu','B.Cu','In3')
            if runs and not runs[-1][-1] and layer==runs[-1][0]:
                runs[-1][1]+=mm
            else:runs.append([layer,mm+pending,0.])
            pending=0.
    assert abs(sum(mm+v for l,mm,v in runs)-row['mm'])<1e-6 and pending==0.
    assert sum(v>0 for _,_,v in runs)==row['barrels']
    return runs

def transmission(row,fields,via_cap=.5):
    return [(fields[l][0],mm*fields[l][1]+v*7.1,via_cap if v else 0.) for l,mm,v in decompose(row)]

class Deck:
    def __init__(self,edge):
        self.rows=['E9.20 positive unit step',f'Vstim s 0 PWL(0 0 1n 0 {1+edge}n 1)']
        self.n=0
        self.nodes=[]
        self.resistors=[]

    def line(self,source,series,legs,load,tail=0.,endcap=0.,precap=.5):
        # Separate source-to-R route. A bypass control shorts only the
        # resistor, retaining pad effects, topology and both flights.
        p=f'd{self.n}a'
        self.n+=1
        a=p+'0'
        self.rows.append(f'Ri{p} s {a} {source:.9g}')
        self.nodes.append(a)
        i=0
        for ordinal,segments in enumerate(legs):
            if ordinal:
                i+=1
                b=p+str(i)
                self.resistors.append((a,b))
                self.rows.append(f'Rs{p} {a} {b} {max(.0001,series):.9g}')
                self.rows.append(f'Cp{p} {b} 0 {precap}p')
                a=b
            for z,t,c in segments:
                i+=1
                b=p+str(i)
                assert z>0 and t>0
                self.rows.append(f'T{b} {a} 0 {b} 0 z0={z:.10g} td={t:.10g}p rel=1 abs=1e14')
                if c:self.rows.append(f'C{b} {b} 0 {c}p')
                a=b
        self.rows.append(f'Cl{p} {a} 0 {load+endcap:.9g}p')
        if tail:self.rows.append(f'Rl{p} {a} 0 {tail}')
        self.nodes.append(a)

    def run(self,dt=5):
        deck=self.rows+[f'.tran {dt}p 51n 0 {dt}p','.control','set numdgt=12','run','set wr_singlescale',
            'wrdata waves '+' '.join(f'v({v})' for v in self.nodes+list(itertools.chain(*self.resistors))),'quit','.endc','.end']
        with tempfile.TemporaryDirectory() as d:
            Path(d,'t.cir').write_text('\n'.join(deck)+'\n')
            r=subprocess.run([os.environ['NGSPICE'],'-b','t.cir'],cwd=d,capture_output=True,text=True,timeout=50)
            assert r.returncode==0 and 'Error' not in r.stderr and 'aborted' not in r.stderr,r.stderr[-600:]
            q=np.loadtxt(Path(d,'waves'))
        t=q[:,0]*1e9-1
        assert q.shape[1]==1+2*(self.n+len(self.resistors)) and t[-1]>49.99 and np.isfinite(q).all()
        assert np.min(np.diff(t))>0 and np.max(np.diff(t))<=dt*.001001
        k=1+2*self.n
        self.drops=q[:,k::2]-q[:,k+1::2]
        return t,q[:,1:k:2],q[:,2:k:2]

def response(t,x,y,final=1.):
    assert abs(y[-1]-final)<.01
    def valid(fraction):
        i=np.flatnonzero(y<=final*fraction)
        assert len(i) and i[-1]<len(t)-1
        return t[i[-1]+1]
    def excursion(v):return max(0.,max(v)-1.,-min(v))
    mid=np.flatnonzero(np.diff(y>final*.5))
    bad=np.flatnonzero(abs(y-final)>final*.05)
    assert len(mid) and bad[-1]+1<len(t)
    return dict(near_excursion_V=float(VDD*excursion(x)),far_excursion_V=float(VDD*excursion(y)),
                far_peak_3V30_V=float(max(y)*3.30),far_peak_3V46_V=float(max(y)*VDD),
                crossings=len(mid),first_half_ns=float(t[mid[0]+1]),stable_80_ns=float(valid(.8)),
                rise_10_90_ns=float(valid(.9)-valid(.1)),settled_ns=float(t[bad[-1]+1]))

def spi(legs,configs,dt=5,*,high=50):
    for edge,items in itertools.groupby(configs,lambda c:c[0]):
        rows=list(items)
        for i in range(0,len(rows),8):
            subset=rows[i:i+8]
            deck=Deck(edge)
            for _,key,process,src,cap,r in subset:
                fields={'F.Cu':(66,6.1),'B.Cu':(66,6.1),'In3':(high,7.1)}
                if process=='low':fields={'F.Cu':(53,6.35),'B.Cu':(53,6.35),'In3':(41,7.25)}
                else:assert process=='high'
                deck.line(src,r,[transmission(s,fields) for s in legs[key]],cap)
            t,x,y=deck.run(dt)
            for m,(_,key,process,src,cap,r) in enumerate(subset):
                w=(VDD*deck.drops[:,m])**2/max(.0001,r)
                energy=float(np.trapezoid(w,t))
                yield dict(edge_ns=edge,line=key,profile=process,driver_ohm=src,load_pF=cap,series_ohm=r,step_ps=dt,
                           peak_mW=float(1000*max(w)),edge_nJ=energy,avg_4p02MHz_mW=8.04*energy,
                           **response(t,x[:,m],y[:,m]))

def solve_fields(work,b,write):
    # Bound the aggregate overlap using a single section at the minimum
    # pitch. For INT grow the 0.18 mm trace to 0.20 mm at fixed pitch.
    inputs={}
    bounds={}
    for victim,target in (('MOSI','CAN2_MOSI'),('INT','CAN2_INT_MCU')):
        pairs=[p for p in trace_pairs(b) if p['net1']=='CAN2_SCK' and p['net2']==target]
        assert all(p['layer']==4 and p['width1']==.2 and p['width2'] in (.18,.2) for p in pairs)
        length=sum(p['overlap_mm'] for p in pairs)
        pitch=min(p['pitch_min_mm'] for p in pairs)
        assert (3<length<3.1 and .973<pitch<.974 if victim=='MOSI' else 19<length<21 and .492<pitch<.493)
        bounds[victim]=length
        for side,back in itertools.product((0,1),repeat=2):
            inputs[victim,side,back]=(1,2,.2,round(pitch-.20,8),.16,.035,4.6,(.1505,1.)[side],(.574,1.2)[back])
    for name,l,w in (('F.Cu',0,.22),('B.Cu',0,.21),('In3',1,.15)):
        for side,back in itertools.product((0,1),repeat=2):
            inputs[name,side,back]=(l,2,w,.23,.16 if l else .203,.035 if l else .07,4.6 if l else 4.4,
                                    (.3505,1.)[side],(.574,1.2)[back] if l else 1.2)
    build(work)
    results=batch(work,inputs.values(),'termination')
    summary=[]
    for (key,s,bk),field in inputs.items():
        summary.append(dict(trace=key,side=s,back=bk,overlap_mm=bounds.get(key,0.),width=field[2],gap=field[3],
                            **results[field]))
    check('si/termination-fields-HOLD.csv',summary,write)
    return {k:results[x] for k,x in inputs.items()},bounds

def coupled_segment(deck,tag,a,b,c,d,material,overlap):
    # Physical to odd/even transform at each port. Currents flowing INTO
    # the pair equal I_even +/- I_odd. E currents are measured oppositely.
    for port,u,v in (('1',a,b),('2',c,d)):
        for mode,sign in (('even',1),('odd',-1)):
            x=tag+mode+port
            deck.rows.extend([f'E{x} {x} {x}mid {u} 0 .5',f'Em{x} {x}mid 0 {v} 0 {sign*.5}',
                              f'Fu{x} {u} 0 E{x} -1',f'Fv{x} {v} 0 E{x} {-sign}'])
    for mode in ('even','odd'):
        x=tag+mode
        z=material[mode+'_ohm']
        t=material[mode+'_ps_mm']*overlap
        deck.rows.append(f'T{x} {x}1 0 {x}2 0 z0={z:.10g} td={t:.10g}p rel=1 abs=1e14')

def modal(deck,legs,mat,overlap,victim,src,cap,r,zload,reference=False):
    # Symmetric MOSI control vs high-Z and actively pulled INT at R1002.
    # Put all overlap together at the entry to the long diagonal. Other
    # bends use the pair's geometric mean Z, with the native total lengths.
    lead=transmission(legs['CAN2-SCK'][0],{'F.Cu':(62.,6.1)})
    assert len(lead)==1 and lead[0][2]==0
    z=math.sqrt(mat['odd_ohm']*mat['even_ohm'])
    clk=legs['CAN2-SCK'][1]['mm']
    if reference:
        assert victim=='matched'
        for mode in ('even','odd'):
            deck.line(src,r,[lead,[(z,12.67*7.1,.5),(mat[mode+'_ohm'],mat[mode+'_ps_mm']*overlap,0.),
                    (z,(clk-12.67-overlap)*7.1,.5)]],cap)
        return
    p='p'+str(deck.n)+'b'
    def t(l,a,b,m,imp=z):
        assert m>0
        deck.rows.append(f'T{p}{l} {p}{a} 0 {p}{b} 0 z0={imp:.10g} td={m:.10g}p rel=1 abs=1e14')
    def C(node,c):
        deck.rows.append(f'C{p}{node} {p}{node} 0 {c}p')
    def driver(l,par,delay,near):
        deck.rows.append(f'Ri{p}{l} {"s" if l=="k" else "0"} {p}{l}out {src}')
        t(l+'in',l+'out',l+'r',delay,62.)
        deck.rows.append(f'Rs{p}{l} {p}{l}r {p}{l}d {par}')
        C(l+'d',.5)
        t(l+'near',l+'d',l+'in',near*7.1)
        C(l+'in',.5)
    driver('k',r,lead[0][1],12.67)
    t('kfar','kend','kload',(clk-12.67-overlap)*7.1)
    C('kload',cap+.5)
    if victim=='INT':
        # U201 receiver on the source side of clock. U1001 drives
        # through R1002 and R1001 on the other side of the overlap.
        t('vnear','vload','vin',8.*7.1)
        C('vload',cap)
        C('vin',.5)
        t('vfar','vend','vout',(legs['INT']-8.-overlap)*7.1)
        deck.rows.append(f'Rv{p} {p}vout 0 {zload}')
        C('vout',1.5)
    else:
        assert victim in ('matched','MOSI')
        delay=lead[0][1] if victim=='matched' else legs['CAN2-MOSI'][0]['mm']*6.1
        total=clk if victim=='matched' else legs['CAN2-MOSI'][1]['mm']
        driver('v',r,delay,12.67)
        t('vfar','vend','vload',(total-12.67-overlap)*7.1)
        C('vload',cap+(.5 if victim=='matched' else 1.5))
    coupled_segment(deck,p,p+'kin',p+'vin',p+'kend',p+'vend',mat,overlap)
    deck.nodes.extend(p+x for x in ('kout','kload','vout','vload'))
    deck.n+=2

def crosstalk(legs,material,bounds,cases,dt=5):
    for edge,items in itertools.groupby(cases,lambda c:c[0]):
        keys=list(items)
        for i in range(0,len(keys),4):
            subset=keys[i:i+4]
            d=Deck(edge)
            for _,src,cap,side,back,victim,zload,r in subset:
                name='INT' if victim=='INT' else 'MOSI'
                modal(d,legs,material[name,side,back],bounds[name],victim,src,cap,r,zload)
            t,x,y=d.run(dt)
            for k,(_,src,cap,side,back,victim,zload,r)in enumerate(subset):
                i=2*k
                vv=float(VDD*max(abs(y[:,i+1])))
                yield dict(edge_ns=edge,driver_ohm=src,load_pF=cap,side=side,back=back,victim=victim,
                           quiet_ohm=zload,series_ohm=r,step_ps=dt,victim_peak_V=vv,
                           victim_other_end_V=float(VDD*max(abs(x[:,i+1]))),
                           **response(t,x[:,i],y[:,i]))

def interrupt(b,legs):
    from pathways import walk,graph
    n='CAN2_INT_MCU'
    legs['INT']=sum(e[-1]for e in walk(graph(b,n),n,'U201.22','R1002.2'))
    assert 49.77<legs['INT']<49.79 and b['fp']['R1002']['value']=='1k /1%' and b['fp']['R1001']['value']=='10k /1%'

def validate_transform(legs,fields,length):
    errors=[]
    for edge,src,load in ((1,15,2),(3,45,15),(6,60,50)):
        for s,bk in ((0,0),(1,1)):
            d=Deck(edge)
            for ref in (False,True):
                modal(d,legs,fields['MOSI',s,bk],length['MOSI'],'matched',src,load,56.,0,ref)
            t,x,y=d.run()
            err=max(float(max(abs(y[:,k]-.5*(y[:,2]+sign*y[:,3])))) for k,sign in ((0,1),(1,-1)))
            errors.append(err*VDD)
    assert max(errors)<.001,errors
    return max(errors)

def usb_geometry(b):
    """Locate the TVS and the actual A/B fork, including the unterminated arm."""
    from pathways import graph,walk
    parts=json.loads((E/'parts.json').read_text())
    assert parts['D1201']['MPN']=='TPD2EUSB30ADRTR'
    traces={}
    for sig,r,p,tvs in (('DP',4,6,1),('DM',3,7,2)):
        n='USB_'+sig
        g=graph(b,n)
        start=f'R120{r}.2'
        a,c=(walk(g,n,start,f'J1201.{k}{p}') for k in 'AB')
        both=list(itertools.takewhile(lambda pair:pair[0]==pair[1],zip(a,c)))
        k=len(both)
        j,=[i for i,v in enumerate(a) if v[1]==f'D1201.{tvs}']
        assert j<k<len(a) and k<len(c) and a[k][0]==c[k][0]
        for active,open_arm,tag in ((a,c,'A'),(c,a,'B')):
            sections=[]
            for group in (active[:j+1],active[j+1:k],active[k:],open_arm[k:]):
                # Coalesce successive barrel sections before charging one via.
                pieces=[(layer,sum(t[-1] for t in run))for layer,run in itertools.groupby(group,key=lambda t:t[2])]
                sections.append(dict(mm=sum(x for _,x in pieces),barrels=sum(l=='via'for l,x in pieces),
                                    sections_mm=' '.join(f'{u}={v:.8f}' for u,v in pieces)))
            traces[f'USB-{tag}-{sig}']=sections
    return traces

def usb_device(deck,legs,geometry,fields,key,src,cap,side,back,series,reverse):
    z={l:(fields[l,side,back]['odd_ohm'],fields[l,side,back]['odd_ps_mm']) for l in ('F.Cu','B.Cu','In3')}
    prefix,suffix=legs[key]
    base,tv,main,stub=geometry[key]
    assert abs(base['mm']+tv['mm']+main['mm']-suffix['mm'])<1e-5
    assert base['barrels']+tv['barrels']+main['barrels']+prefix['barrels']==6
    p=f'u{deck.n}p'
    deck.n+=1
    idx=0
    def through(start,row,backward=False):
        nonlocal idx
        parts=transmission(row,z)
        a=start
        for impedance,td,c in (reversed(parts) if backward else parts):
            idx+=1
            b=p+str(idx)
            deck.rows.append(f'T{b} {a} 0 {b} 0 z0={impedance:.10g} td={td:.10g}p rel=1 abs=1e14')
            if c:deck.rows.append(f'Cv{b} {a if backward else b} 0 {c}p')
            a=b
        return a
    def across(a):
        b=p+'res'
        deck.rows.append(f'Rs{p} {a} {b} {series:.7g}')
        deck.rows.append(f'Cp{p} {a if reverse else b} 0 .5p')
        return b
    source=p+'src'
    deck.rows.append(f'Ri{p} s {source} {src}')
    if reverse:
        tee=through(source,main,True)
        diode=through(tee,tv,True)
        mcu=through(diode,base,True)
        target=through(across(mcu),prefix,True)
    else:
        mcu=through(source,prefix)
        diode=through(across(mcu),base)
        tee=through(diode,tv)
        target=through(tee,main)
        deck.rows.append(f'Rl{p} {target} 0 45')
    openpad=through(tee,stub)
    # DRT typical junction load and independent open connector pad.
    deck.rows.extend([f'Ce{p} {diode} 0 .7p',f'Co{p} {openpad} 0 .5p',f'Cl{p} {target} 0 {cap}p'])
    deck.nodes.extend([source,target])

def usb(legs,geometry,fields,cases,dt=2):
    for edge,items in itertools.groupby(cases,lambda c:c[0]):
        keys=list(items)
        for i in range(0,len(keys),4):
            subset=keys[i:i+4]
            deck=Deck(edge)
            for _,plug,src,cap,s,b,r,rev in subset:
                for sig in ('DP','DM'):
                    usb_device(deck,legs,geometry,fields,f'USB-{plug}-{sig}',src,cap,s,b,r,rev)
            t,x,y=deck.run(dt)
            for m,(_,plug,src,cap,s,b,r,rev) in enumerate(subset):
                final=1. if rev else 45./(45.+src+r)
                pos,neg=(response(t,x[:,j],y[:,j],final)for j in (2*m,2*m+1))
                yield dict(edge_ns=edge,orientation=plug,direction='rx' if rev else 'tx',
                           source_ohm=src,load_pF=cap,side=s,back=b,series_ohm=r,step_ps=dt,
                           final_3V30_V=3.30*final,skew_half_ps=1000*abs(pos['first_half_ns']-neg['first_half_ns']),
                           **{'DP_'+k:v for k,v in pos.items()},**{'DM_'+k:v for k,v in neg.items()})

def clk_bounds(rows):
    file=E/'firmware-source/firmware/rev1/cca_telemetry/src/can2.cpp'
    text=file.read_text()
    assert 'SPISettings(4000000,MSBFIRST,SPI_MODE0)' in text
    assert 'GPIO_DRIVE_CAP_1' in text and 'gpio_get_drive_capability' in text
    exchange=text.split('void exchange(',1)[1].split('uint8_t readByte(',1)[0]
    assert exchange.count('delayMicroseconds(1);')==3
    a,b,c,d=exchange.split('delayMicroseconds(1);')
    assert 'can2Cs,LOW' in a and 'bus.transfer' in b and 'can2Cs,HIGH' in c and 'endTransaction' in d
    # Deliberately reserve the entire late 5% band (not just 80%) on
    # each path. No credit for reciprocal flight time or SPI call overhead.
    maxsettle={k:max(r['settled_ns'] for r in rows if r['line']==k) for k in SPI}
    ck,mo,cs,mi=(maxsettle[k] for k in SPI)
    half=500/4.02
    slow_period=1000/3.98
    slack=dict(frequency_MHz=17-4.02,oscillator_MHz=.85*19.9/2-4.02,
               period_ns=2*half-59,high_low_ns=half-ck-20,
               rise_fall_ns=100-max(r['rise_10_90_ns']for r in rows if r['line']==SPI[0]),
               select_ns=990-cs-slow_period/2,deselect_ns=990-ck-slow_period,
               high_idle_ns=990-cs-slow_period,SDI_setup_ns=half-mo-5,SDI_hold_ns=half-ck-5,
               SDO_budget_for_MCU_and_skew_ns=half-ck-20-mi,
               high_Z_before_reselect_ns=990-cs-2*slow_period)
    assert min(slack.values())>0
    return dict(settle_ns=maxsettle,remaining=slack)

def worst(rows,k):return float(max(v[k] for v in rows))

def witness(legs,rows):
    group=[v for v in rows if v['series_ohm']>50]
    assert len(group)==1152 and all(v['crossings']==1 for v in group)
    assert worst(group,'far_excursion_V')<.14 and worst(group,'near_excursion_V')<.14
    assert worst(group,'avg_4p02MHz_mW')<63
    stats={'timing':clk_bounds(group)}
    for r in (0,22,54.6,56,57.4):
        samples=[v for v in rows if v['series_ohm']==r]
        assert len(samples)==384
        pk=worst(samples,'far_excursion_V')
        if r in (0,22):assert pk>.30
        stats[str(r)]=dict(peak_V=pk,I_O_screen_remaining_V=.30-pk,
                          worst_end_3p60_spare_V=.14-max(worst(samples,'near_excursion_V'),pk),
                          crossings=max(v['crossings'] for v in samples),
                          peak_mW=worst(samples,'peak_mW'),single_edge_nJ=worst(samples,'edge_nJ'),
                          avg_4p02MHz_mW=worst(samples,'avg_4p02MHz_mW'))
    return stats

def points(samples,columns,features):
    result={}
    for measure in features:
        v=max(samples,key=lambda r:r[measure])
        result[tuple(v[c] for c in columns)]=v
    return result

def challenge(work,b,identity,write):
    legs=sections(b)
    rows=list(spi(legs,itertools.product(EDGES,SPI,('low','high'),SOURCES,LOADS,(0,22,54.6,56,57.4))))
    assert len(rows)==1920
    check('si/spi-steps-HOLD.csv',rows,write)
    stats=witness(legs,rows)
    columns='edge_ns line profile driver_ohm load_pF series_ohm'.split()
    items={}
    for r in (0,22,54.6,56,57.4):
        for line in SPI:
            items.update(points([v for v in rows if v['series_ohm']==r and v['line']==line],
                columns,['far_excursion_V','near_excursion_V','settled_ns','edge_nJ','peak_mW','stable_80_ns']))
    fine=list(spi(legs,items.keys(),dt=1.25))
    check('si/spi-fine-HOLD.csv',fine,write)
    delta={}
    for k in ('far_excursion_V','near_excursion_V','stable_80_ns','settled_ns','avg_4p02MHz_mW','peak_mW'):
        delta[k]=max(abs(a[k]-c[k]) for a,c in zip(items.values(),fine,strict=True))
    assert all(r['crossings']==1 and r['far_excursion_V']<.14 for r in fine if r['series_ohm']>50)
    print('Fine SPI change',delta)
    assert delta['far_excursion_V']<.05 and delta['settled_ns']<.5
    check('si/spi-gates-HOLD.json',dict(**identity,rows=len(rows),fine=len(fine),fine_change=delta,**stats),write)

def coupling(work,b,identity,write):
    legs=sections(b)
    interrupt(b,legs)
    fields,length=solve_fields(work,b,write)
    coupled_screen(legs,fields,length,identity,write,check)

def coupled_screen(legs,fields,length,identity,write,record):
    residual=validate_transform(legs,fields,length)
    cases=[]
    for edge in EDGES:
        for src,cap,s,bk in itertools.product(SOURCES,LOADS,(0,1),(0,1)):
            for driver,z in (('MOSI',0),('INT',1015),('INT',11000)):
                for r in (54.6,57.4):cases.append((edge,src,cap,s,bk,driver,z,r))
            if cap!=2:
                for r in (0,56):cases.append((edge,src,cap,s,bk,'matched',0,r))
    rows=list(crosstalk(legs,fields,length,cases))
    assert len(rows)==1440
    record('si/coupled-HOLD.csv',rows,write)
    pos=[v for v in rows if v['series_ohm']>50]
    assert all(v['crossings']==1 for v in pos)
    assert worst([v for v in rows if not v['series_ohm']],'far_excursion_V')>.30
    columns='edge_ns driver_ohm load_pF side back victim quiet_ohm series_ohm'.split()
    items={}
    for name,z in (('MOSI',0),('INT',1015),('INT',11000),('matched',0)):
        items.update(points([v for v in pos if v['victim']==name and v['quiet_ohm']==z],columns,
                         ('victim_peak_V','victim_other_end_V','far_excursion_V','settled_ns')))
    fine=list(crosstalk(legs,fields,length,items.keys(),dt=1.25))
    record('si/coupled-fine-HOLD.csv',fine,write)
    assert all(r['crossings']==1 for r in fine)
    difference=max(abs(a[k]-w[k])for a,w in zip(items.values(),fine,strict=True)
                   for k in ('victim_peak_V','victim_other_end_V','far_excursion_V','near_excursion_V'))
    v=worst(pos+fine,'victim_peak_V')
    peak=worst(pos+fine,'far_excursion_V')
    print('Modal',length,'peak',peak,'victim',v,'other',worst(pos+fine,'victim_other_end_V'),'change',difference)
    any_end=max(peak,v,worst(pos+fine,'near_excursion_V'),worst(pos+fine,'victim_other_end_V'))
    assert any_end+difference<.14 and difference<.01
    record('si/coupled-gates-HOLD.json',dict(**identity,cases=len(rows),matched_reference_error_V=residual,
          fine=len(fine),overlap_mm=length,far_excursion_V=peak,victim_excursion_V=v,
          victim_other_end_V=worst(pos+fine,'victim_other_end_V'),fine_change_V=difference,
          receiver_3p60_remaining_V=.14-v-difference,receiver_abs_0p30_remaining_V=.30-v-difference,
          either_end_3p60_remaining_V=.14-any_end-difference),write)

def usb_experiment(work,b,identity,write):
    legs=sections(b)
    # The even/odd solver's USB widths refer to the uniform sections.
    # Bind to the issued representative parallel traces before using it.
    from channel import make_cases
    actual,_=make_cases(b)
    assert {float(z['width']) for z in actual if z['variant']=='nominal' and z['as_routed']=='True'}=={.15,.21,.22}
    # USB and coupled runs use their own scratch for the field executable.
    fields,_=solve_fields(work,b,False)
    z=usb_geometry(b)
    usb_screen(legs,z,fields,identity,write,check)

def usb_screen(legs,z,fields,identity,write,record):
    cases=[]
    for edge in (4,10):
        for plug,cap,side,back,r in itertools.product('AB',(2,8),(0,1),(0,1),(21.45,22.,22.55)):
            # Include the historical 37/52/67 Ω total TX model at 22 Ω.
            for src in (15,30,45):cases.append((edge,plug,src,cap,side,back,r,False))
            for src in (15,28,37,40.5,44,45,49.5,52):cases.append((edge,plug,src,cap,side,back,r,True))
    rows=list(usb(legs,z,fields,cases))
    assert len(rows)==1056
    record('si/usb-steps-HOLD.csv',rows,write)
    columns='edge_ns orientation source_ohm load_pF side back series_ohm direction'.split()
    items={}
    for direction,plug,adverse in itertools.product(('tx','rx'),'AB',(False,True)):
        matches=[x for x in rows if x['direction']==direction and x['orientation']==plug and
                 ((direction=='rx' and x['source_ohm']==15)==adverse)]
        if not matches:continue
        for pol in ('DP','DM'):
            items.update(points(matches,columns,[pol+'_far_excursion_V',pol+'_settled_ns','skew_half_ps']))
    finer=[(*params[:-1],params[-1]=='rx') for params in items]
    fine=list(usb(legs,z,fields,finer,dt=1))
    record('si/usb-fine-HOLD.csv',fine,write)
    change=max(abs(v[pol+'_far_excursion_V']-q[pol+'_far_excursion_V'])
               for v,q in zip(items.values(),fine,strict=True) for pol in ('DP','DM'))
    print('USB cases and fine step',len(rows),len(fine),'change',change)
    assert change<.01
    stats={}
    for direction,rev in (('tx',False),('rx',True),('low_R_rx',True)):
        for plug in 'AB':
            xs=[r for r in rows+fine if r['orientation']==plug and (r['direction']=='rx')==rev and
                ((r['source_ohm']==15)==(direction=='low_R_rx') if rev else True)]
            excursion=max(worst(xs,pol+'_far_excursion_V') for pol in ('DP','DM'))
            rx_spare=.14-excursion-change if rev else None
            print(direction,plug,'excursion',excursion,'RX screen',rx_spare)
            if direction=='rx':assert rx_spare>0
            if direction=='low_R_rx':assert rx_spare<0
            assert all(v[pol+'_crossings']==1 for v in xs for pol in ('DP','DM'))
            stats[direction+'_'+plug]=dict(excursion_V=excursion,receiver_3p60_spare_V=rx_spare,
                single_mid_crossings=True,max_skew_ps=worst(xs,'skew_half_ps'),
                slowest_settle_ns=max(worst(xs,p+'_settled_ns') for p in ('DP','DM')))
    record('si/usb-step-gates-HOLD.json',dict(**identity,cases=len(rows),fine=len(fine),
          change_V=change,geometry=z,screen=stats),write)

if __name__=='__main__':
    assert __debug__ and sys.argv[3:] in ([],['--write'])
    assert 'ngspice-39' in subprocess.check_output([os.environ['NGSPICE'],'--version'],text=True)
    name=sys.argv[2]
    b,identity=authority(Path(sys.argv[1]).resolve())
    with tempfile.TemporaryDirectory() as td:
        {'spi':challenge,'coupled':coupling,'usb':usb_experiment}[name](Path(td),b,identity,len(sys.argv)>3)
