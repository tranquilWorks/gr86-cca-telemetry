"""Rehash deliberate faults and check actual public decisions in scratch folders."""
import copy
import csv
import json
from inspect_run import digest
from pressure_test import encode


class Trial:
    def __init__(self, folder, run, cli):
        self.folder, self.run, self.cli = folder, run, cli

    def rows(self, key):
        with (self.folder/key).open() as stream:
            return list(csv.DictReader(stream))

    def doc(self, key):
        return json.loads((self.folder/key).read_bytes())

    def __call__(self, label, reason='', changes=None, *, prefix='E99', renew=False, **bounds):
        original = copy.deepcopy(self.run)
        saved = {self.folder/k:(self.folder/k).read_bytes() for k in ('qualification','reviewer')}
        try:
            self.run['measured_bounds'].update(bounds)
            if changes and 'attempts' in changes and 'startup_uart' not in changes:
                from sd_test import capture
                changes=dict(changes,startup_uart=capture(self.run,changes['attempts']))
            for k, value in (changes or {}).items():
                p = self.folder/k
                saved[p] = p.read_bytes()
                if isinstance(value, list):
                    value = encode(value)
                if isinstance(value, dict):
                    value = json.dumps(value)
                p.write_bytes(value if isinstance(value, bytes) else value.encode())
                self.run['artifacts'][k]['sha256'] = digest(p)
            if renew:
                from review_test import reviews
                reviews(self.folder,self.run)
            report=self.cli(not reason, reason or 'MANUAL REVIEW REQUIRED')
            print(prefix, label, 'REJECT' if reason else 'REVIEW', reason or 'manual only',
                  sep=' | ', flush=True)
            return report
        finally:
            for path, raw in saved.items():
                path.write_bytes(raw)
            self.run['measured_bounds'].clear()
            self.run['measured_bounds'].update(original['measured_bounds'])
            self.run['artifacts']=original['artifacts']
            (self.folder/'run.json').write_text(json.dumps(original))
