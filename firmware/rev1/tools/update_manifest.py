"""Refresh or check the reproducible Rev1 source inventory and board options."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from build_source_id import ROOT, digest

HERE=ROOT/'firmware/rev1'
OUTPUT=HERE/'SOURCE_MANIFEST.json'


def render():
    recipe=(HERE/'build.sh').read_text()
    target=re.search(r"^fqbn='([^']+)'$",recipe,re.MULTILINE).group(1)
    files=sorted([*filter(Path.is_file,(HERE/'cca_telemetry').rglob('*')),HERE/'build.sh',HERE/'tools/build_source_id.py'])
    manifest={'target':'Integrated Rev1 development image','command':['firmware/rev1/build.sh'],
              'fqbn':target,'arduino_cli':'1.3.1','esp32_arduino':'3.3.6','NimBLE_Arduino':'2.3.6',
              'input_sha256':digest(),'source_files':{p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in files}}
    return json.dumps(manifest,indent=2)+'\n'


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    args=parser.parse_args()
    content=render()
    if args.write:
        OUTPUT.write_text(content)
    elif OUTPUT.read_text()!=content:
        raise SystemExit('Stale source manifest. Refresh with --write.')
    print(json.loads(content)['input_sha256'])
