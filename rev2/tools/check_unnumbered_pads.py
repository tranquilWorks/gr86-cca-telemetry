"""Reconcile the sealed 0.2.1 XML/pad crosscheck against the original board."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import pcbnew as pcb

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('audit', type=Path)
parser.add_argument('board', type=Path)
args = parser.parse_args()
result = json.loads((args.audit / 'runtime/native/result.json').read_text())
native = result['netlist_crosscheck']
lineage = json.loads((args.audit / 'submitted/lineage.json').read_text())
digest = hashlib.sha256(args.board.read_bytes()).hexdigest()
if digest != lineage['original_sha256']:
    raise ValueError('Use the original board registered in this assessment')
board = pcb.LoadBoard(str(args.board))
xml, inventory = native['actual'], native['expected']
if xml.keys() != inventory.keys():
    raise ValueError('Reference coverage differs')
differences = {}
for ref, row in xml.items():
    other = inventory[ref]
    if row == other:
        continue
    pads = dict(other['pads'])
    if (pads.pop('', None) != '' or dict(other, pads=pads) != row):
        raise ValueError(f'Numbered pad, net or component identity differs at {ref}')
    types = Counter()
    for pad in board.FindFootprintByReference(ref).Pads():
        if pad.GetNumber():
            continue
        if pad.GetNetname() or board.GetConnectivity().GetConnectedTracks(pad):
            raise ValueError(f'Conductive connection on unnumbered land at {ref}')
        if pad.GetAttribute() == pcb.PAD_ATTRIB_NPTH and pad.GetDrillSize().x:
            types['NPTH'] += 1
        elif not any(pad.IsOnLayer(layer) for layer in (pcb.F_Cu, pcb.In1_Cu, pcb.In2_Cu, pcb.B_Cu)):
            types['aperture'] += 1
        else:
            raise ValueError(f'Review unnumbered copper at {ref}')
    if not types:
        raise ValueError(f'Missing corresponding physical item at {ref}')
    differences[ref] = dict(types)
print(json.dumps(dict(board_sha256=digest, original_crosscheck=native['status'],
                      matched_component_rows_after_reconciliation=len(xml), differences=differences,
                      KiCad_ERC=result['erc']['status'], KiCad_DRC=result['drc']['status'],
                      KiCad_parity=result['parity']['status'], exclusion_review=result['exclusion_review']),
                 indent=2))
