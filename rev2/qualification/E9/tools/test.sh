#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
python3 tools/margins.py
python3 tools/review_power.py
python3 tools/review_power.py --catalog
(cd checks/images && sha256sum -c SHA256SUMS)
bash firmware-source/firmware/rev1/check.sh
bash display/test.sh
python3 station/trim.py
python3 tools/staged.py
python3 station/test.py
python3 station/corners.py
python3 desktop/test_replay.py
python3 bench/verify.py
python3 desktop/test_review.py
