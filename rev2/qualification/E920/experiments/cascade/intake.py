"""Unfitted purchases comparison only. No supplier-facing calls."""
import csv
from decimal import Decimal as D
from itertools import product
from pathlib import Path
from re import fullmatch

# At removal, C1403 is reused as local REF input bypass, C1402, C1408
# retained on +5V and C1401 on 5V_SOURCE. The old feedback filter goes.
REMOVE='U1401 L1401 C1406 C1407 C1409 R1401 R1402 R1403 R1404 R1406 R1408'.split()
GLOBAL='LM5168PQDDARQ1'
DK='https://www.digikey.com/en/products/detail/texas-instruments/LM5168PQDDARQ1/17884957'
# Distances in mm. AABB fit proxy including pads or body only, as indicated.
# 0603/0805/1210 rectangles are estimates of occupied area, not design rules.
ADD=[
 ('buck','GLOBAL',GLOBAL,1,6.95,5),
 ('linear','C666568','LT3042IDD#TRPBF',1,4.0,3.1),
 ('REF','C2863276','REF3450QDBVRQ1',1,3.8,3.1),
 ('gate','C2873273','TLV4041R5DBVR',1,3.8,3.1),
 ('switch','C2866750','TMUX1511PWR',1,6.9,5.1),
 ('bleed','C659603','ADR5044WARTZ-R7',1,3.8,3.1),
 ('inductor','C360379','CLF6045NIT-101M-D',1,6.5,6.2),
 ('isolate','C181834','STPS2H100AY',1,5.6,3.0),
 ('input','C2167732','CGA4J3X7S2A105K125AE',4,2.95,1.5),
 ('intermediate and output','C1893295','C1210C106J3RACAUTO',4,4.5,2.9),
 ('bypass and SET','C85864','GCM188R71H104KA57D',4,2.3,1.0),
 ('CSET','C161219','GCM188R71E474KA64D',1,2.3,1.0),
 ('top','C4088877','RN73H1JTTD4072A05',1,2.3,1.0),
 ('bottom','C844890','TNPW060310K0BEEA',1,2.3,1.0),
 ('timer','C861245','RT0603BRD0723K7L',1,2.3,1.0),
 ('inject R','C728587','RT0603BRD0726K7L',1,2.3,1.0),
 ('inject A','C2206211','GCM1885C1H242JA16D',1,2.3,1.0),
 ('inject B','C599632','C0603C102J5GACAUTO',1,2.3,1.0),
 ('bootstrap','C599701','C0603C222J5RACAUTO',1,2.3,1.0),
 ('SET','C705736','RT0603BRD071K1L',1,2.3,1.0),
 ('isolation shunt','C705737','RT0603BRD071K21L',1,2.3,1.0),
 ('release divider','C705784','RT0603BRD0756K2L',1,2.3,1.0),
 ('bleed R','C705790','RT0603BRD07619RL',1,2.3,1.0),
 ('limit','C861551','RT0603BRD07750RL',1,2.3,1.0),
 ('bias','C861521','RT0603BRD0768K1L',1,2.3,1.0),
 ('EN hold','C2075328','TNPW060333K2BEEA',1,2.3,1.0),
 ('dump delay','C861153','RT0603BRD07169KL',1,2.3,1.0)]


def index(path,key):
    with path.open(encoding='utf-8',newline='') as f:
        rows=list(csv.DictReader(f))
    idx={r[key]:r for r in rows}
    assert len(rows)==len(idx)
    return idx


def cost(row,n):
    if n==0:return D(0)
    p,=[D(t) for a,b,t in (i.split(':') for i in row['price_USD'].split('|'))
        if int(a)<=n and (int(b)==-1 or int(b)>=n)]
    assert p>0
    return n*p


def qty(net,row,hist,pool,stress):
    if not net:return 0
    if not stress:return pool*net
    loss=max(int(row['lossNumber']),int(hist.get('historical_loss_each') or 0))
    floor=max(int(row['leastPatchNumber']),int(hist.get('historical_setup_floor') or 0))
    return max(int(row['preMinPurchaseNum']),int(hist.get('historical_moq') or 0),
               pool*max(net+loss,floor))


