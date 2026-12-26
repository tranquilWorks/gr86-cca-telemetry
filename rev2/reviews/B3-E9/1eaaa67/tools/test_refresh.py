"""No network. Test public-only capture with the issued E920 parser."""
from pathlib import Path
import json
import tempfile
import unittest
from unittest.mock import patch
import jlc_refresh as j


def html(code):
    a=dict(componentCode=code,componentModelEn='TEST-001',componentBrandEn='TEST',
           assemblyMode='smtWeld',componentSpecificationEn='SOT',componentLibraryType='expand',
           isBuyComponent=1,noBuyReason='',preMinPurchaseNum=1,canPresaleNumber=100,
           leastPatchNumber=1,lossNumber=1,encapsulationNumber=1000,initialPrice=.2,
           componentProductType='x',needAuditFlag=False,fixtureFlag=False,xrayFlag=False,
           moistureSensitivityLevelEn='MSL 1')
    b=dict(componentCode=code,productPrice=.2,startNumber=1,endNumber=-1)
    record=json.dumps(a,separators=(',',':'))+'\n'+json.dumps(b,separators=(',',':'))
    return ('<title>TEST-001 | TEST | JLCPCB</title><script>"priceCurrency":"USD"</script>'
            '<script>self.__next_f.push('+json.dumps([1,record],separators=(',',':'))+')</script>').encode()


class Capture(unittest.TestCase):
    def test_mixed(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            page=root/'short-C123.html'
            page.write_bytes(html('C123'))
            plan=root/'in.csv'
            plan.write_text('refs,mpn,public_lookup\nR1,TEST-001,C123\nR2,OTHER,C124\nR3,NOCODE,\n')
            out=root/'out'
            with patch.object(j,'fetch',side_effect=AssertionError):
                status=j.main(['--pages',td,'--observed','2025-01-01','--out',str(out),'--intake',str(plan)])
            self.assertEqual(status,2)
            data=j.frozen.read(out/'public.csv')
            self.assertEqual(len(data),1)
            self.assertEqual(data[0]['observed_UTC'],'2025-01-01')
            self.assertEqual(data[0]['price_USD'],'1:-1:0.2')
            self.assertEqual([r['state'] for r in j.frozen.read(out/'coverage.csv')],['PUBLIC_ONLY','UNKNOWN','UNKNOWN'])

    def test_stop(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            plan=root/'in.csv'
            plan.write_text('refs,mpn,public_lookup\nR1,TEST-001,C123\nR2,OTHER,C124\n')
            with patch.object(j,'fetch',side_effect=j.HTTPError('https://jlcpcb.com',429,'test',{},None)) as f:
                status=j.main(['--live','--out',str(root/'out'),'--intake',str(plan)])
            self.assertEqual(status,2)
            self.assertEqual(f.call_count,1)
            self.assertFalse((root/'out/public.csv').exists())


if __name__=='__main__':
    unittest.main()
