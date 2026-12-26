"""R1404 calibration transfer. Synthetic station only, no DUT or fixture access.

Compile the issued command path against the sealed simulated ADC and storage.
Exercise the existing calibration executable with the installed divider,
then sweep sign combinations omitted by the older correlated shunt model.
"""
import csv
from functools import lru_cache
from itertools import product
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET

from prereg import E, digest, save


OUT = ['trim-gates','station','station-controls','shunt-signs','window-controls','cells','span','transition']
SIGNS = (-1,1)


def read(path):
    with path.open(newline='') as f:
        return list(csv.DictReader(f))


def oil(a):
    """Check both channels against the same pins as E9.12, with the actual E9.20 population."""
    parts,pins,require=a.parts,a.pins,a.require
    for j,signal,amp,fb,adc,low in ((510,"OIL_SIG","OIL_AMP_OUT","OIL_FB","ADC_OIL_AIN0","OIL_FILTERED"),
                                     (520,"OIL_5V","OIL_EXC_AMP_OUT","OIL_EXC_FB","ADC_EXC_REFP","OIL_EXC_FILTERED")):
        materials=("RU73X2A20KLTDF","RNCF0603TKW499R","RNCF0805TKW16K0","RNCF0603TKW499R","CRCW0603100RFKEA")
        for i,(n1,n2) in enumerate(((signal,low),(low,'GND'),(amp,fb),(fb,'GND'),(amp,adc)),1):
            ref='R'+str(j+i)
            require(parts[ref]["MPN"]==materials[i-1] and parts[ref]["Value"].split()[0]==("20k","499R","16k","499R","100R")[i-1] and pins[ref]=={'1':n1,'2':n2},ref)
        for i,mpn,node in ((1,"GCM188R71C105KA64D",low),(3,"GRM1885C1H472JA01D",adc)):
            ref='C'+str(j+i)
            require(parts[ref]['MPN']==mpn and pins[ref]=={'1':node,'2':'GND'},ref)
    require(parts["U502"]["MPN"]=="OPA2333AIDR" and parts["U905"]["MPN"]=="ADS112C04IPWR","amplifier and converter")
    for ref,pairs in [('U502',enumerate(("OIL_AMP_OUT","OIL_FB","OIL_FILTERED","GND","OIL_EXC_FILTERED",
                                          "OIL_EXC_FB","OIL_EXC_AMP_OUT","5V_ANALOG"),1)),
                      ('U905',((1,'GND'),(8,'GND'),(9,'ADC_EXC_REFP'),(11,'ADC_OIL_AIN0'),(12,'5V_ANALOG')))]:
        require(all(pins[ref][str(i)]==n for i,n in pairs),ref)

    for j in (510,520):
        for i in range(1,5):
            assert parts['R'+str(j+i)]['Value'].endswith(' /0.01% 2ppm')
    set_network(a,ACTIVE,(2,2,2,2))


ACTIVE=(20000,499,16000,499)
HISTORY=(12700,1000,10000,1000)


def set_network(a,network,tcr):
    a.fitted_values=network
    a.ppm=tcr
    a.components.__defaults__=(a.fitted_limits,network)


def identity(a):
    # Use the actual CAD and pin assignments. No implicit E9.12 part lookup.
    a.parts = json.loads((E/'parts.json').read_bytes())
    a.pins = {}
    for net in ET.parse(E/'checks/native.xml').find('nets'):
        for item in net:
            key = item.get('pin')
            row = a.pins.setdefault(item.get('ref'),{})
            assert key not in row
            row[key] = net.get('name')
    oil(a)
    for ref,mpn,first,last in (
            ('R1401','RNCF0603TKW4K99','SENSOR_REG','EXC_DIV_TOP'),
            ('R1402','PTFR0603B360RN9','EXC_DIV_TOP','EXC_FB'),
            ('R1403','RNCF0603TKW1K00','EXC_FB','EXC_DIV_BOT'),
            ('R1404','RT0603WRB0714R3L','EXC_DIV_BOT','GND'),
            ('C1409','C1210C224J3GACAUTO','SENSOR_REG','EXC_FB')):
        assert a.parts[ref]['MPN']==mpn and a.pins[ref]=={'1':first,'2':last},ref
    assert a.parts['R1401']['Value']=='4.99k /0.01% 2ppm'
    assert a.parts['R1404']['Value']=='14.3R /0.05% 10ppm'


