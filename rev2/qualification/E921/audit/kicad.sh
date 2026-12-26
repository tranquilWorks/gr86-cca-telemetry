#!/usr/bin/env bash
# Keep KiCad's per-project .kicad_prl side effects out of the native tree.
set -euo pipefail
e=$(cd "$(dirname "$0")/.." && pwd)
cli=${KICAD10_REAL:-kicad-cli}
args=("$@")
for index in "${!args[@]}"; do
    case ${args[$index]} in
        "$e"/cad/*.kicad_pcb|"$e"/cad/*.kicad_sch)
            work=$(mktemp -d "${GR86_WORK:?}/kicad.XXXXXXXX")
            trap 'rm -rf -- "$work"' EXIT
            cp -a "$e/cad" "$work/"
            args[$index]="$work/cad/${args[$index]##*/}"
            cmp "$e/cad/${args[$index]##*/}" "${args[$index]}"
            ;;
    esac
done
"$cli" "${args[@]}"
