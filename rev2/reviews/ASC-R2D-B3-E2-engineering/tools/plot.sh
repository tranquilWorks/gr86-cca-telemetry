set -eu
root=$1
cli=$2
pcbpython=$3
p="$root/cad/GR86_Rev1"; e="$root/evidence"; cam="$root/cam"; mkdir -p "$cam/films" "$cam/stencil" "$cam/factory" "$cam/drawings"
"$cli" pcb export gerbers --layers F.Cu,In1.Cu,In2.Cu,B.Cu,F.Mask,B.Mask,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,Edge.Cuts --subtract-soldermask -o "$cam/films/" "$p.kicad_pcb"
"$cli" pcb export drill --format excellon --drill-origin absolute --excellon-separate-th --excellon-units mm -o "$cam/films/" "$p.kicad_pcb"
cp "$p.kicad_pro" "$cam/stencil/GR86_Rev1.kicad_pro"
"$pcbpython" "$(dirname "$0")/stencil.py" "$p.kicad_pcb" "$e/placements.csv" "$cam/stencil/GR86_Rev1.kicad_pcb" "$e/no-factory-paste.json" > "$e/stencil-bindings.log"
"$cli" pcb export gerbers --layers F.Paste,B.Paste -o "$cam/stencil/" "$cam/stencil/GR86_Rev1.kicad_pcb"
cp "$cam/films/"* "$cam/factory/"
cp "$cam/stencil/"*.gtp "$cam/stencil/"*.gbp "$cam/factory/"
python3 "$4/export_electrical_test.py" "$p.kicad_pcb" "$cam/electrical-test.d356" --kicad-cli "$cli"
"$pcbpython" "$4/datums.py" "$p.kicad_pcb" "$e/CPL.csv" "$e/placement-datums.csv"
"$cli" sch export pdf -o "$cam/drawings/schematic.pdf" "$p.kicad_sch"
