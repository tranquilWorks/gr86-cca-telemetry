"""Read printed sheet numbers independently of XML and PDF export order."""
from collections import defaultdict
import csv
import io
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET
import pymupdf


def text(path, count):
    with pymupdf.open(path) as pdf:
        assert len(pdf) == count
        return [' '.join(sheet.get_text().split()) for sheet in pdf]


def index():
    xml = ET.parse('checks/native.xml')
    pages = text('checks/E921-HOLD.pdf', 23)
    sid = {s.get('name'): 1 + int(s.get('number')) % 23 for s in xml.findall('design/sheet')}
    page = {}
    for i, s in enumerate(pages, 1):
        number, = re.findall(r'\bSHEET (\d+) / 23\b', s)
        page[int(number)] = i
    assert sorted(sid.values()) == sorted(page) == list(range(1, 24)) and sid['/'] == 1
    positions = text('checks/placement-HOLD.pdf', 14)
    for i, s in enumerate(text('interfaces/H2-HOLD.pdf', 3), 1):
        assert f'H2 ENGINEERING HOLD {i} / 3' in s
    origin = defaultdict(set)
    by_ref = {}
    for part in xml.findall('components/comp'):
        ref = part.get('ref')
        n = sid[part.find('sheetpath').get('names')]
        assert ref not in by_ref and ref in pages[page[n]-1].split(), (ref, n)
        origin[n].add(ref)
        by_ref[ref] = n
    table = list(csv.DictReader(open('checks/placement-index-HOLD.csv', newline='')))
    placed = {r['ref'] for r in table}
    assert len(placed) == len(table) == 504 and len(by_ref) == 498
    assert by_ref.keys() <= placed and all(r.startswith('MH') for r in placed - by_ref.keys())
    for row in table:
        assert row['detail_pages']
        for view in map(int, row['detail_pages'].split()):
            assert 1 <= view <= len(positions) and row['ref'] in positions[view-1].split(), row
    result = io.StringIO()
    w = csv.writer(result, lineterminator='\n')
    w.writerow(('printed_sheet', 'pdf_page', 'sheet_path', 'ref_count', 'references'))
    for path, n in sorted(sid.items(), key=lambda v:v[1]):
        w.writerow((n, page[n], path, len(origin[n]), ' '.join(sorted(origin[n]))))
    return result.getvalue()


if __name__ == '__main__':
    assert __debug__ and sys.argv[1:] in ([], ['--write'])
    output = Path('audit/sheets-HOLD.csv')
    value = index()
    if sys.argv[1:]:
        output.write_text(value)
    else:
        assert value == output.read_text()
    print('23 schematic sheets and 498 references, 14 placement views and 504 objects, three H2 pages')
