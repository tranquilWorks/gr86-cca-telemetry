"""Cross-check fitted identities, deltas and the installed envelopes.
Reference numerical witnesses are preserved in E920. Rerun study.py and ten.py
alongside this reader to regenerate the witnesses from frozen inputs.
"""
from decimal import Decimal as D
import json,math,sys
from economics import E,B,F,S,read,keep,price
C=B/'experiments/cost'

def require_map(d):
    assert {r for r,p in d.items() if p.get('MPN')=='RNCF0603TKW1K00'}=={'R1403'}
    assert {r for r,p in d.items() if p.get('MPN')=='RNCF0603TKW10K0'}==set(
        'R123 R132 R185 R813 R815 R817 R819 R820'.split())
    for r,(mpn,sku,land) in {
        'C177':('GCM1885C1H182FA16D','C17318160','E920_MURATA_1608'),
        'D101':('SDT15150VP5-7','C7357199','E912_DIODES_POWERDI5_K1'),
        'R203':('PTFR0603Q1K00N9','C23067434','E921_PTFR_0603'),
        'R1407':('CRCW06031K00FKEA','C844920','E921_CRCW_0603')}.items():
        p=d[r]
        assert p['MPN']==p['SupplierMPN']==mpn and p['LCSC']==sku and p['Footprint']=='RevB:'+land
        assert p['Assembly']=='FACTORY_SMT' and not p['dnp']

def main():
    parts=json.loads((E/'parts.json').read_bytes())
    require_map(parts)
    old=json.loads((B/'parts.json').read_bytes())
    for r in ['C177','D101','R203','R1407']:
        try:require_map({**parts,r:old[r]})
        except AssertionError:pass
        else:raise AssertionError(r+' reversed change')
    for r in ['C177','D101']:
        stem={'C177':'GCM1885C1H182FA16','D101':'SDT15150VP5-'}[r]
        assert parts[r]['MPN'].startswith(stem) and old[r]['MPN'].startswith(stem)
        assert old[r]['Footprint']==parts[r]['Footprint']
    contact=read(E/'checks/contact-HOLD.csv')
    wet=read(E/'checks/reflow-HOLD.csv')
    arrays={'R203':(.85,1.,1.06,200,10,5000,3.63),'R1407':(.75,.75,1.,10000,100,33000,3.46)}
    measured=[]
    for ref,(gap,x,y,ppm,tcr,limit,v) in arrays.items():
        m=parts[ref]['MPN']
        available=limit-(ppm+tcr*125+ppm*tcr*125/1.e6)
        assert available>0
        contacts=[a for a in contact if a['ref']==ref]
        lands=[a for a in wet if a['ref']==ref]
        for data in (contacts,lands):
            assert len(data)==2 and {a['pin']for a in data}=={'1','2'}
            assert all(a['MPN']==m for a in data)
        for a in lands:
            assert all(math.isclose(float(a[k+'_mm']),z,abs_tol=1e-6)
                       for k,z in zip(['gap','length','width'],[gap,x,y],strict=True))
            assert float(a['axial_mm'])>.075 and float(a['transverse_mm'])>.100 and float(a['area_ratio_120um'])>.66
        assert all(float(a['margin_175um'])>0 for a in contacts)
        rmin=1000*(1-limit*1.e-6)
        vdrv=v**2*1000/rmin
        assert vdrv<14
        measured.append(dict(ref=ref,mpn=m,installed_ppm=limit,initial_ppm=ppm,TCR=tcr,
            additional_positive_budget_ppm=available,opposed_drive_V=v,upper_mW=vdrv,
            thermal_nV_sqrt_Hz_125C=1e9*math.sqrt(4*1.380649e-23*398.15*(2000-rmin)),
            contact_um_beyond_175=1000*min(float(a['margin_175um']) for a in contacts),
            reflow_axial_um=1000*min(float(a['axial_mm']) for a in lands),
            reflow_transverse_um=1000*min(float(a['transverse_mm']) for a in lands),
            area_ratio=min(float(a['area_ratio_120um']) for a in lands),status='HOLD'))
    assert measured[0]['additional_positive_budget_ppm']==3549.75
    assert measured[1]['additional_positive_budget_ppm']==10375
    keep('limits-HOLD.csv',measured)
    a,=[r for r in read(C/'reset-HOLD.csv') if r['R203_total_fraction']=='0.005']
    assert float(a['EN_low_spare_mV'])>6.76 and float(a['fixed425_mV'])<0
    b={r['metric']:float(r['guarded_spare']) for r in read(C/'drive-HOLD.csv') if r['R1407_total_fraction']=='0.033'}
    assert len(b)==11 and min(b.values())>0 and b['separation']>=.52 and b['turn']>=.78
    assert b['up_mA']>1.32 and b['down_mA']>1.22
    now={r['code']:r for r in read(F/'public-20261226-HOLD.csv')}
    other={r['code']:r for r in read(S/'alternates-HOLD.csv')}
    for ref in ('D101','C177'):
        assert other[old[ref]['LCSC']]['process']=='manualWeld'
        item=now[parts[ref]['LCSC']]
        assert item['process']=='smtWeld' and item['isBuyComponent']=='1' and item['canPresaleNumber']=='0'
    assert now[parts['F1101']['LCSC']]['process']=='manualWeld'
    assert now[parts['L121']['LCSC']]['isBuyComponent']=='0'
    assert now[parts['C1404']['LCSC']]['brand']=='--'
    assert now['C3833292']['listed_mpn']=='CGA6M1X7S1A336M200AC'
    candidates=[]
    for k in ['C2482678','C4346332','C4053983','C4161841','C844259','C346569','C51822132','C4069890']:
        x=now|other
        p=x[k]
        count=max(400+2*int(p['lossNumber']),int(p['preMinPurchaseNum']),2*int(p['leastPatchNumber']))
        candidates.append(dict(mpn=p['listed_mpn'],sku=k,case=p['package'],hint=p['canPresaleNumber'],
          trial_AB=count,annual_list_USD=price(x,k,count),per_board=price(x,k,count)/50,status='HOLD'))
    assert candidates[0]['annual_list_USD']==D('1228.6800')
    keep('ten-HOLD.csv',candidates)
    print('Exact four substitutions, dual geometry margins, reset and gate envelopes, adverse controls verified. Supplier and installed limits HOLD.')

if __name__=='__main__':
    if not __debug__ or sys.argv[1:] not in ([],['--write']):raise SystemExit('enable assertions')
    main()