def components(history=False):
    # Fitted, 125 K and two RT wear increments, with the greater historical
    # spread kept independently on the 1 kΩ lower leg. The extra RT contact
    # excursion and one-way additional path resistance have distinct signs.
    for st,su,sb,sd,trace,sf,si,ir in product(SIGNS,SIGNS,SIGNS,SIGNS,(0.,.05),SIGNS,
                                               SIGNS,(0.,1./40e6)):
        yield (4990*(1+st*(.0001+125*2e-6+.0005)),
               360*(1+su*(.001+125*10e-6+.001+.01/360)),
               1000+2*sb,
               (14.0+sd*(14.0*(.001+125*25e-6+2*.005)+2*.05+.05)+trace if history else
                14.3+sd*(14.3*(.0005+125*10e-6+2*.005)+2*.05+.05)+trace),
               .8+sf*.008,si*150e-9,ir)


def shift(leg,parameters,sign,contact):
    t,u,b,d,fb,bias,ir=parameters
    branch,r=leg
    shunt=r*(1+sign*.001)+contact
    def network(top,bot):
        rt=1./(1./(top+u)+ir)
        return fb+rt*(fb/(bot+d)+bias)
    if branch=='top':
        return network(t*shunt/(t+shunt),b)-network(t,b)
    assert branch=='bottom'
    return network(t,b*shunt/(b+shunt))-network(t,b)


def stages(a,values):
    loss,ng,z=a.nonideality(values,a.fitted_limits,400e6)
    offset=ng*(10e-6+400e-12*z+5e-6*.25+.5e-9*1001+.40/a.Amin)+102e-8+.0006+.00025+.00025
    gains=[a.gain(a.components(d,a.fitted_limits,values)) for d in product(SIGNS,repeat=4)]
    slopes=[g*(1+x*.0005)/(1+y*.0015)/factor for g,x,y,factor in product(gains,SIGNS,SIGNS,(1.,loss))]
    return min(slopes),max(slopes),offset


def boundaries(a,lib):
    # No planner edits. The legacy planner fixes targets. Apply its selected
    # contact values to a new physical plant and perturb both endpoints.
    cal=a.cal
    assert a.gain_nominal==cal.GAIN==.8047847652
    assert a.fitted_values==ACTIVE
    parameters=list(components())
    assert len(parameters)==256
    points=[]
    for mv in range(4920,5090):
        branch=[cal.choose(mv/1000,cal.voltage(w)) for w in ('low','high')]
        # For every common circuit combine the worst opposing shunt errors.
        # Also cross separate DUTs at the two endpoints as a stronger bound.
        low,high=[],[]
        for c in parameters:
            for leg,extras in zip(branch,(low,high)):
                extras.extend(mv/1000+shift(leg,c,s,r) for s,r in product(SIGNS,(0.,2.)))
        points.append((mv,branch,min(low),max(low),min(high),max(high)))
    records=[]
    # Rejected or alternate networks are never substituted in the firmware.
    for design,values in [('issued',a.fitted_values),('499 bottoms',(12700,499,10000,499)),
                          ('22.6/18 top',(22600,1000,18000,1000)),
                          ('24.9/20 top',(24900,1000,20000,1000))]:
        lower,upper,offset=stages(a,values)
        load=1e6*5.10/(.998*sum(values[:2]))+1.
        for mv,branch,lo,lom,hil,hi in points:
            # Include last-count quantization and the full independent meter
            # uncertainty on the opposed side, plus two endpoint safety guards.
            bound=lower*(hil-lom)-.000251
            mismatch=0.
            refused=0
            for sign,volts,polarity in product(SIGNS,(lo,lom,hil,hi),SIGNS):
                raw=round(4000*(volts*(upper if sign==1 else lower)+offset*sign))/4000
                known=volts+.0006*polarity
                mismatch=max(mismatch,abs(raw/cal.GAIN-known))
                refused+=not lib.sample(raw,known,True)
            records.append(dict(network=design,base_mV=mv,topology_low=branch[0][0],
                 resistance_low=branch[0][1],topology_high=branch[1][0],resistance_high=branch[1][1],
                 low_V=lo,high_V=hi,low_spare_mV=(lo-4.9012)*1000,high_spare_mV=(5.0988-hi)*1000,
                 raw_span_V=bound,span_spare_uV=(bound-.100002)*1e6,
                 gain=a.gain(values),meter_error_mV=mismatch*1000,
                 error_spare_mV=(.040-mismatch)*1000,refused=refused,load_uA=load,
                 load_spare_uA=380-load,status='HOLD'))
    return records


