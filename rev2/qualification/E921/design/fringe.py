"""Electrostatic pickup at U1404 pin 4 using the as-routed artwork.

One drive with every other node fixed gives the relevant row of the Maxwell
matrix by reciprocity. Report the fast-edge charge redistribution separately
from propagation through the supervisor chain. No device model is inferred.
"""
from pathlib import Path
import sys,subprocess,tempfile,math
from collections import defaultdict
from xml.etree import ElementTree as ET
from itertools import product
from functools import lru_cache
import json,lzma
import numpy as np
import shapely as sh
from plotted import authority,check,sha,E

NETS=('RUN_DIV','GND','UART0_RX','ESP_EN','+3V3','RUN_OK','RUN_SENSE','other')
EPS=8.8541878128 # fF / mm
def code(name):
    return 1+(NETS.index(name) if name in NETS else len(NETS)-1)

def solve(exe,metal,h,z,er):
    nz,ny,nx=metal.shape
    assert nz>=3 and metal.max()<=len(NETS)
    assert len(er)==len(z)-1==nz-1 and np.all(np.diff(z)>0.)
    ge=np.array(er)*EPS
    dz=np.diff(z)
    sl=ge*dz
    # Conductance proxies are face area times permittivity / node spacing.
    lateral=.5*(np.r_[sl,0.]+np.r_[0.,sl])
    vertical=np.r_[h*h*ge/dz,0.]
    src=(np.array([nx,ny,nz,len(NETS)],np.int32).tobytes()+lateral.tobytes()+
         vertical.tobytes()+metal.tobytes())
    res=subprocess.run([exe],input=src,capture_output=True)
    assert res.returncode==0,res.stderr
    it,err,e,bal,*q=map(float,res.stdout.split())
    assert abs(e-q[0])<1.e-6*e and all(a<=1.e-6 for a in q[1:]) and abs(sum(q))<1.e-6*e
    return dict(sites=int(metal.size),iterations=int(it),solver_error=err,
                energy_fF=e,net_charge_fC=bal,**{name+'_fF':abs(a) for name,a in zip(NETS,q,strict=True)})

def reference(exe):
    # Include both the surface and a material interface away from midgap.
    m=np.zeros((8,20,23),np.uint8)
    m[0]=2;m[-1]=1
    z=np.array([0,.05,.09,.12,.155,.24,.3,.35])
    er=[4.3]*3+[1.]*4
    expected=EPS*23*20*.05**2/(.12/4.3+.23)
    q=solve(exe,m,.05,z,er)
    assert abs(q['RUN_DIV_fF']/expected-1)<1.e-7
    return expected

def plates(b,work):
    solids=defaultdict(list)
    through=defaultdict(list)
    window=sh.box(60,-3,78,9)
    pads=defaultdict(list)
    for p in b['p']:
        if 5 not in p['l'] or p['attr']==3:continue # unplated J201 pegs
        poly=sh.union_all([sh.Polygon(q).buffer(0)for q in p['poly'] if len(q)>2])
        if not window.intersects(poly):continue
        solids[p['n']].append(poly)
        if p['ref'] in ('R829','R830','R831','U1404','C1415'):
            pads[p['n']].append(poly)
        if max(p['drill'])>0. and p['n']:
            through[p['n']].append(sh.Point(p['xy']).buffer(max(p['drill'])/2))
    for t in b['t']:
        if t['l']!=5:continue
        q=sh.LineString((t['a'],t['b'])).buffer(t['w']/2)
        if window.intersects(q):solids[t['n']].append(q)
    for v in b['v']:
        p=sh.Point(v['xy'])
        if window.intersects(p.buffer(.5)):
            solids[v['n']].append(p.buffer(v['w']/2))
            through[v['n']].append(p.buffer(v['d']/2))
    folder=work/'readback'
    plane,back=[sh.from_wkb((folder/f'ground-{i}.wkb').read_bytes()).intersection(window)for i in (4,5)]
    solids['GND'].append(back)
    def merged(table):
        return {k:sh.union_all(v)for k,v in table.items()}
    return merged(solids),merged(through),plane,merged(pads)

