#!/usr/bin/env bash
# Read-only identity check for both E9.17 inputs. Run from the E9.17 checkout.
set -euo pipefail
root=$(git rev-parse --show-toplevel)
cd "$root"
base=c741fca2bb015a334017f6bfa97537aedb3ef293
source_commit=e6a6e9c6355325e79b450f044093fbc212917817
common=8d9e71d3f9ec0dd80cb07ec29c7d01dd901caef9
physical=c86669ae021b219a9b6e173f3a81fd9aea3e728e
incoming=rev2/reviews/B3-E9/e6a6e9c
fail() { printf 'STOP %s\n' "$*" >&2; exit 1; }
pin() {
    local value
    value=$(git rev-parse --verify "$1") || fail "Missing object $1. Check the fetch and history depth."
    [[ $value == "$2" ]] || fail "$1 resolved to $value, expected $2"
}
git merge-base --is-ancestor "$base" HEAD || fail "Start on the E9.17 handoff branch with its history."
pin "$base^" "$common"
pin "$source_commit^" "$common"
pin "$base^{tree}" ca99687db40206e985f2f8baeec8cba31a9b3a2e
pin "$source_commit^{tree}" e174d64bc97b38b9805b5d911af191f3b0e98a03
pin HEAD:rev2/qualification/E913 "$physical"
pin HEAD:rev2/qualification/E916 934c942140c2ececceabed84948ad58d01eee080
pin HEAD:rev2/reviews/B3-E9/f4c8288 ad431376cd4d80d29939f8f623d0ee01a04db22c
pin HEAD:rev2/reviews/B3-E9/8d9e71d f25ca3584c271114bc5aee528ab1c38acc60afe5
pin "$source_commit:rev2/qualification/E913" "$physical"
pin "$source_commit:rev2/qualification/E916" ad009727fb0bfd46efc80de2678464ca8cef4569
pin "$source_commit:rev2/reviews/B3-E9/f4c8288" 92357d6b61cf6527bc06c3abeb21f62fea7f3557
changes=$(git status --porcelain --untracked-files=all -- rev2/qualification/E91{3,6} rev2/reviews/B3-E9/{f4c8288,8d9e71d})
[[ -z $changes ]] || fail "Preserve local edits and verify sealed inputs in a clean worktree."
(
    cd "$incoming"
    sha256sum -c - <<'HASHES'
ffea31e7627352c7f2961bf0971a96d4f4de8ea5546bcb6f2b86cc84ef18ab3f  INDEPENDENT.md
c0046eb4f4584cb1356e67e595c27832b42052e5a075641edaca68808ec250d7  GR86_E916_Checks_e6a6e9c.py
HASHES
)
printf 'PASS two pinned inputs. Historical verification and E9.17 acceptance remain separate. HOLD.\n'