def partition(a,lib):
    """Evaluate the continuous baseline range, including both sides of every tie.

    The planner offsets are additive and the contact plan minimizes absolute
    target error. Its decision boundaries are the adjacent center midpoints.
    Expand cells by 10 pV, far above roundoff in the binary64 expressions.
    """
    cal=a.cal
    start,end=4.92,5.089
    params=list(components())
    levels=cal.LEVELS['EXC']
    assert levels==['low','minus','normal','plus','high']
    offsets=sorted((cal.predict(0.,.8,4990.,1000.,name,r),name,r)
        for name,first in (('top',120000),('bottom',22000))
        for r in range(first,3000001,1000))
    assert len(offsets)==5860 and min(y[0]-x[0] for x,y in zip(offsets,offsets[1:]))>1.e-7
    @lru_cache(maxsize=None)
    def extrema(leg):
        x=[shift(leg,c,s,g) for c in params for s,g in product(SIGNS,(0.,2.))]
        return min(x),max(x)
    uncertain=.0006
    lower,upper,offset=stages(a,a.fitted_values)
    # Enclose the whole quantization staircase, even between ADC codes.
    def mismatch(v):
        return max(abs((v*m+sign*(offset+.000125))/cal.GAIN-v)+uncertain
                   for m,sign in product((lower,upper),SIGNS))
    summary=[]
    grid={}
    witnesses=set()
    total=0
    eps=1.e-11
    for mode in levels:
        target=cal.voltage(mode)
        centers=[(target-d,(kind,r)) for d,kind,r in reversed(offsets)]
        points=[start]+[(x[0]+y[0])/2 for x,y in zip(centers,centers[1:])]+[end]
        row=grid[mode]=[]
        for i,(_,leg) in enumerate(centers):
            left=max(points[i]-eps,start)
            right=min(points[i+1]+eps,end)
            if left>right:
                continue
            dmin,dmax=extrema(leg)
            # One uncertainty at the open baseline, then a distinct error
            # on the closed reading. The station guards once more.
            vmin=left-uncertain+dmin
            vmax=right+uncertain+dmax
            row.append(dict(mode=mode,left_V=left,right_V=right,branch=leg[0],ohm=leg[1],
                shift_min_V=dmin,shift_max_V=dmax,
                low_mV=(vmin-4.9-2*uncertain)*1e3,high_mV=(5.10-2*uncertain-vmax)*1e3,
                target_mV=(.025-uncertain-max(abs(vmin-target),abs(vmax-target)))*1e3,
                meter_mV=(.040-max(mismatch(vmin),mismatch(vmax)))*1e3))
        assert row[0]['left_V']==start and row[-1]['right_V']==end
        assert all(0<r['right_V']-l['left_V']<3*eps for r,l in zip(row,row[1:]))
        total+=len(row)
        candidates=set()
        for key in ('low_mV','high_mV','target_mV','meter_mV'):
            chosen=min(range(len(row)),key=lambda i:row[i][key])
            candidates.add(chosen)
            summary.append(dict(test=key,cells=len(row),**row[chosen],status='HOLD'))
        # Check the active station chooser at every limiting cell and
        # both neighbors, plus deterministic probes across the entire range.
        for j in set(range(0,len(row),113)) | {len(row)-1} | {
                b+k for b in candidates for k in (-1,0,1) if 0<=b+k<len(row)}:
            item=row[j]
            left,right=item['left_V'],item['right_V']
            expected=item['branch'],item['ohm']
            assert cal.choose((left+right)*.5,target)==expected
            if j in candidates:
                witnesses.update((left,right))
    ends=grid['high']
    k=0
    spans=[]
    for low in grid['low']:
        while ends[k]['right_V']<low['left_V']:
            k+=1
        j=k
        while j<len(ends) and ends[j]['left_V']<=low['right_V']:
            high=ends[j]
            # Same baseline, same ADC slope. Oppose even divider and
            # fixture signs. Subtract two half-LSBs plus one microvolt.
            spare=(high['shift_min_V']-low['shift_max_V'])*lower-.000251-.100002
            spans.append((spare,max(high['left_V'],low['left_V']),min(
                high['right_V'],low['right_V']),low['branch'],low['ohm'],high['branch'],high['ohm']))
            j+=1
    spare,left,right,bl,rl,bh,rh=min(spans)
    print('Continuous plan',total,len(spans),min(spans),flush=True)
    witnesses.update((left,right))
    for point in (left,right):
        assert start<=point<=end
    # Keep the worst overlap record separate from the sweeps of the five levels.
    common=[dict(cells=len(spans),low_branch=bl,low_ohm=rl,high_branch=bh,high_ohm=rh,
                 left_V=left,right_V=right,spare_uV=spare*1e6,
                 with_1mV_droop_uV=(spare-.001*lower)*1e6,
                 minimum_gain=lower,maximum_gain=upper,total=total,
                 different_contacts=extrema.cache_info().currsize,status='HOLD')]
    # Re-enter the actual station on both sides of the limiting transitions.
    actual=[]
    baseline=sorted({max(start,min(end,p+side*delta)) for p in witnesses
                     for side,delta in product(SIGNS,(5.e-9,5.e-6,.000125))})
    for base in baseline:
        for sign in SIGNS:
            fixture=a.Fixture(lib,base,sign)
            report={}
            cal.run(fixture.device,fixture,report,True,nonces=iter(f'{i:016X}' for i in range(1,32)))
            assert fixture.is_off() and report['outputs_off'] and report['verdict']=='electrical sweep only'
            paired=max(r['ratio_upper'] for r in report['readings'] if 'ratio_upper' in r)
            actual.append(dict(base_V=repr(base),sign=sign,pair=paired,ratio=report['ratio'],
                SIG=report['bounds']['SIG'],EXC=report['bounds']['EXC'],crc=report['crc'],
                revision=report['revision'],off=True,status='HOLD'))
    print('Critical continuous cases',len(actual),max(r['ratio'] for r in actual),flush=True)
    return [summary,common,actual]


