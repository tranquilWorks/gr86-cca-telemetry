"""Simultaneous high-ESR Y depletion while RUN drops."""
from pathlib import Path
import sys
import input_recovery


if __name__=='__main__':
    input_recovery.run(Path(sys.argv[1]), Path(sys.argv[2]), reverse=True)