def parts(path):
    # 5165 uses the same switching and source planes in this hypothetical.
    # Its output has no C1404/1405, and two 10 uF ceramics replace the pair.
    if path=='5168':return REMOVE,ADD
    if path=='5168 less C1405':return REMOVE+['C1405'],ADD
    replacements={
      'buck':('C2071207','LM5165QDRCTQ1',1,3.4,3.1),
      'inductor':('C360381','CLF6045NIT-221M-D',1,6.5,6.2),
      'intermediate and output':('C1893295','C1210C106J3RACAUTO',5,4.5,2.9),
      'timer':('C861558','RT0603BRD0778K7L',1,2.3,1.0),
      'top':('C861392','RT0603BRD0740KL',1,2.3,1.0),
      'limit':('C2079052','TNPW06031K15BEEA',1,2.3,1.0),
      'inject R':('C469656','RT0603BRD0722KL',1,2.3,1.0),
      'inject A':('C343870','GCM1885C1H472JA16D',1,2.3,1.0),
    }
    return REMOVE+['C1404','C1405'],[(role,*replacements.get(role,x)) for role,*x in ADD if role!='bootstrap']+[
      ('soft start','C2172980','C1206C333J5GACAUTO',1,4.5,1.85)]


def edges(root,path):
    remove,adds=parts(path)
    j=root/'factory'
    old=index(j/'public-20261226-HOLD.csv','code')
    current=index(j/'intake-20261226-HOLD.csv','public_lookup')
    lots=index(j/'lots-HOLD.csv','mpn')
    snap=index(Path(__file__).with_name('public-HOLD.csv'),'code')
    for code,row in snap.items():
        assert code in row['source'] and row['source']=='https://jlcpcb.com/partdetail/'+code
        assert row['status']=='HOLD' and row['observed_UTC']=='2026-12-26'
        assert fullmatch('[0-9a-f]{64}',row['page_sha256'])
        if code in old:assert old[code]==row
    pub={**snap,**old}
    refs={r:k for k,v in current.items() for r in v['refs'].split()}
    assert len({refs[q] for q in remove})==len(remove)-(path=='5165')
    assert snap['C161225']['isBuyComponent']=='0'
    for test,pool,stress in product(('study','generic MLCC pressure'),(1,2),(False,True)):
        schedule=[]
        for code in sorted({refs[r] for r in remove}):
            discarded=[r for r in remove if refs[r]==code]
            schedule.append(('remove '+' '.join(discarded),code,pub[code]['listed_mpn'],-len(discarded),0,0))
        for role,code,name,n,w,h in adds:
            if test!='study' and code=='C1893295':code,name='C138687','CL32B106KBJNNNE'
            schedule.append((role,code,name,n,w,h))
        assert len({m[1] for m in schedule})==len(schedule)
        for role,code,name,n,w,h in schedule:
            trace='JLC public'
            spot=0
            note=''
            if code=='GLOBAL':
                # Exporter hint only. Intake, repack and attrition still open.
                trace='DigiKey public only'
                net0,q0,usd0=0,0,D(0)
                net=q=25*pool
                usd=q*D('3.25280')
                hint=586
                note='296-LM5168PQDDARQ1CT-ND. No JLC mapping. No loss credit.'
                url=DK
            else:
                r=pub[code]
                assert r['listed_mpn']==name and r['isBuyComponent']=='1' and r['process']=='smtWeld'
                hist=lots[name] if code in current else {}
                net0=int(hist.get('A_net',0))
                net=net0+n*25
                assert net>=0
                q0,q=[qty(i,r,hist,pool,stress) for i in (net0,net)]
                usd0,usd=cost(r,q0),cost(r,q)
                if hist:
                    p=current[code]
                    label=('USD_at_trial','USD_at_pool') if stress else ('USD_at_net','USD_at_annual_net')
                    assert usd0==D(p[label[pool-1]]),(code,usd0,p[label[pool-1]])
                    note=p['issue']
                hint=int(r['canPresaleNumber'])
                url=r['source']
                if stress and hint<q:spot=1
            yield dict(path=path,option=test,lots=pool,basis='intake' if stress else 'net',
                role=role,identity=name,method=trace,code=code,change_per_pcb=n,
                old_net=net0*pool,net=net*pool if code!='GLOBAL' else q,old_basis=q0,new_basis=q,
                public_hint=hint,spot_minus_basis=hint-q,under_hint=spot,
                before_USD=usd0,after_USD=usd,change_USD=usd-usd0,
                area_proxy_mm2=(w+.50)*(h+.50)*n if n>0 else '',
                issue=note,url=url,disposition='HOLD')