def prepare(work):
    sys.path.insert(0,str(E/'tools'))
    import bench
    root=work/'E920'
    staged=bench.scope['stage'](root)
    assert staged==root/'bench/first-article'
    sys.path.insert(0,str(root/'station'))
    import calibrate as cal
    assert cal.IMAGE==digest('images/cca_telemetry.ino.bin')
    sys.path.insert(0,str(E.parent/'E912/tools'))
    import analog as a
    assert a.cal is cal and cal.__file__==str(root/'station/calibrate.py')
    identity(a)
    a.target=work/'results'
    a.station=root/'station'
    a.src=root/'firmware-source/firmware/rev1/cca_telemetry/src'
    assert a.src.is_dir()
    # The acquisition scheduler changed. The sealed host's ADC supplies
    # prepared conversions and always returns InputCount (no new conversion).
    # Any attempted rearm is a hard failure. Real scheduling is tested by
    # recorder/oil.py, independent of this static accuracy experiment.
    h=a.station/'host/commands.cpp'
    original=h.read_text()
    knot='Input service(){return InputCount;}'
    assert original.count(knot)==1
    h.write_text(original.replace(knot,knot+'\nbool armNext(){assert(false);return false;}'))
    lib=a.build(work)
    prior=a.div
    a.div=lambda x,y:prior(x,y)[:3]+(14.3*(1+.014*y),)
    # Pure lookup. Caching is only for the synthetic baseline sweep.
    cal.choose=lru_cache(maxsize=None)(cal.choose)
    return a,lib


