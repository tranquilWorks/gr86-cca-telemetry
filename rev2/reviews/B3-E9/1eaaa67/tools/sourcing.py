"""Single local pricing pass. Output is for triage, never purchase authorization."""
import argparse
from contextlib import redirect_stdout
from datetime import datetime, timezone
from pathlib import Path
import sys

import brief
import jlc_refresh
import procurement as p


def run(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    src=ap.add_mutually_exclusive_group(required=True)
    src.add_argument('--baseline',action='store_true',help='reproduce E920 historical public scenario only')
    src.add_argument('--live',action='store_true',help='anonymous read-only public refresh')
    src.add_argument('--public',type=Path,help='dated public CSV in catalogue.py format')
    ap.add_argument('--factory',type=Path,default=p.FACTORY)
    ap.add_argument('--intake',type=Path)
    ap.add_argument('--quotes',type=Path,help='private normalized routes including JLC Global')
    ap.add_argument('--previous',type=Path,help='previous sourcing output directory')
    ap.add_argument('--out',type=Path,required=True)
    a=ap.parse_args(argv)
    if a.baseline and (a.factory!=p.FACTORY or a.intake or a.quotes):
        ap.error('--baseline uses frozen inputs only')
    if a.factory!=p.FACTORY and not a.intake:
        ap.error('pass the matching --intake for this factory')
    if not __debug__ or a.out.resolve().is_relative_to(Path.cwd().resolve()):
        ap.error('enable assertions and use private output outside repository')
    a.out.mkdir(mode=0o700,parents=True,exist_ok=False)
    intake=a.intake or p.FACTORY/'intake-20261226-HOLD.csv'
    public=a.public or p.FACTORY/'public-20261226-HOLD.csv'
    partial=0
    if a.live:
        captures=a.out/'captures'
        with (a.out/'capture.log').open('x') as log, redirect_stdout(log):
            partial=jlc_refresh.main(['--intake',str(intake),'--out',str(captures),'--live'])
        public=captures/'public.csv'
        if not public.exists():
            # Keep every line unknown. An authenticated quote may still be useful.
            public=a.out/'empty-public.csv'
            public.write_text(','.join(p.PUBLIC)+'\n')
    today=p.dated('2026-12-26') if a.baseline else datetime.now(timezone.utc).date()
    results=a.out/'results'
    info=p.compare(a.factory/'lots-HOLD.csv',intake,public,a.quotes,today,results)
    print(brief.brief(results,a.previous/'results' if a.previous else None))
    return 2 if partial or info['public_estimates']['USD_pool']['total'] is None else 0


if __name__=='__main__':
    sys.exit(run())
