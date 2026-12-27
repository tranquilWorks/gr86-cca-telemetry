"""Synthetic one-start challenges only. No supplier or allocation evidence."""
from copy import deepcopy
from datetime import date
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase,main
import json

from validate import (Q,template,validate,unique,index,amounts,intake)
from pilot import breaks,best,demand,trial

DAY=date(2026,12,27)


def control(model,folder):
    obj=deepcopy(model)
    data=b'SYNTHETIC TEST ONLY'
    fingerprint=sha256(data).hexdigest()
    (folder/fingerprint).write_bytes(data)
    obj.update(verified='2026-12-27',expiry='2027-01-15',purchase='2027-01-15',build='2027-02-10',
               quote_sha256=fingerprint,overlay_sha256=fingerprint,owner_offer_sha256=fingerprint,
               owner_quantity=str(obj['boards']))
    obj['supplier_acceptance']=dict.fromkeys(obj['supplier_acceptance'],'CONFIRMED')
    obj['USD']=dict.fromkeys(obj['USD'],'1')
    obj['total_USD']=str(len(obj['items'])+len(obj['USD']))
    for i,x in enumerate(obj['items']):
        n=intake.round_pack(x['fitted'],1,2,3,4)
        x['exceptions']=dict.fromkeys(x['exceptions'],'CONFIRMED')
        x.update(route='JLC_PREORDER',sku=x['search_code'],supplier_package='TEST',
                 verified='2026-12-26',expiry=obj['expiry'],orderable=str(n),MOQ='3',pack='4',
                 setup_min='2',loss='1',quantity=str(n),allocation='test-14-'+str(i),
                 date_code='test',lot='test',usable_through=obj['build'],intake_id='test',
                 OEM_exact='CONFIRMED',in_production='CONFIRMED',process_accepted='CONFIRMED',
                 extended_USD='1',evidence_sha256=fingerprint)
    d=index(Q/'datums-HOLD.csv')
    for x in obj['overlay']:
        r=d[x['ref']]
        x.update(side=r['face'],x_mm=r['envelope_center_x_mm'],y_mm=r['envelope_center_y_mm'],
                 mapped_degrees=str(int(float(r['native_angle_deg']))+360),
                 pad_x_mm=r['pad_x_mm'],pad_y_mm=r['pad_y_mm'],accepted='CONFIRMED')
    return obj


class Intake(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)
        self.plan=template(2)
        self.x=control(self.plan,self.folder)

    def check(self,obj):
        return validate(obj,self.folder,DAY,self.plan)

    def test_coverage(self):
        for n in (2,5,25):
            self.plan=template(n)
            x=control(self.plan,self.folder)
            x['items'][0].update(route='JLC_GLOBAL',sku='Synthetic-SKU-0')
            x['items'].reverse()
            x['overlay'].reverse()
            self.assertEqual(validate(x,self.folder,DAY,self.plan),amounts(x['total_USD']))
        with self.assertRaises(ValueError):
            template(True)

    def test_headers(self):
        with self.assertRaises(ValueError):
            json.loads('{"expiry":"2028","expiry":"1999"}',object_pairs_hook=unique)
        for field,value in dict(boards=5,currency='EUR',native_sha256='0'*64,
                           package_sha256='1'*64,request_sha256='2'*64,verified='2027-01-16',purchase='2027-01-16',
                           expiry='2026-12-26',build='2026-12-28',owner_quantity='1',
                           customer_solder='U401 and C407',total_USD='0',quote_sha256='0'*64).items():
            with self.subTest(field=field),self.assertRaises(ValueError):
                self.check(self.x|{field:value})
        for bad in ('','NaN','-1','00','1e6','0.0000001','1,000','１２'):
            with self.assertRaises(ValueError):
                amounts(bad)
        self.x['USD']['freight']=''
        with self.assertRaises(ValueError):
            self.check(self.x)
        for key in ('items','overlay'):
            x=control(self.plan,self.folder)
            x[key][-1]=x[key][0]
            with self.assertRaises(ValueError):
                self.check(x)

    def test_substitution_and_allocations(self):
        x=self.x
        orig=x['items'][0]
        for k,v in dict(allocation='ＴＥＳＴ 014／００１',route='OWNER',mpn='other',
                    manufacturer='unknown',OEM_exact='',quantity='1',orderable='0',MOQ='9999',
                    loss='500',setup_min='11111',pack='0',extended_USD='0',intake_id='TBD',
                    sku=x['items'][1]['sku'],process_accepted='',usable_through='2027-01-31',
                    expiry='2027-01-14',in_production='').items():
            with self.subTest(k=k),self.assertRaises(ValueError):
                x['items'][0]=orig|{k:v}
                self.check(x)
        x['items'][0]=orig|dict(route='JLC_GLOBAL',sku=x['items'][1]['search_code'].lower())
        with self.assertRaises(ValueError):
            self.check(x)
        x['items'][0]=orig
        x['supplier_acceptance']['C407_install_and_ship']=''
        with self.assertRaises(ValueError):
            self.check(x)

    def test_specific_decisions(self):
        expected={'L121':'buy_status_resolved','C1404 C1405':'OEM_trace',
                  'C177':'automated_SMT','D101':'automated_SMT','F1101':'automated_SMT'}
        affected={x['refs']:x for x in self.x['items'] if x['exceptions']}
        self.assertEqual(set(affected),set(expected))
        for ref,k in expected.items():
            row=affected[ref]
            self.assertEqual(row['exceptions'],{k:'CONFIRMED'})
            for miss in ({k:''},{},{'other':'CONFIRMED'}):
                row['exceptions']=miss
                with self.subTest(ref=ref),self.assertRaisesRegex(ValueError,'factory exception'):
                    self.check(self.x)
            row['exceptions']={k:'CONFIRMED'}
        self.check(self.x)

    def test_machine(self):
        line=next(x for x in self.x['overlay'] if x['ref']=='F1101')
        for k,v in dict(side='B',y_mm='35.500',mapped_degrees='270',pad_x_mm='0',accepted='').items():
            old=line[k]
            with self.subTest(k=k),self.assertRaises(ValueError):
                line[k]=v
                self.check(self.x)
            line[k]=old

    def test_receipts(self):
        file=self.folder/self.x['quote_sha256']
        moved=file.rename(file.with_suffix('.moved'))
        file.symlink_to(moved)
        with self.assertRaises(ValueError):
            self.check(self.x)
        file.unlink()
        file.write_bytes(b'altered')
        with self.assertRaises(ValueError):
            self.check(self.x)

    def test_breaks_and_direct(self):
        p=dict(lossNumber='4',leastPatchNumber='2',preMinPurchaseNum='30',reel='5000',
               price_USD='1:9:2|10:29:1|30:-1:0.9',isBuyComponent='1',canPresaleNumber='9',library='expand')
        r=dict(per_start='1',historical_loss_each='5',historical_setup_floor='4',historical_moq='')
        c=demand(r,p,1,2)
        self.assertEqual((c['required'],c['preorder']),(7,30))
        self.assertEqual(best(breaks(p),7)[2],10)
        self.assertEqual(trial(r,p,c)['trial_units'],7)
        for k,v in (('isBuyComponent','0'),('library','base'),('canPresaleNumber','6')):
            self.assertEqual(trial(r,p|{k:v},c)['trial_units'],30)
        self.assertEqual(demand(r,p,2,25,True)['required'],62)
        for v in ('2:-1:1','1:2:1|4:-1:1','1:3:1|3:-1:1','1:-1:0','1:-1:NaN'):
            with self.assertRaises(ValueError):
                breaks(p|{'price_USD':v})


if __name__=='__main__':
    main()
