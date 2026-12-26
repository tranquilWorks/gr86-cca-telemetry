"""Exercise the runner against synthetic receipts without claiming any hardware pass."""
from contextlib import redirect_stdout
import hashlib
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import cycle as c


class Audit(unittest.TestCase):
    def setUp(self):
        td=tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.base=Path(td.name).resolve()
        self.source=self.base/'evidence.csv'
        self.source.write_text('synthetic fixture\n')
        self.path=self.base/'record.json'
        self.record=dict(gate='market',head='fixture',cases=3,adverse=2,status='PASS',
                         margin=2,unit='cases',challenge='missing identity',finding='test',next='stop',
                         evidence={'evidence.csv':hashlib.sha256(self.source.read_bytes()).hexdigest()})

    def read(self,**updates):
        self.path.write_text(json.dumps(dict(self.record,**updates)))
        return c.receipt(self.path,'market','fixture',self.base)

    def test_reject(self):
        for k,v in [('gate','other'),('head','old'),('status','WAIVED'),('adverse',0),
                    ('cases',True),('challenge',''),('margin',float('nan')),('margin',-0.1),
                    ('evidence',{}),('evidence',{'evidence.csv':'outdated'}),('evidence',{'../other':'x'})]:
            with self.subTest(k=k), self.assertRaises(ValueError):
                self.read(**{k:v})
        self.assertEqual(self.read(status='BLOCKED')['status'],'BLOCKED')

    def test_tracked(self):
        subprocess.run(['git','init','-q'],cwd=self.base,check=True)
        with self.assertRaises(subprocess.CalledProcessError):
            with patch.object(c,'git',side_effect=subprocess.CalledProcessError(1,'git')):
                self.read()
        subprocess.run(['git','add','evidence.csv'],cwd=self.base,check=True)
        self.assertEqual(self.read()['cases'],3)
        self.source.write_text('changed')
        with self.assertRaises(ValueError):
            self.read()

    def simulate(self,name,*extra,**changes):
        out=self.base/name
        def fake(mode,gate,*args):
            return dict(self.record,gate=gate,**changes)
        with patch.object(c,'protect'), patch.object(c,'clean',return_value='fixture'), \
             patch.object(c,'run_gate',side_effect=fake),patch.object(c,'OLD',self.base), \
             patch.object(c,'ROOT',self.base/'repo'), redirect_stdout(StringIO()), \
             patch.object(sys,'argv',['cycle','audit','--out',str(out),*extra]):
            status=c.main()
        doc=json.loads((out/'summary.json').read_text())
        self.assertEqual(doc['release'],'HOLD')
        return status,doc

    def test_scope(self):
        (self.base/'repo').mkdir()
        (self.base/'repo/AGENTS.md').touch()
        self.assertFalse(self.simulate('part','--only','cost')[1]['complete'])
        self.assertEqual(self.simulate('hold',status='BLOCKED')[0],2)
        self.assertTrue(self.simulate('first')[1]['complete'])
        flags=('--previous',str(self.base/'first'))
        self.assertTrue(self.simulate('repeat',*flags)[1]['repeat'])
        self.assertEqual(self.simulate('drift',*flags,margin=0)[0],2)
        with self.assertRaises(ValueError):
            self.simulate('bad','--previous',str(self.base/'part'))


if __name__=='__main__':
    unittest.main()
