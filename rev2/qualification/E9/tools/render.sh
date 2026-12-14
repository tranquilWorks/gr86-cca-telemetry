#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
w=$(realpath "$1")
for side in top bottom; do
 "$K9" pcb render --width 1800 --height 1400 --side "$side" --quality basic --background opaque -o "$w/$side.png" cad/*.kicad_pcb
done
for l in F.Cu In1.Cu In2.Cu In3.Cu In4.Cu B.Cu F.Mask B.Mask F.Silkscreen B.Silkscreen; do
 "$K9" pcb export svg --page-size-mode 2 --layers "$l,Edge.Cuts" --exclude-drawing-sheet --black-and-white -o "$w/$l.svg" cad/*.kicad_pcb
done
for f in "$w"/*.svg; do
 "${RSVG:-rsvg-convert}" -w 2400 -o "${f%.svg}.png" "$f"
done
"$CAM" tools/packet.py "$w"
