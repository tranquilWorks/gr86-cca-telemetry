"""Bind the public fallback search to the actual fitted lines.
Exact lookup leads only, no claim of JLC intake or counter equivalence.
"""
from urllib.parse import urlsplit,unquote
from collections import Counter
from decimal import Decimal as D
import re
import sys

from pilot import CAPTURE,O,F,index,read,require,save


def token(s):
    return re.sub(r'[^a-zA-Z0-9]','',s.upper())


def check(lead):
    p=urlsplit(lead['source'])
    m,k,channel=(lead[x] for x in ('mpn','key','channel'))
    require(lead['checked_UTC']=='2026-12-27' and lead['status']=='HOLD','leg state')
    if channel=='MPN':
        require(not k and not lead['source'],'unverified key')
        return
    require(p.scheme=='https' and p.netloc==p.hostname and not p.fragment,'host')
    parts=unquote(p.path).split('/')
    if channel=='DigiKey':
        require(p.netloc=='www.digikey.com' and re.fullmatch('[0-9]+',parts[-1])
                and token(parts[-2])==token(m) and k.endswith('-ND') and not p.query,'DigiKey match')
    elif channel=='Mouser':
        require(re.fullmatch(r'[a-z]+\.mouser\.(?:com|co\.uk|sg|[a-z]{2})',p.netloc)
                and 'ProductDetail' in parts and parts[-1]==m and re.match('[0-9]+-',k)
                and re.fullmatch(r'qs=[a-zA-Z0-9%+/=]+',p.query),'Mouser match')
    elif channel=='Farnell':
        require(p.netloc.endswith('.farnell.com') and m.lower() in parts
                and parts[-2:]==['dp',k] and k.isdecimal() and not p.query,'Farnell match')
    else:
        raise ValueError('unrecognized lead')


def impact(r):
    # Public presale only. A-first allocation for the two starts after
    # withholding one annual storage debit. No part crosses between pilots.
    available=int(r['public_hint']) if r['buy']=='1' else 0
    use=len(r['refs'].split())
    loss,floor,reserve=map(int,(r['loss_per_start'],r['min_per_start'],r['reserve']))
    require(int(r['net_per_start'])==25*use and use>0,'wrong use')
    full=max(floor,25*use+loss)
    require(int(r['required'])==2*full+reserve,'annual demand')
    def missing(n,balance):
        fit=0 if balance<floor else max(0,min(n,(balance-loss)//use))
        # Independently find the largest whole-board prefix the counter could cover.
        best=max([0]+[k for k in range(1,n+1) if max(floor,k*use+loss)<=balance])
        require(fit==best,'partial setup')
        return n-fit
    return dict(pilot2_boards_short=missing(2,available),pilot5_boards_short=missing(5,available),
                single25_boards_short=missing(25,available),
                stored_A_boards_short=missing(25,available-reserve),
                stored_B_boards_short=missing(25,available-reserve-full),
                supplier_days='',arrival_date='')


def build(write=False):
    leads=index(O/'keys-HOLD.csv','mpn')
    plans={key:index(O/(key+'-HOLD.csv'),'mpn') for key in ('pilot2','pilot5','lot25','pooled','stored')}
    reserve=plans['stored']
    old=index(F/'routes-HOLD.csv','mpn')
    page=index(CAPTURE,'code')
    demand={m for m,x in reserve.items() if int(x['short_of_preorder']) or x['buy']!='1' or
            'UNCONFIRMED' in x['identity_process'] or 'PLATING' in x['identity_process']}
    require(demand==leads.keys(),'incomplete shortage recheck')
    rows=[]
    signatures=set()
    stats=Counter()
    for m,lead in leads.items():
        check(lead)
        if lead['key']:
            sig=lead['channel'],token(lead['key'])
            require(sig not in signatures,'reused distributor SKU')
            signatures.add(sig)
        r=reserve[m]
        p=page[r['code']]
        h=old[m]
        flags=r['identity_process'].split('|')
        state='obtain missing balance'
        if not int(r['short_of_setup']):
            state='confirm direct MOQ' if int(r['short_of_preorder']) else 'recheck identity'
        if 'AUTOMATED_SMT_UNCONFIRMED' in flags:
            state='factory machine exception'
        if 'PLATING' in r['identity_process']:
            state='prove exact plating'
        if 'OEM_TRACE_MISSING' in flags:
            state='authorize actual maker'
        if 'CAD_CODE_UNCONFIRMED' in flags:
            state='approve candidate code'
        if r['refs']=='C407':
            state='factory insertion and shipping'
        if r['buy']=='0':
            state='resolve disabled buy'
        goal={}
        for tag,table in plans.items():
            x=table[m]
            goal[tag+'_need']=x['required']
            goal[tag+'_spare']=int(x['public_hint'])-int(x['required'])
            if int(x['short_of_setup']) and lead['key']:
                stats[tag]+=1
        # A Global offer is independent. Do not subtract a public hint, apply
        # its price, or add a preorder MOQ to the new requirement.
        old_price=h['global_historical_USD']
        old_drift=''
        if old_price and h['global_quoted_units']==r['preorder']:
            old_drift=D(old_price)-D(r['preorder_USD'])
        rows.append(dict(mpn=m,refs=r['refs'],maker=h['maker'],code=r['code'],action=state,
                         public_hint=r['public_hint'],buy_enabled=r['buy'],**goal,**impact(r),
                         preorder_if_stored=r['preorder'],channel=lead['channel'],SKU_lead=lead['key'],
                         public_evidence=lead['source'] or p['source'],note=lead['note'],
                         historical_1217_SKU=h['global_20261217_sku'],historical_days=h['global_days'],
                         historical_units=h['global_quoted_units'],historical_USD=old_price,
                         historical_same_quantity_delta_USD=old_drift,actual_quote='',status='HOLD'))
    rows.sort(key=lambda x:(x['buy_enabled']!='0',x['action'] in ('recheck identity','confirm direct MOQ'),
                            x['pilot2_spare']>=0, bool(x['SKU_lead']),-D(reserve[x['mpn']]['trial_USD']),x['mpn']))
    for m,x in reserve.items():
        y=impact(x)
        require(m in leads or not any(y.values()),'unreported shortage')
        if m in leads:
            require(int(x['short_of_setup'])>0 or x['buy']=='0' or not any(y.values()),'inconsistent gate')
    save('exceptions-HOLD.csv',rows,write)
    print(len(rows),'MPNs needing review,',len(signatures),'distributor keys')
    print('Short rows with distributor keys',dict(stats))


if __name__=='__main__':
    require(sys.argv[1:] in ([],['--write']),'usage')
    build(sys.argv[1:]==['--write'])