def probe(a,lib):
    """E9.12 per-code gate sweep with the new physical gains, offset and poles."""
    gain,components,signs,fit,div=a.gain,a.components,a.signs,a.fit,a.div
    require,gain_nominal,cal=a.require,a.gain_nominal,a.cal
    fitted_values,fitted_limits=a.fitted_values,a.fitted_limits
    nonideality,Amin=a.nonideality,a.Amin
    table,target=a.table,a.target
    assert fitted_values==ACTIVE and a.ppm==(2,)*4
    uncertainty=.0006
    require(abs(gain((1e6,4020,2e5,1e3))-gain_nominal)<1e-9,"nominal firmware gain")
    require(abs(gain(fitted_values)-.8048685301722035)<1e-12,"assembled gain")
    gains=[gain(components(s)) for s in product(signs,repeat=4)]
    # Amplifier error at 25 C. Budget ±10uV, 400pA across both source impedances,
    # 0.25 V supply movement at 5uV/V, 0.5nA post-cleaning leakage, 10nA ref loading,
    # ADC Vio referred across /4, nonlinearity and an independent noise sensitivity.
    loss,noise,z=nonideality(fitted_values,fitted_limits,400e6)
    offset_V=noise*(10e-6+400e-12*z+5e-6*.25+.5e-9*1001+.40/Amin)+102*10e-9+4*150e-6+.00025+.00025
    slopes=[g*(1+a*.0005)/(1+b*.0015)/factor for g,a,b,factor in product(gains,signs,signs,(loss,1.))]
    require(abs(noise-33.07054172351103)<1e-10 and 970<z<972 and abs(loss-1.0001669931647474)<1e-13,"filter poles")
    require(.06*4.9*min(slopes)-offset_V>.100 and 5.1*max(slopes)+offset_V<4.55-.100,"linear drive")
    results=[]
    for mv in range(4920,5090):
        base=mv*.001
        branches=[cal.choose(base,cal.voltage(w)) for w in ("low","high")]
        pairs=[]
        for x,y,l,h,f,i in product(signs,repeat=6):
            low,high=fit(branches,(l,h),div(x,y),.8+.008*f,i*150e-9)
            pairs.append((base+low,base+high))
        low,high=min(a for a,b in pairs),max(b for a,b in pairs)
        least=min(b-a for a,b in pairs)
        require(4.90+2*uncertainty<low<high<5.1-2*uncertainty,(low,high))
        # Lower bound over arbitrary phase of both endpoint quantizers, including rounding of readback.
        min_span=min(slopes)*least-.000251
        tested=0
        worst=0
        for e,off,polarity in product(slopes,signs,signs):
            for v in (low,high):
                raw=round((v*e+off*offset_V)*4000)/4000
                known=v+polarity*uncertainty
                require(lib.sample(raw,known,True),(mv,e,raw,known))
                worst=max(worst,abs(raw/gain_nominal-known))
                tested+=1
        require(min_span>=.100002 and worst<.04,(mv,min_span,worst))
        results.append(dict(base_V=mv/1000,low_V=low,high_V=high,span_min_V=min_span,
                           max_meter_error_V=worst,offset_V=offset_V,trim_pairs=len(pairs),gate_samples=tested))
    require(not lib.sample(.8*5+.060,5,True) and not lib.sample(4,4.89,True),"guard controls")
    table(target/"trim-gates.csv",results)
    return results


def exercise(work):
    a,lib=prepare(work)
    cal=a.cal
    # Retain the historical 11x noise-gain, 60 ppm loss and E9.12 drift
    # controls separately. The new 33x stage has 167 ppm finite gain loss,
    # charged in full to the unchanged ratio, drive, span and meter limits.
    set_network(a,HISTORY,(5,2,2,2))
    a.probe(lib)
    controls=a.station_runs(lib)
    assert len(controls)==340
    a.temperature(controls)
    assert (a.target/'thermal-ratio.csv').read_bytes()==(
        E.parent/'E912/checks/sensors/thermal-ratio.csv').read_bytes()
    set_network(a,ACTIVE,(2,2,2,2))
    probe(a,lib)
    station=a.station_runs(lib)
    assert max(t['ratio'] for t in station)<=.00130
    # The separate E9.20 oil study includes installed return potentials,
    # lifetime stresses and the independent gain, TCR and load sweeps.
    trials=boundaries(a,lib)
    rejected=[]
    for base,sign in product((4.919999,5.089001),SIGNS):
        fixture=a.Fixture(lib,base,sign)
        report={}
        try:
            cal.run(fixture.device,fixture,report,True)
        except ValueError as exc:
            assert 'untrimmed DC voltage' in str(exc) and report['outputs_off'] and fixture.is_off()
            rejected.append(dict(base=base,sign=sign,error=str(exc),off=True))
        else:
            raise AssertionError('out-of-window trim accepted')
    return [read(a.target/(k+'.csv')) for k in OUT[:3]]+[trials,rejected]+partition(a,lib)


