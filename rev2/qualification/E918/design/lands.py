"""Dedicated E9.18 Eaton through-hole footprint, no inherited slot pair."""
from pathlib import Path
import re,uuid

def patterns(cad):
    lib=cad/'libraries/RevB.pretty'
    src=lib/'E917_PHV474.kicad_mod'
    s=src.read_text().replace('"E917_PHV474"','"E918_PHV474"')
    s=s.replace('E9.17 provisional HOLD','E9.18 engineering HOLD')
    s=s.replace('Slot major axis along pitch.', '1.50 mm finished PTH on 11.80 mm centers. Fixture center pack during factory soldering.')
    assert s.count('(size 2.6 1.9) (drill oval 1.9 0.85)')==2
    s=s.replace('(size 2.6 1.9) (drill oval 1.9 0.85)','(size 2.60 2.60) (drill 1.5)')
    s=s.replace('(drill 1.5)', '(drill 1.5) (clearance 0.255)')
    s=s.replace('thru_hole oval','thru_hole circle')
    # Keep the rear polarity marks away from both expanded through-hole masks.
    s=s.replace('-3.05','-3.45').replace('-1.15','-1.65').replace('-2.1)','-2.55)')
    dest=lib/'E918_PHV474.kicad_mod'
    dest.write_text(s)
    src.unlink()
