"""E9.6 scheduling diagnostic. Trusted checkout, rev2/qualification/E9 as working directory.
Uses the project's disposable, signed, synthetic fixture. No ordering or real supplier access.
"""
from pathlib import Path
import sys
sys.dont_write_bytecode=True
d=Path('bench/procurement').resolve()
sys.path.insert(0,str(d))
head,marker,_=(d/'test_lots.py').read_text().partition('    for change in [dict(signed_source_sha256=')
assert marker
exec(head+'''
    assert (b-a).days==180
    print('Initial signed control: 180 days between A and B accepted')
    near=a+datetime.timedelta(days=1)
    for file in files:
        rows=read(file)
        for r in rows:
            r['shelf_life']=r['reserve_through']=near.isoformat()
        write(file,rows)
    exercise(False)
    print('With reserve and shelf life only through A+1 day: correctly rejected at 180 days')
    b=near
    exercise(True)
    print('Same returns still labelled B month 6 and pool: accepted if B need date is A+1 day')
''')
