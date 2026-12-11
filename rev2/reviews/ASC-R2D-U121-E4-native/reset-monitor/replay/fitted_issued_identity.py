"""Bind each measured deck to the ordinary native-netlist fixture and its issued row."""
import argparse
import csv
import hashlib
import json
import math
import re
from pathlib import Path

from issued import HASHES
from native import read, verify
from pair_issued import fit


def check(xml, contract, issue_dir, measured, output):
    parts = read(xml)
    verify(parts, json.loads(contract.read_text()))
    if 'R137' not in parts.unfitted:
        raise ValueError('missing R137 DNP attribute')
    with (measured / 'issued.csv').open() as f:
        recorded = {(r['source'], int(r['source_row'])): r['deck_sha256'] for r in csv.DictReader(f)}
    verified = 0
    largest = 0.0
    for suite, expected_hash in HASHES.items():
        source = issue_dir / (suite + '.csv')
        if hashlib.sha256(source.read_bytes()).hexdigest() != expected_hash:
            raise ValueError(f'issued {suite} hash')
        with source.open() as f:
            for i, row in enumerate(csv.DictReader(f), 1):
                deck = fit(parts, row)[0]
                key = recorded[suite, i]
                actual = (measured / key / 'board.cir').read_bytes()
                if hashlib.sha256(actual).hexdigest() != key:
                    raise ValueError(f'{suite} {i} stored deck hash')
                def split_cap(s):
                    match = re.search(r'(?m)^Css ss 0 (\S+)$', s)
                    return s[:match.start(1)] + '<C137>' + s[match.end(1):], float(match[1])
                normal, c = split_cap(deck)
                stored, v = split_cap(actual.decode())
                if normal != stored or not math.isclose(c, v, rel_tol=1e-14, abs_tol=0):
                    raise ValueError(f'{suite} {i} has a different fitted fixture')
                largest = max(largest, abs(c - v))
                verified += 1
    if verified != len(recorded) or verified != 4784:
        raise ValueError('incomplete suite')
    output.write_text(json.dumps(dict(verified_rows=verified, ordinary_driver='pair_issued.fit', source_hashes=HASHES, native_xml_sha256=hashlib.sha256(xml.read_bytes()).hexdigest(), maximum_C137_text_roundoff_F=largest, remaining_deck_text_identical=True), indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('xml', 'contract', 'issue_dir', 'measured', 'output'):
        parser.add_argument(name, type=Path)
    a = parser.parse_args()
    check(a.xml, a.contract, a.issue_dir, a.measured, a.output)
