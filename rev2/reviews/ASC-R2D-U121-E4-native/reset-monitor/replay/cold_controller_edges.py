"""Test finite transition/impedance sensitivity at two ideal internal sources in the discharged replay."""
import argparse
import hashlib
import json
import re
from pathlib import Path

def bind(src, dest, transition_ps, series_ohm):
    orig = (src / 'cold.cir').read_text()
    macro = (src / 'controller.lib').read_bytes()
    deck, count = re.subn(r'^Bic_idle .*\n', '', orig, flags=re.M)
    if count != 1 or macro.count(b'B_U3_QUIESCENT') != 1:
        raise ValueError('Expected two separate controller operating currents in baseline')
    new = macro
    if transition_ps:
        old = b'B_U3_ABM3 VDD 0 V={v(EN_VOUT)>.5 ? 5 : 0}'
        source = ('B_U3_ABM3 VDD_EDGE 0 V={2.5*(1+tanh((v(EN_VOUT)-.5)/.01))}\n'
                  'R_VDD_EDGE VDD_EDGE VDD 1\n'
                  f'C_VDD_EDGE VDD 0 {transition_ps:g}p').encode()
        if macro.count(old) != 1:
            raise ValueError('Unknown logic-rail gate')
        new = new.replace(old, source)
    if series_ohm:
        expr = rb'(?m)^(E_U1_E3\s+)U1_N16787695(\s+COMP VIN_INT AGND 11.111111m)'
        new, count = re.subn(expr,lambda m: m[1]+b'CLAMP_OFFSET_IDEAL'+m[2]+f'\nR_CLAMP_EDGE CLAMP_OFFSET_IDEAL U1_N16787695 {series_ohm:g}'.encode(),new)
        if count != 1:
            raise ValueError('Unknown compensation-clamp feedforward source')
    dest.mkdir(exist_ok=True, parents=True)
    (dest/'controller.lib').write_bytes(new)
    (dest/'cold.cir').write_text(deck)
    report = dict(logic_rail_tau_ps=transition_ps, clamp_offset_series_ohm=series_ohm,
                  idle_current_count=1, parent_model_sha256=hashlib.sha256(macro).hexdigest(),
                  model_sha256=hashlib.sha256(new).hexdigest())
    (dest/'internal-edges.json').write_text(json.dumps(report,indent=2)+'\n')

if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for k in ('src','dest'): p.add_argument(k,type=Path)
    for k in ('transition_ps','series_ohm'): p.add_argument(k,type=float)
    bind(**vars(p.parse_args()))
