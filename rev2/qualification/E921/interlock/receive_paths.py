"""Measure the seven SD routes from the E9.21 extraction and qualify reuse of DIN cases."""
import csv,hashlib,json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
B=HERE.parent.with_name('E920')/'interlock'
sys.path.insert(0,str(B))
import clock_return,check,copper

if __name__=='__main__':
    if not __debug__ or sys.argv[2:] not in ([],['--write']):raise SystemExit('expected extraction and optional --write')
    raw=Path(sys.argv[1]).read_bytes()
    assert hashlib.sha256(raw).hexdigest()=='b897ce3f5992bac73de4b42fa3011fa4ddc9a68cbe84a0bad75a35a9b2b0b1c6'
    d=json.loads(raw)
    check.BASE=clock_return.BASE=HERE
    rows=[clock_return.line(d,n,*p) for n,p in clock_return.PINS.items()]
    check.save('din-routes',rows,len(sys.argv)>2)
    a,b=[list(csv.DictReader((folder/'din-routes-HOLD.csv').read_text().splitlines())) for folder in (B,HERE)]
    assert len(a)==len(b)==7
    for old,new in zip(a,b,strict=True):
        assert old!=new and dict(old,board=clock_return.board_hash())==new
    assert (B/'clock-din-HOLD.csv').read_bytes()==(HERE/'clock-din-HOLD.csv').read_bytes()
    for key in ('aperture','decks','grid','options'):
        f='din-'+key+'-HOLD.csv'
        assert (B/f).read_bytes()==(HERE/f).read_bytes()
    print('Seven native spans, shunts, vias and pad capacitances match. Reusing identical DIN inputs.')
