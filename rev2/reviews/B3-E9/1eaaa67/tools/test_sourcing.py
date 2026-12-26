"""Integration of the frozen 217-line BOM with an unavailable public service."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import sourcing as s


class Offline(unittest.TestCase):
    def test_no_fallback(self):
        with TemporaryDirectory() as td, redirect_stdout(StringIO()) as stdout:
            base=Path(td)/'base'
            live=Path(td)/'live'
            self.assertEqual(s.run(['--baseline','--out',str(base)]),0)
            with patch.object(s.jlc_refresh,'fetch',side_effect=s.jlc_refresh.HTTPError('x',403,'stop',{},None)) as get:
                self.assertEqual(s.run(['--live','--previous',str(base),'--out',str(live)]),2)
                self.assertEqual(get.call_count,1)
            info=json.loads((live/'results/summary.json').read_text())
            self.assertEqual(info['public_issues']['NO_CAPTURE'],217)
            self.assertIn('Public change per board unknown/unknown',stdout.getvalue())
            self.assertTrue((live/'results/queue.csv').is_file())


if __name__=='__main__':
    unittest.main()