def model(exe,geometry,h,er,phase=0.,margin=0.,space=.203,copper=.07,mask=.01,fillet=.17,base=4.4):
    # In4 is referenced to the actual plotted ground, including clearances.
    # Use a grounded approximation of the deeper plane one layer below it.
    # Continue the slab to the numerical boundary. The pad-edge extension
    # beyond y=0 therefore keeps dielectric instead of external air.
    solids,barrels,g,pads=geometry
    xi=np.arange(64.-margin,74.5+margin,h)+(.5+phase)*h
    yi=np.arange(-.5-margin,6.+margin,h)+(.5+phase)*h
    x,y=np.meshgrid(xi,yi)
    z=np.r_[np.linspace(-.195,0,4),np.linspace(0,space,7)[1:],
            space+copper*np.array([.5,1]),space+copper+np.array([.01,.03,.065,.11,.17,.245,.34,.46,.62,.84,1.12,1.5,2.05,2.8])]
    layers=np.zeros((len(z),len(yi),len(xi)),np.uint8)
    ep=[4.6 if q<0. else base if q<space-1.e-10 else (4.2 if q<space+copper+mask-1.e-10 and mask>0. else er) for q in z[:-1]]
    layers[0]=2
    layers[3,sh.contains_xy(g,x,y)]=2
    for name,geo in barrels.items():
        layers[1:10,sh.contains_xy(geo,x,y)]=code(name)
    for name,geo in solids.items():
        ix=sh.contains_xy(geo,x,y)
        assert set(np.unique(layers[9,ix]))<={0,code(name)},name
        layers[9:12,ix]=code(name)
    if fillet:
        k=int(np.count_nonzero(z<=space+copper+fillet+1.e-10))
        for name,geo in pads.items():
            layers[12:k,sh.contains_xy(geo,x,y)]=code(name)
    # A crop cutting off any part of the picked-up node is inadmissible.
    assert sh.box(xi[0],yi[0],xi[-1],yi[-1]).contains(solids['RUN_DIV'])
    assert all(np.any(layers[9]==code(name))for name in NETS[:-1])
    row=solve(exe,layers,h,z,ep)
    return dict(pitch_um=h*1000.,overcoat_er=er,mask_above_mm=mask,fillet_mm=fillet,base_er=base,offset=phase,window_growth_mm=margin,
                copper_mm=copper,dielectric_mm=space,**row)

CASES={
    'nominal': (.05,1.),
    'coarse': (.075,1.),
    'refined': (.035,1.),
    'fine': (.025,1.),
    'left': (.05,1.,-.33),
    'right': (.05,1.,.33),
    'extended': (.05,1.,0.,1.),
    'wide': (.05,1.,0.,2.),
    'far': (.05,1.,0.,2.45),
    'extended fine': (.025,1.,0.,1.),
    'bare': (.05,1.,0.,0.,.203,.07,0.,0.),
    'mask': (.05,1.,0.,0.,.203,.07,.03,.17),
    'wall': (.05,1.,.25,0.,.255,.09,.065,.245,3.9),
    'thin': (.05,1.,-.25,0.,.144,.04,.03,.17),
    'flood': (.05,4.6,0.,0.,.203,.07,0.,0.,4.6),
    'flood fine': (.035,4.6,0.,0.,.203,.07,0.,0.,4.6),
    'flood wall': (.05,4.6,.25,0.,.255,.09,0.,.245,3.9)
}

HISTORY={
    '244':'1725ed3f784815daf6ebab804fa5089e66cbf707eac041ead909b240f4cbf3a1',
    '245':'e3abe69d7863e31d2b0c873499b0808bd515e3e5c0f7c7b0db80edf1eaf86573'
}

def earlier(n):
    # Cropped numerical geometry prepared by plates() on the two prior
    # K9 extractions and ground films. No plots or assembly files here.
    data=lzma.decompress((E/'design/controls'/f'{n}-reset.json.xz').read_bytes())
    assert sha(data)==HISTORY[n]
    d=json.loads(data)
    def solids(name):
        return {net:sh.from_wkb(wkb) for net,wkb in d[name].items()}
    return (solids('solids'),solids('barrels'),sh.from_wkb(d['plane']),solids('pads')),{k:d[k] for k in ('native_extract_sha256','pcb_sha256','artwork')}

def mesh(work):
    b,ident=authority(work)
    pinned(b)
    geometry=plates(b,work)
    rows=[]
    controls={}
    src=Path(__file__).with_suffix('.cpp')
    with tempfile.TemporaryDirectory() as d:
        exe=str(Path(d)/'field')
        subprocess.run(['g++','-std=c++17','-O3','-ffp-contract=off',str(src),'-o',exe],check=True)
        check_cap=reference(exe)
        for revision in (*HISTORY,'issued'):
            if revision!='issued':
                geo,controls[revision]=earlier(revision)
            else:
                geo=geometry
            for tag,params in CASES.items():
                if revision!='issued' and tag not in ('fine','wall','flood wall'):continue
                q=model(exe,geo,*params)
                rows.append(dict(revision=revision,stack=tag,**q))
                print(revision,tag,'RUN_DIV / UART0_RX / ESP_EN, fF',q['RUN_DIV_fF'],q['UART0_RX_fF'],q['ESP_EN_fF'],flush=True)
    return rows,dict(ident,reference_fF=check_cap,cpp_sha256=sha(src.read_bytes()),controls=controls)


