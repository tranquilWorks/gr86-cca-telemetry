"""Remove only track and via stubs KiCad reports by UUID, before a native refill."""
import argparse
import json
import re
from pathlib import Path

def run(a):
    report=json.loads(a.drc.read_text())
    wanted={item['uuid'] for issue in report['violations'] if issue['type'] in ('track_dangling','via_dangling') for item in issue['items']}
    removed=[]
    def filter_item(match):
        block=match.group()
        uid=re.search(r'\(uuid "([^"]+)"\)',block)[1]
        if uid not in wanted:return block
        removed.append(uid)
        return ''
    original=a.board.read_text()
    result=re.sub(r'^\t\((?:segment|via)\n.*?^\t\)\n',filter_item,original,flags=re.M|re.S)
    assert set(removed)==wanted
    result=result.replace('(gr_text "GR86 R2D PWR-E3"','(gr_text "GR86 R2D E4.11 ENG"')
    a.out.write_text(result)
    a.record.write_text(json.dumps({'removed_dangling_uuids':sorted(removed)},indent=2)+'\n')
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ('board','drc','out','record'):parser.add_argument(key,type=Path)
    run(parser.parse_args())
