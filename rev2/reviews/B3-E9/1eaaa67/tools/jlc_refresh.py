"""Read-only capture of public JLC component details. Run from repository root.

Use --live for anonymous HTTPS or --pages with the original acquisition date.
Never sends a BOM, customer information, login, order or quote request.
"""
import argparse
import csv
from datetime import date, datetime, timezone
import json
import os
from pathlib import Path
import re
import sys
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, Request

ROOT = Path.cwd()
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'rev2/qualification/E920/factory'))
import catalogue as frozen

MAX_BYTES = 12 * 1024 * 1024


class PublicOnly(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        u = urlsplit(newurl)
        if (u.scheme != 'https' or u.netloc not in ('jlcpcb.com','www.jlcpcb.com')
                or not u.path.startswith('/partdetail/')):
            raise ValueError('foreign destination or login redirect')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(code):
    req = Request(frozen.JLC+code, headers={'User-Agent':'GR86-part-review/1.0', 'Accept':'text/html'})
    with build_opener(PublicOnly()).open(req, timeout=25) as res:
        if res.status != 200 or res.headers.get_content_type() != 'text/html':
            raise ValueError('no public detail page')
        body = res.read(MAX_BYTES+1)
        if not body or len(body) > MAX_BYTES:
            raise ValueError('invalid page size')
        return body


def parse(path, code, observed):
    if not path.is_file() or path.is_symlink() or path.stat().st_size > MAX_BYTES:
        raise ValueError('missing or invalid capture')
    row = frozen.extract(path, code)
    # The E920 parser hard-codes the historical date. Only use the actual capture date here.
    row['observed_UTC'] = observed.isoformat()
    frozen.tiers(row)
    for k in ('canPresaleNumber','leastPatchNumber','lossNumber','preMinPurchaseNum','reel'):
        if not re.fullmatch('[0-9]+', str(row[k])):
            raise ValueError('invalid quantity '+k)
    if str(row['isBuyComponent']) not in ('0','1'):
        raise ValueError('unknown buy flag')
    return row


def main(args=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--intake',type=Path,default=Path('rev2/qualification/E920/factory/intake-20261226-HOLD.csv'))
    ap.add_argument('--out',type=Path, required=True, help='new private directory outside checkout')
    source = ap.add_mutually_exclusive_group(required=True)
    source.add_argument('--live',action='store_true')
    source.add_argument('--pages',type=Path,help='directory of short-C<number>.html files')
    ap.add_argument('--observed',type=date.fromisoformat,help='original UTC acquisition day for --pages')
    opts = ap.parse_args(args)
    if not __debug__ or opts.out.resolve().is_relative_to(ROOT.resolve()):
        ap.error('enable assertions and use external scratch')
    if bool(opts.pages) != bool(opts.observed) or (opts.observed and opts.observed > datetime.now(timezone.utc).date()):
        ap.error('use --observed YYYY-MM-DD only with --pages, never future-date')
    rows = frozen.read(opts.intake)
    if len({r['mpn'] for r in rows}) != len(rows):
        ap.error('duplicate fitted MPN')
    folder = opts.out
    folder.mkdir(mode=0o700,parents=True,exist_ok=False)
    audit, public, seen = [], [], set()
    stopped, consecutive = '', 0
    for item in rows:
        code = item['public_lookup']
        result = dict(mpn=item['mpn'],code=code,refs=item['refs'],observed='',state='UNKNOWN',reason='')
        audit.append(result)
        if not re.fullmatch('C[1-9][0-9]*',code) or code in seen:
            result['reason']='unmapped or duplicate code'
            continue
        seen.add(code)
        if stopped:
            result['reason']=stopped
            continue
        try:
            page=(opts.pages or folder)/('short-'+code+'.html')
            observed=opts.observed
            if opts.live:
                if len(seen)>1:
                    time.sleep(1.25)
                body=fetch(code)
                observed=datetime.now(timezone.utc).date()
                page.write_bytes(body)
            row=parse(page,code,observed)
            result['observed']=row['observed_UTC']
            expected=item['mpn'][1:] if item['mpn'] in frozen.ALIASES else item['mpn']
            if row['listed_mpn'] != expected:
                result['reason']='MPN mismatch'
                continue
            public.append(row)
            result['state']='PUBLIC_ONLY'
            consecutive=0
        except (OSError,ValueError,KeyError,IndexError,TypeError,ArithmeticError,AttributeError) as exc:
            consecutive+=1
            result['reason']=type(exc).__name__
            if isinstance(exc,HTTPError):
                result['reason']+=' '+str(exc.code)
                if exc.code in (401,403,429):
                    stopped='provider restricted the session'
            if opts.live and consecutive>=3:
                stopped=stopped or 'three consecutive capture errors'
    (folder/'coverage.csv').write_bytes(frozen.serialize(audit))
    if public:
        (folder/'public.csv').write_bytes(frozen.serialize(public))
    print(json.dumps(dict(lines=len(rows),public=len(public),unknown=len(rows)-len(public),status='HOLD')))
    return 0 if len(public)==len(rows) else 2


if __name__=='__main__':
    sys.exit(main())
