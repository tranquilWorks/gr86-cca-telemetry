"""Run the archived E9.9 probes in a disposable export from this Git clone."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
BASE = "0192b7ff40c137b9eee9db5f14eca1620d07cc29"
E9 = "rev2/qualification/E9"
SOURCES = (E9, "rev2/qualification/procurement.py",
           "rev2/ASC-R2C/production/factory-catalog.json",
           "rev2/ASC-R2C/production/cost-25x2.csv")


def main():
    if sys.version_info < (3, 11) or not __debug__:
        raise SystemExit("Use Python 3.11+ with assertions enabled.")
    subprocess.run(["sha256sum", "--quiet", "-c", "SHA256SUMS"], cwd=HERE, check=True)
    with tempfile.TemporaryDirectory(prefix="gr86-e99-") as scratch:
        archive = Path(scratch) / "review.zip"
        subprocess.run(["git", "archive", "--format=zip", "-o", archive,
                        BASE, "--", *SOURCES], cwd=HERE.parents[3], check=True)
        with zipfile.ZipFile(archive) as snapshot:
            snapshot.extractall(scratch)
        print("E9.9 baseline only", BASE, flush=True)
        subprocess.run([sys.executable, "-B", HERE / "replay.py"],
                       cwd=Path(scratch) / E9, check=True,
                       env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONPATH=""))


if __name__ == "__main__":
    main()
