#!/bin/bash
set -eu
cd "$(dirname "$0")"
python3 design.py
"$K9" sch export netlist --format kicadxml -o nets.xml RB1.kicad_sch
"$PY" layout.py
"$K9" sch erc -o erc RB1.kicad_sch
"$K9" pcb drc --schematic-parity --all-track-errors --severity-all -o drc RB1.kicad_pcb
"${K10:-kicad-cli}" pcb drc --all-track-errors --refill-zones --severity-all --schematic-parity -o drc10 RB1.kicad_pcb
"$K9" sch export pdf -o RB1.pdf RB1.kicad_sch
"$K9" pcb export svg --mode-single --page-size-mode 2 --exclude-drawing-sheet --layers F.Cu,F.Silkscreen,Edge.Cuts -o RB1.svg RB1.kicad_pcb
sed -i "s|$PWD/||g" nets.xml
grep -q 'ERC messages: 0  Errors 0  Warnings 0' erc
for log in drc drc10; do
  grep -q 'Found 0 DRC violations' "$log"
  grep -q 'Found 0 unconnected pads' "$log"
  grep -q 'Found 0 Footprint errors' "$log"
done
python3 envelope.py >screen.txt
