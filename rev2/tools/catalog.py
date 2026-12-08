"""Read public JLC part detail pages for the exact BOM, without submitting any design."""
import argparse
import csv
import gzip
import hashlib
import json
import re
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("bom", type=Path)
parser.add_argument("cache", type=Path, help="private page cache outside the source tree")
parser.add_argument("output", type=Path)
parser.add_argument("--offline", action="store_true")
parser.add_argument("--quote-variant", action="store_true", help="read Quote LCSC and Quote MPN fields from a quote variant CSV")
args = parser.parse_args()
args.cache.mkdir(exist_ok=True, parents=True)
parts = defaultdict(list)
with args.bom.open() as stream:
    for row in csv.DictReader(stream):
        if args.quote_variant:
            row["LCSC Part #"], row["MPN"] = row["Quote LCSC"], row["Quote MPN"]
        parts[row["LCSC Part #"]].append(row)

def extract(page, code):
    chunks = []
    for script in re.findall(r'<script[^>]*>self\.__next_f\.push\((.*?)\)</script>', page, re.S):
        data = json.loads(script)
        if isinstance(data[-1], str):
            chunks.append(data[-1])
    # Next.js can split one component record in the middle of a JSON field.
    full = "".join(chunks)
    start = full.index('{"componentCode":"' + code + '","componentModelEn"')
    return json.JSONDecoder().raw_decode(full[start:])[0]

def read(code):
    cache = args.cache / (code + ".html.gz")
    endpoint = "https://jlcpcb.com/partdetail/" + code
    rows = parts[code]
    item = dict(code=code, url=endpoint, references=[r["Designator"] for r in rows],
                bom_mpn=sorted({r["MPN"] for r in rows}), per_board=len(rows))
    try:
        if not cache.exists():
            if args.offline:
                raise ValueError("Missing local page")
            for attempt in range(2):
                try:
                    with urlopen(Request(endpoint, headers={"User-Agent":"GR86 engineering part availability review"}), timeout=18) as reply:
                        body = reply.read()
                    extract(body.decode(), code)
                    cache.write_bytes(gzip.compress(body, mtime=0))
                    break
                except Exception:
                    if attempt:
                        raise
                    time.sleep(2)
        page = gzip.decompress(cache.read_bytes())
        d = extract(page.decode(), code)
        item.update(mpn=d["componentModelEn"], brand=d.get("componentBrandEn"),
                    overseas_stock=d["overseasStockCount"], presale=d.get("canPresaleNumber"),
                    base_loss=d.get("lossNumber"), minimum_placement=d.get("leastPatchNumber"),
                    package_quantity=d.get("encapsulationNumber"), assembly_mode=d.get("assemblyMode"),
                    initial_price_usd=d.get("initialPrice"), page_sha256=hashlib.sha256(page).hexdigest(),
                    retrieved_utc=datetime.fromtimestamp(cache.stat().st_mtime, timezone.utc).isoformat())
    except Exception as exc:
        item["error"] = str(exc)
    return item

with ThreadPoolExecutor(max_workers=4) as pool:
    records = list(pool.map(read, sorted(parts)))
unresolved = [r["code"] for r in records if r.get("error") or r.get("mpn") not in r["bom_mpn"]
              or len(r["bom_mpn"]) != 1]
if unresolved:
    parser.exit(1, "Unresolved supplier identity or read: " + ", ".join(unresolved) + "\n")
args.output.write_text(json.dumps(records, indent=2) + "\n")
print(len(records), "unique codes, all matched")
