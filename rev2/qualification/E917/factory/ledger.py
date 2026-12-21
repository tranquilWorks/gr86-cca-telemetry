"""Reconcile native fit and exact-part demand. Offline only, no accepted orders."""
import csv,io,json,sys
from collections import Counter,defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET

F=Path(__file__).resolve().parent
E=F.parent
def read(path):
    with path.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def save(name,rows):
    buf=io.StringIO()
    w=csv.DictWriter(buf,rows[0],lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    b=buf.getvalue().encode()
    if sys.argv[1:]==['--write']:(F/name).write_bytes(b)
    else:assert (F/name).read_bytes()==b,name
def validate(parts,xml):
    comps={c.get('ref'):c for c in xml.findall('components/comp')}
    assert set(comps)==set(parts)
    groups=defaultdict(list)
    counts=Counter()
    identity={}
    codes={}
    for ref,c in sorted(comps.items()):
        p=parts[ref]
        tags={f.get('name')for f in c.findall('property')}
        fields={f.get('name'):f.text or '' for f in c.findall('fields/field')}
        assert c.findtext('footprint')==p['Footprint'] and c.findtext('value')==p['Value']
        assert all(fields.get(k,'')==p.get(k,'') for k in ['Assembly','SupplierMPN','MPN','Manufacturer','LCSC'])
        assert p['Reference']==ref and p['dnp']==('dnp'in tags)
        a=p.get('Assembly')
        if p['dnp'] or 'exclude_from_bom' in tags:
            assert a not in ['FACTORY_SMT','FACTORY_THT','OWNER']
            continue
        counts[a]+=1
        if a=='OWNER':
            assert (ref,p['MPN'])==('U401','PA1616D')
            continue
        assert a in ('FACTORY_SMT','FACTORY_THT')
        m=p['MPN']
        assert m==p['SupplierMPN'] and m==m.strip() and m and p['Manufacturer'].strip(),ref
        key=(p['Manufacturer'],p['LCSC'],a)
        assert identity.setdefault(m,key)==key,m
        if key[1]:assert codes.setdefault(key[1],m)==m,key
        groups[m].append(ref)
    assert counts==dict(FACTORY_SMT=366,FACTORY_THT=10,OWNER=1),counts
    return groups
def refresh():
    xml=ET.parse(E/'checks/native.xml')
    parts=json.loads((E/'parts.json').read_bytes())
    rows=read(E.with_name('E914')/'sourcing/preferred-lots-HOLD.csv')
    old={r['mpn']:r for r in rows}
    assert len(old)==len(rows)==162
    groups=validate(parts,xml)
    assert len(groups)==162
    assert len(set(groups)-set(old))==len(set(old)-set(groups))==14
    assert not {'LM5164DDAR','LM4030AMF-4.096/NOPB','FMR0H104ZF','RNCF0603TKW4K70'}&groups.keys()
    notes={
      'R155':'Keep Y grade 738-RNCF0603TKY4K70CT-ND via JLC Global. W grade is a different MPN.',
      'C407':'C2620686 catalog lead only. Confirm exact part, waveforms, insertion after both reflows, restraint and transport.',
      'U121':'Confirm Q1 RNP suffix, orientation, EP and filled capped vias. No purchase before loop and service closure.',
      'L121':'Check Global intake, hot differential inductance and delayed fault current. No inherited allocation.',
      'U405':'Check DBV and hot reverse current. Account for empty-store charge and switched-feed transients.',
      'D101':'Top SMT despite catalog process. Confirm band, X-ray, drop, pulse duty and lot screening.',
      'J1201':'Exact GF-A. Require factory shell solder as well as 16 SMT contacts. Gauge, mate and inspect.',
      'R1205':'Refresh both setups including observed 16-piece attrition per lot and pack multiple.',
      'C127':'Keep C3833292 at C127 and C128. Confirm effective pair and preorder. No replacement based on public stock.',
      'C206':'Verify time-dependent hot leakage, charge timing, reverse isolation and cycle life.',
      'C162':'Check actual hot ESR, leakage, inrush and discharge.',
      'C131':'Preserve C131, C136 and C507. Validate measured ESR at frequency and temperature.',
      'R158':'Pool only the same exact part with R165. Verify both pulse profiles separately.'}
    priority={parts[r]['MPN']:(i,n)for i,(r,n)in enumerate(notes.items(),1)}
    output=[]
    changes=[]
    for m in sorted(set(old)|set(groups)):
        hist=old.get(m,{})
        refs=groups.get(m,[])
        prev=sorted(hist.get('refs','').split())
        if prev!=refs:
            changes.append(dict(mpn=m,change='retired' if not refs else 'new' if not prev else 'usage',
              old_refs=' '.join(prev),candidate_refs=' '.join(refs),removed=' '.join(sorted(set(prev)-set(refs))),
              added=' '.join(sorted(set(refs)-set(prev))),A_delta=25*(len(refs)-len(prev)),
              B_delta=25*(len(refs)-len(prev)),status='HOLD'))
        if not refs:continue
        p=parts[refs[0]]
        assert not hist or p['LCSC']==hist['code'],m
        per=len(refs)
        lot=25*per
        stock=hist.get('stock','')
        def subtract(n):return int(stock)-n if stock else ''
        loss=hist.get('loss_each','')
        setup=hist.get('assembly_min_each','')
        moq=hist.get('observed_moq','')
        used=max(lot+int(loss or 0),int(setup or 0))
        lower=max(used,int(moq or 0))
        pooled=max(2*used,int(moq or 0))
        if refs==prev:
            assert (lower,pooled)==(int(hist['A_min_before_pack']),int(hist['pool_min_before_pack'])),m
        if m in priority:rank,action=priority[m]
        elif not hist:rank,action=20,'New line. Confirm exact suffix, package, grade, lifecycle and JLC intake on both dates.'
        elif not stock or int(stock)<pooled:rank,action=30,'Refresh stock and secure both setups via exact JLC intake.'
        elif refs!=prev:rank,action=40,'Requote changed shared demand and both setup losses.'
        else:rank,action=50,'Refresh availability and quote both builds.'
        output.append(dict(rank=rank,refs=' '.join(refs),mpn=m,maker=p['Manufacturer'],assembly=p['Assembly'],
          catalog_lead=p['LCSC'],route_lead=hist.get('previous_route','check-library' if p['LCSC'] else 'global'),
          source=p.get('Datasheet',''),observation_date=hist.get('observed',''),historical_stock=stock,
          per_start=per,A_net=lot,B_net=lot,pool_net=2*lot,historical_loss_each=loss,historical_setup_floor=setup,
          historical_moq=moq,A_floor=lower,B_floor=lower,pool_floor=pooled,
          old_stock_minus_A_floor=subtract(lower),old_stock_minus_pool_floor=subtract(pooled),
          next_check=action,current_stock='',lifecycle='',approved_intake='',assembly_approved='',loss_A='',loss_B='',
          pack_multiple='',new_moq='',buy_A='',buy_B='',buy_pool='',allocation_A='',allocation_B='',
          date_code='',shelf_life='',reserve_month_6='',expiry='',landed_A_USD='',landed_B_USD='',status='HOLD'))
    output.sort(key=lambda r:(r['rank'],r['mpn']))
    save('lots-HOLD.csv',output)
    save('parts-delta-HOLD.csv',changes)
    assert sum(r['pool_net'] for r in output)==18800
    assert sum(r['A_delta'] for r in changes)==250
    print('Exact lines',len(output),'changes',dict(Counter(x['change']for x in changes)),
      'no ID',sum(not r['catalog_lead'] for r in output),'stock unknown',sum(not r['historical_stock']for r in output))
    print('Historical floors A/B/pool',*[sum(r[k] for r in output)for k in ('A_floor','B_floor','pool_floor')],
      'dated stock below A/pool',*[sum(r[k]!='' and r[k]<0 for r in output)for k in ('old_stock_minus_A_floor','old_stock_minus_pool_floor')])
    print('366 SMT + 10 factory manual + PA1616D. Two builds on HOLD.')
    # Reject substitution, lost connector zero, assembly drift and DNP loading against the native witness.
    for ref,k,v in [('R155','MPN','RNCF0603TKW4K70'),('F1','MPN','430451202'),('C407','Assembly','OWNER'),
                    ('C203','dnp',False),('U121','LCSC','C477928'),('R123','SupplierMPN','TNPU060310K0AZEN00 ')]:
        bad={**parts,ref:{**parts[ref],k:v}}
        try:validate(bad,xml)
        except AssertionError:continue
        raise AssertionError((ref,k,'unexpected acceptance'))
    print('Six population mutations refused.')
if __name__=='__main__':
    if not __debug__ or sys.argv[1:] not in ([],['--write']):raise SystemExit('Run unoptimized with optional --write')
    refresh()