def totals(lines,path):
    remove,adds=parts(path)
    for test,pool,short in product(('study','generic MLCC pressure'),(1,2),('net','intake')):
        sel=[r for r in lines if (r['option'],r['lots'],r['basis'])==(test,pool,short)]
        inc=[r for r in sel if r['change_per_pcb']>0]
        added=sum(r['change_USD'] for r in inc)
        credit=-sum(r['change_USD'] for r in sel if r not in inc)
        limited=[r['code'] for r in inc if r['spot_minus_basis']<0]
        assert ('C4088877' in limited)==path.startswith('5168') and len(inc)==len(adds)
        yield dict(path=path,option=test,lots=pool,basis=short,total_boards=pool*25,
          additions=sum(r['change_per_pcb'] for r in inc),removed=len(remove),
          total_delta=sum(r['change_per_pcb'] for r in sel),
          line_add_USD=added,release_credit_USD=credit,cost_delta_USD=added-credit,
          delta_per_PCB_USD=(added-credit)/(25*pool),
          two_lot_equiv_USD=(added-credit)*2/pool,
          open_global=int(path.startswith('5168')),added_lines_short_even_before_approval=len(limited),
          short_codes=' '.join(limited),disposition='HOLD')


def fit(layout,raw,places,path):
    remove,adds=parts(path)
    xy,boxes,zones=layout.geometry(raw,places)
    costs={**boxes,**zones}
    nadd=sum((a+.5)*(b+.5)*n for _,_,_,n,a,b in adds)
    for removed in (remove[:2],remove):
        limits={k:x for k,x in costs.items() if k not in removed}
        released=sum((c-a)*(d-b) for k,(a,b,c,d) in boxes.items() if k in removed)
        for ui,li,turnu,turnl in product((0,1),(6,),(0,1),(0,1)):
            def score(i,anchor,turn):
                sizes=adds[i][-2:]
                x,y=xy[anchor]
                options=[]
                for a,b in product(range(-6,7),repeat=2):
                    env=layout.envelope((x+.25*a,y+.25*b),*sizes,turn)
                    cost={k:layout.clearance(env,v) for k,v in limits.items()}
                    if a==b==0:
                        current=env
                        at=[k for k in cost if cost[k]<-1e-8]
                    if min(cost.values())>=-1e-8:options.append(env)
                return current,at,options
            u,bu,up=score(ui,'U1401',turnu)
            l,bl,lp=score(li,'L1401',turnl)
            pairs=sum(layout.clearance(a,b)>=-1.e-8 for a,b in product(up,lp))
            yield dict(path=path,cleared=' '.join(removed),at_converter=adds[ui][2],at_L=adds[li][2],
                Uturn=turnu,Lturn=turnl,clashes_U=' '.join(sorted(bu)),clashes_L=' '.join(sorted(bl)),
                pair_clearance_center_mm=layout.clearance(u,l),grid_mm=.25,span_mm=1.50,
                probes_each=169,free_U=len(up),free_L=len(lp),pairs=pairs,
                front_reclaimed_proxy_mm2=released,all_new_proxy_mm2=nadd,
                group_area_deficit_mm2=nadd-released,status='HOLD')