def review(data):
    gates,station,controls,rows,rejected,cells,span,transition=data
    assert list(map(len,data))==[170,340,6,680,4,20,1,248],list(map(len,data))
    keys=('low_mV','high_mV','target_mV','meter_mV')
    assert {(x['mode'],x['test']) for x in cells}==set(product(('low','minus','normal','plus','high'),keys))
    assert sum(int(x['cells']) for x in cells if x['test']=='low_mV')==25565
    assert min(float(x[k]) for x in cells for k in keys)>0.
    raw,=span
    assert tuple(int(raw[k]) for k in ('cells','total','different_contacts'))==(8717,25565,5835)
    assert float(raw['spare_uV'])>float(raw['with_1mV_droop_uV'])>0.
    assert len({r['base_V'] for r in transition})==124
    for v in {r['base_V'] for r in transition}:
        assert {int(r['sign']) for r in transition if r['base_V']==v}==set(SIGNS)
    assert all(r['off']=='True' and float(r['ratio'])<=.00130 and float(r['pair'])<=.006
               for r in transition)
    for table in (controls,rejected):
        assert all(x['off']=='True' for x in table)
    assert all(float(x['signal_error_V'])==.04 and 'ratio' in x['refused'] for x in controls)
    assert min(float(x['span_min_V']) for x in gates)>=.100002
    assert max(float(x['max_meter_error_V']) for x in gates)<.040
    assert max(float(x['ratio']) for x in station)<=.00130
    assert max(float(x['max_pair']) for x in station)<=.006
    keys='low_spare_mV high_spare_mV span_spare_uV error_spare_mV load_spare_uA'.split()
    summary={}
    for label in ('issued','499 bottoms','22.6/18 top','24.9/20 top'):
        subset=[r for r in rows if r['network']==label]
        assert [int(r['base_mV']) for r in subset]==list(range(4920,5090))
        summary[label]={k:min(float(r[k]) for r in subset) for k in keys}
        summary[label]['refused']=sum(int(r['refused']) for r in subset)
    print('Shunt sweeps',summary,flush=True)
    assert min(summary['issued'][k] for k in keys)>0. and summary['issued']['refused']==0
    assert summary['499 bottoms']['load_spare_uA']<0.
    assert summary['24.9/20 top']['error_spare_mV']<0. and summary['24.9/20 top']['refused']>0
    assert summary['22.6/18 top']['refused']==0
    return summary


def main():
    assert __debug__ and sys.argv[1:] in ([],['--simulate'],['--simulate','--write'])
    write='--write' in sys.argv
    names=['oil-'+s+'-HOLD.csv' for s in OUT]
    if '--simulate' in sys.argv:
        with TemporaryDirectory() as d:
            rows=exercise(Path(d))
        for path,table in zip(names,rows,strict=True):
            save(path,table,write)
    results=review([read(E/'checks'/p) for p in names])
    inputs=['cad/GR86_Rev1.kicad_pcb','parts.json','checks/native.xml','design/metrology.py',
       'tools/bench.py','tools/native_stage.py','operator/product.py','inspection/binding-HOLD.json','operator/fit_limits.py',
       'firmware-source/firmware/rev1/SOURCE_MANIFEST.json','images/cca_telemetry.ino.bin',
       '../E9/station/calibrate.py','../E9/station/trim.py','../E9/station/host/commands.cpp',
       '../E912/tools/analog.py','../E912/checks/sensors/thermal-ratio.csv']
    hashes={p:digest(p) for p in inputs+['checks/'+n for n in names]}
    save('oil-station-HOLD.json',dict(controls=10,shunt_inputs_per_base=2048,
         gates=170,station=340,transitions=248,regions=25565,opposed=8717,comparison=results,sha256=hashes,status='HOLD'),write)
    print('E9.20 paired handlers, opposed trim, ratio and untrimmed refusals. HOLD.')


if __name__=='__main__':
    main()
