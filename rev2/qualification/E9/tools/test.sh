#!/bin/bash
set -euo pipefail
export PYTHONUNBUFFERED=1
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
python3 -c "import sys; sys.exit(0 if __debug__ else 1)"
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
python3 bench/procurement/test_lots.py
python3 bench/procurement/cost.py
python3 desktop/test_review.py
python3 desktop/test_loss.py
python3 desktop/test_boots.py
python3 desktop/test_clock.py
python3 tools/images.py
python3 tools/front.py
python3 tools/power95.py
python3 display/rate.py .
python3 display/expiry.py
python3 desktop/test_withdraw.py .
python3 desktop/test_rate.py .
python3 desktop/test_stops.py
python3 desktop/test_queue.py
python3 desktop/test_late.py
python3 tools/fixture_budget.py
python3 tools/revision.py
