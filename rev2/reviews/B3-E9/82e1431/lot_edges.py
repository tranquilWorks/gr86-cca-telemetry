"""E9.5 host-only quote tests, trusted checkout. Run from rev2/qualification/E9 with Python 3.12."""
from pathlib import Path
import sys
sys.dont_write_bytecode=True
base=Path("bench/procurement").resolve()
sys.path.insert(0,str(base))
text=(base/"test_lots.py").read_text().split("    # The signed allocation explicitly")[0]
exec(text+"""
    write(files[1],two)
    # Move A's first MPN to its own reservation and document.
    extra=root/'extra.txt'
    extra.write_text('Standalone allocation for the first item in A')
    standalone=dict(one[0],allocation_id='STANDALONE',signed_source_file=extra.name,signed_source_sha256=hashlib.sha256(extra.read_bytes()).hexdigest())
    write(files[0],[standalone]+one[1:])
    # Reuse A's signed file and reservation in the pool for a different MPN.
    write(files[2],[dict(pool[0],allocation_id='A', signed_source_file=one[1]['signed_source_file'],signed_source_sha256=one[1]['signed_source_sha256'])]+pool[1:])
    exercise(True)
    print('Pool uses A issuer, reservation ID, source digest for a different material. Accepted.')
    write(files[2],pool)
    # Change supplier response only. Keep requested route, identity and quantity intact.
    approved_mismatch=[dict(r,approved_route='owner' if r['refs']!='LOT' else 'test') for r in one]
    write(files[0],approved_mismatch)
    exercise(True)
    print('All 366 intended factory placements returned with approved_route owner. Accepted.')
    write(files[0],one)
""")
