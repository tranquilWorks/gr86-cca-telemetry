#!/usr/bin/env bash
# Apply only E9.22 differences to the checked-in dependency trees in a new directory.
set -euo pipefail
test "$#" = 1 || { echo "Supply one new destination directory" >&2; exit 2; }
base=$(cd "$(dirname "$0")" && pwd -P)
source_tree=$(cd "$base/../../E921" && pwd -P)
mkdir -- "$1"
work=$(cd "$1" && pwd -P)
for version in E9 E914 E919 E920 E921; do
    ln -s "$source_tree/../$version" "$work/$version"  # unchanged negative controls
done
mkdir "$work/candidate"
for part in firmware-source dash-link recorder display; do
    cp -a "$source_tree/$part" "$work/candidate/"
    if test -d "$base/$part"; then
        cp -a "$base/$part/." "$work/candidate/$part/"
    fi
done
cp -a "$base/images" "$work/candidate/"
cp "$source_tree/images/route.py" "$work/candidate/images/"
mkdir "$work/candidate/interfaces"
cp "$source_tree/interfaces/silence.py" "$work/candidate/interfaces/"
cp "$base/interfaces"/links.* "$work/candidate/interfaces/"
cd "$work/candidate"
python3 -B firmware-source/firmware/rev1/tools/update_manifest.py
printf 'E9.22 sources prepared in %s\n' "$PWD"
