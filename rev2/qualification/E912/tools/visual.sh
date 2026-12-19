#!/bin/bash
# Compare the exported schematic with the native directory, and generate the board review figures.
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
work=$(realpath "$1")
w="$work/drawings"
pcb=cad/GR86_Rev1.kicad_pcb
mkdir -p "$w"
pdf_tool(){
    if [[ -n ${POP:-} ]];then "$POP" "$@";else "$@";fi
}
if [[ ${2:-all} != packet ]];then
    "$K9" sch export pdf --exclude-pdf-property-popups -o "$w/native.pdf" cad/GR86_Rev1.kicad_sch
    python3 tools/drawings.py "$w/native.pdf"
    pdf_tool pdftotext -layout E912-schematics.pdf "$w/binder.txt"
    pdf_tool pdftoppm -scale-to 1320 -png E912-schematics.pdf "$w/p"
    pdf_tool pdftoppm -scale-to 1320 -png "$w/native.pdf" "$w/original"
    python3 - "$w" <<'PY'
import re,sys
from pathlib import Path
d=Path(sys.argv[1])
pages=(d/"binder.txt").read_text().strip().split("\f")
if len(pages)!=21 or len(list(d.glob("p-*.png")))!=21:raise ValueError("page count")
for i,s in enumerate(pages,1):
    if (d/f"p-{i:02d}.png").read_bytes()!=(d/f"original-{i:02d}.png").read_bytes():
        raise ValueError(("Schematic artwork changed",i))
    if "þÿ" in s or "�" in s:raise ValueError(("Unicode copy failure",i))
    text=" ".join(s.split())
    if 'B3-E9.12' not in text or 'HOLD' not in text:raise ValueError(i)
    for token in {1:["366 factory placements"],4:["R128","U122","33 mΩ returns"],5:["U154","MAX811M","140–560 ms"],
                  7:["50 µs"],14:["I²C","0.8029 V/V"],
                  10:["104.35 mA","0.8029 V/V"],12:["39.05","TP104"],
                  19:["C1401","R128"]}.get(i,[]):
        if token not in text:raise ValueError((i,token))
PY
    "$K9" pcb export glb --no-dnp --force -o "$w/layout.glb" "$pcb"
    "$CAM" tools/solids.py "$w/layout.glb" "$work/evidence/board.json"
    for face in top bottom;do
        "$K9" pcb render --quality basic --width 2600 --height 2080 --side "$face" \
            --background opaque -o "$w/$face.png" "$pcb"
    done
    for layer in F.Cu In1.Cu In2.Cu In3.Cu In4.Cu B.Cu F.Mask B.Mask F.Paste B.Paste F.Silkscreen B.Silkscreen;do
        "$K9" pcb export svg --page-size-mode 2 --layers "$layer,Edge.Cuts" --exclude-drawing-sheet \
            --black-and-white -o "$w/$layer.svg" "$pcb"
        "${RSVG:-rsvg-convert}" -w 2880 -o "$w/$layer.png" "$w/$layer.svg"
    done
fi
if [[ ${2:-all} != figures ]];then
    "$CAM" tools/packet.py "$work"
    pdf_tool pdftotext -layout E912-visual-review.pdf "$w/review.txt"
    pdf_tool pdftoppm -scale-to 1100 -png E912-visual-review.pdf "$w/v"
    python3 - "$w" <<'PYEND'
from pathlib import Path
import sys
d=Path(sys.argv[1])
pages=(d/"review.txt").read_text().strip().split("\f")
if (len(pages)!=22 or len(list(d.glob("v-*.png")))!=22 or
    any('ENGINEERING HOLD' not in page for page in pages) or
    not any('SDT15150VP5-13D' in page and 'F101' in page for page in pages)):
    raise ValueError("board packet")
PYEND
fi