def pinned(b):
    contacts={(p['ref'],p['num'])for p in b['p'] if p['n']=='RUN_DIV'}
    assert contacts=={('U1404','4'),('C1415','1'),('R829','2'),('R830','1'),('R831','2')}
    nets={e.attrib['name']:{(p.attrib['ref'],p.attrib['pin'])for p in e}
          for e in ET.parse(E/'checks/native.xml').findall('.//nets/net')}
    assert nets['RUN_DIV']==contacts
    assert nets['RUN_SENSE']=={('R827','2'),('R829','1')}
    assert ('J201','2') in nets['ESP_EN'] and ('J201','4') in nets['UART0_RX']
    parts=json.loads((E/'parts.json').read_text())
    assert ('C1415','2') in nets['GND']
    assert parts['C1415']['MPN']==parts['C816']['MPN']=='GCM1885C2A270FA16D'
    assert not parts['C1415']['dnp']
    assert parts['C203']['dnp']
    for ref,mpn in {'R827':'TNPW06031K00BEEA','R829':'TNPW060368K1BEEA',
                    'R830':'TNPW060319K6BEEA','R831':'RT0603BRD07470KL',
                    'U1404':'TLV4041R5DBVR'}.items():
        assert parts[ref]['MPN']==mpn and not parts[ref]['dnp'],ref

@lru_cache(maxsize=None)
def bias(vdd,raw,fitted,tdrift):
    # Current, ground displacement and R827+829, R830, R831 life allowances
    # take independent signs. The displacement is between U154 and U1404.
    samples=[]
    for a,b,c,d,e in product((-1.,1.),repeat=5):
        feed=(69100. if fitted else 111000.)*(1.+a*.0125)
        shunt=(19600. if fitted else 31600.)*(1.+b*.0125)
        pull=(470000. if fitted else 750000.)*(1.+c*tdrift)
        r=1./(1./feed+1./shunt+1./pull)
        samples.append((r*((raw+.08*d)/feed+vdd/pull+e*1.e-6),r))
    return min(x for x,r in samples),max(x for x,r in samples),max(r for x,r in samples)

def kick(step,cc,ctot,slew,r):
    # fF and ns. Use the larger time constant for the finite edge.
    tau=r*ctot*1.e-6
    return (step*cc/ctot)*(-math.expm1(-slew/tau)/(slew/tau) if slew else 1.)

def attacks(row):
    # The app programmer must isolate its I/O on loss of VTREF. Test
    # simultaneous 3.49 V steps without credit for that protection.
    # For the fitted divider challenge the cap separately, then the total node including
    # probes. Do not add the mutual capacitances a second time.
    ct_board=row['RUN_DIV_fF']*.001
    fitted=row['revision']=='issued'
    if fitted:
        loads=[('min',26.46+ct_board),('with 2pF',26.46+ct_board+2.),
               ('with 10pF',26.46+ct_board+10.),('installed high',52.54),
               ('total stress',53.54),('overload',78.5)]
    else:
        loads=[('min',ct_board),('with 2pF',ct_board+2.),('with 10pF',ct_board+10.),
               ('installed high',25.),('overload',50.)]
    for tdrift,vdd,(mode,total),pair in product((.025,.05) if fitted else (.025,),(1.6,1.8,3.,3.11605,3.49),loads,
                                 ('UART0_RX','ESP_EN','both','both and RUN_OK')):
        cc=sum(row[n+'_fF'] for n in ('UART0_RX','ESP_EN','RUN_OK')
               if pair==n or (pair.startswith('both') and (n!='RUN_OK' or pair.endswith(n))))
        floor,_,r=bias(vdd,0.,fitted,tdrift)
        lo=bias(vdd,.30,fitted,tdrift)[1]
        hi=bias(vdd,3.001,fitted,tdrift)[0]
        ceiling=bias(vdd,5.10,fitted,tdrift)[1]
        ct=total*1000.
        steps=[kick(3.49,cc,ct,s,r)for s in (0.,10.,100.,1000.)]
        assert steps[0]>steps[1]>steps[2]>steps[3]>0.
        floor_gap=floor-steps[0]
        hi_gap=hi-.510-steps[0]
        lo_gap=.4704-lo-steps[0]
        yield dict(revision=row['revision'],stack=row['stack'],R831_fraction=tdrift,aggressor=pair,VCC=vdd,load=mode,
            total_pF=total,transfer_fF=cc,max_R_ohm=r,tau_ns=r*ct*1.e-6,step_mV=steps[0]*1000.,
            ns10_mV=steps[1]*1000.,ns100_mV=steps[2]*1000.,us1_mV=steps[3]*1000.,
            floor_at_raw_zero_mV=floor_gap*1000.,abs_mV=(.30+floor_gap)*1000.,
            headroom_mV=(5.5-ceiling-steps[0])*1000.,assert_mV=1000.*lo_gap,
            release_mV=1000.*hi_gap,residual_OD_mV=1000.*min(hi_gap,lo_gap)-100.,
            margin_to_typical_20mV=20.-1000.*steps[0],
            independent_hysteresis_spare_mV=.4-1000.*steps[0],
            status='HOLD')

