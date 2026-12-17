"""Compile the actual view on the host. Optical results are conditional bounds."""
import argparse
from pathlib import Path
import re
import subprocess
import tempfile

here=Path(__file__).resolve().parent
protocol=here.parent/'firmware-source/firmware/rev1/cca_telemetry/src/protocol'
# Upper allowances, microseconds. See EXPIRY.md. Queue copy and drawing
# belong to one activation. Encoded age, wire and RX are already in Dash.
DRAW=106000
TICK=1000
PERIOD=30000
SLIP=2000
RENDER=24000
SCAN=52000
OPTICAL=25000
CAMERA=5000
CLOCK=1000
PAIR=8
LIMIT=250000
AFTER=RENDER+SCAN+OPTICAL+CAMERA+CLOCK+PAIR
UPPER=DRAW+TICK+PERIOD+SLIP+AFTER


def compile_view(tmp,extra):
    sketch=(here/'dash/dash.ino').read_text()
    for token in ('pdMS_TO_TICKS(30)','view();','xQueueCreate(1,sizeof(Dash))',
                  'xQueueOverwrite(frames,&dash)','cfg.timings.pclk_hz=16000000',
                  'cfg.timings.h_res=800;cfg.timings.v_res=480;'):
        assert token in sketch
    for axis in 'hv':
        for part,n in [('pulse_width',4),('back_porch',8),('front_porch',8)]:
            assert f'cfg.timings.{axis}sync_{part}={n};' in sketch
    assert 2*820*500*1000000//16000000==51250<=SCAN
    assert RENDER+SLIP+TICK<PERIOD
    (tmp/'view.inc').write_text(sketch[sketch.index('void view('):sketch.index('void setup(')])
    (tmp/'loop.inc').write_text(sketch[sketch.index('void loop('):])
    exe=tmp/'test'
    subprocess.run(['c++','-O2','-std=c++17','-Wall','-Wextra','-Werror','-fsanitize=undefined',
                    '-fno-sanitize-recover=all','-I',tmp,'-I',here/'dash','-I',protocol,
                    here/'expiry.cpp',protocol/'frame.cpp','-o',exe],check=True)
    return subprocess.check_output([exe,*(['challenge'] if extra else [])],text=True)


def main(extra):
    assert __debug__
    with tempfile.TemporaryDirectory() as tmp:
        result=compile_view(Path(tmp),extra)
    n,first,last=map(int,re.search(r'sweeps (\d+) earliest (\d+) latest (\d+)',result).groups())
    assert n==(12976 if extra else 30)
    assert f'cutoff {DRAW} native_us protocol 250000 sub_ticks 1000' in result
    assert first<=last<=DRAW+TICK+PERIOD+SLIP
    assert last+AFTER<=UPPER<LIMIT
    print(result,end='')
    print('E911 | expiry | compiled queue, number and LOW |',n,'sweeps | first STALE us',first,last)
    print('E911 | expiry | provisional optical upper us',UPPER,'reserve',LIMIT-UPPER)
    if extra:
        # An extra interval after the final in-budget view is counted once.
        # Cross-check the budget against a last permissible draw at tick end.
        for d in (-1,0,1):
            first_invalid=DRAW+TICK+PERIOD+SLIP
            confirmed=first_invalid+AFTER+(LIMIT-UPPER)+d
            assert (confirmed<=LIMIT)==(d<=0)
            print('E911 | expiry | corrected us',confirmed,'|','IN LIMIT' if d<=0 else 'REJECT')
        assert DRAW+TICK+2*PERIOD+SLIP+AFTER>LIMIT
        print('E911 | expiry | missed full refresh | REJECT')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--challenge',action='store_true')
    main(p.parse_args().challenge)
