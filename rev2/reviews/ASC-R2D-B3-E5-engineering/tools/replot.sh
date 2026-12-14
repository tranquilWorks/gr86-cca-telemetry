set -eu
p=cad/GR86_Rev1
kicad-cli sch erc --format json -o evidence/erc.json "$p.kicad_sch"
kicad-cli sch export netlist --format kicadxml -o evidence/native.xml "$p.kicad_sch"
"$1" pcb export pos --format csv --units mm --exclude-dnp -o evidence/placements.csv "$p.kicad_pcb"
python3 tools/bind_board.py evidence
"$2" tools/extract.py
sh tools/plot.sh . "$1" "$2" tools
"$2" tools/drills.py
"$3" tools/webs.py
"$3" tools/draw.py
"$3" tools/check_copper_connectivity.py cam/factory cam/electrical-test.d356 evidence/ipc.json