def analyze(rows,ident):
    by={r['stack']:r for r in rows if r['revision']=='issued'}
    assert list(by)==list(CASES) and len(rows)==len(CASES)+6
    for q in rows:
        assert q['solver_error']<=1.01e-10 and abs(q['net_charge_fC'])<.0001
        assert abs(q['RUN_DIV_fF']-sum(q[k+'_fF']for k in NETS[1:]))<.0001
    def value(s):
        a=by[s]
        return a['UART0_RX_fF']+a['ESP_EN_fF']
    convergence={s:round(value(s)/value('fine')-1.,7) for s in
                 ('nominal','coarse','refined','fine','left','right','extended')}
    # Reject the original cropped-domain convergence claim. Keep its
    # larger transfer in every screen and test the expanded boundaries.
    domain={a+' to '+b:round(value(b)/value(a)-1.,7) for a,b in (
            ('nominal','extended'),('extended','wide'),('wide','far'),('extended','extended fine'))}
    assert abs(convergence['refined'])<.15 and abs(domain['nominal to extended'])>.05
    assert max(abs(domain[k]) for k in ('extended to wide','wide to far'))<.05
    assert abs(domain['extended to extended fine'])<.15
    assert value('bare')<value('nominal')<value('wall')<value('flood wall')
    table=[t for r in rows for t in attacks(r)]
    assert len(table)==len(CASES)*240+600
    def worst(selected):
        return {k:round(min(r[k]for r in selected),6)for k in
                ('floor_at_raw_zero_mV','abs_mV','headroom_mV','assert_mV','release_mV',
                 'residual_OD_mV','margin_to_typical_20mV','independent_hysteresis_spare_mV')}
    def paired(ver):
        return [q for q in table if q['revision']==ver and q['aggressor']=='both']
    controls={rev:worst(paired(rev))for rev in HISTORY}
    assert controls['244']['margin_to_typical_20mV']<0. and controls['245']['floor_at_raw_zero_mV']<0.
    fitted=[q for q in table if q['revision']=='issued']
    margins=worst(fitted)
    assert min(v for k,v in margins.items() if k!='independent_hysteresis_spare_mV')>0.
    # The independent VIT limits leave just 0.4mV guaranteed separation
    # at specified rails. A static state is easier to hold than a crossing.
    assert margins['independent_hysteresis_spare_mV']<0.
    summary={}
    for ver in (*HISTORY,'issued'):
        summary[ver]={s:round(max(q['step_mV'] for q in paired(ver)
                         if q['stack']==s),6) for s in ('fine','wall','flood wall')}
    assert 33.<summary['244']['fine']<34. and 8.<summary['245']['fine']<11.
    assert summary['issued']['fine']<1. and summary['issued']['flood wall']<4.
    result=dict(ident,runs=len(rows),responses=len(table),difference_to_fine=convergence,window_change=domain,
            earlier_spares=controls,issued_all_pressure_spares=margins,paired_step_mV=summary,
            disposition='Conditional hold in stable states. Measure edge timing, recrossing and the partial-power floor. HOLD.')
    return table,result

def main(work,write):
    rows,ident=mesh(work)
    table,result=analyze(rows,ident)
    check('si/reset-field-HOLD.csv',rows,write)
    check('si/reset-pickup-HOLD.csv',table,write)
    check('si/reset-input-HOLD.json',result,write)
    print('RUN_DIV sensitivity, mV',result['paired_step_mV'])

if __name__=='__main__':
    assert __debug__ and sys.argv[2:] in ([],['--write'])
    main(Path(sys.argv[1]),len(sys.argv)==3)
