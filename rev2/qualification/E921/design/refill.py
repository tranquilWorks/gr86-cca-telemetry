"""Fill one private KiCad 9 board once, with a single zone worker.

KiCad 9.0.9 reads MaximumThreads only when wxTheApp exists. AppConsole
initializes the settings reader without a GUI. Keep this in a fresh process.
"""

import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory


def fill(path):
    if not __debug__ or "pcbnew" in sys.modules:
        raise RuntimeError("Run in a fresh KiCad 9 Python without -O")
    path = Path(path).resolve(strict=True)
    assert path.name == "GR86_Rev1.kicad_pcb"
    assert Path(__file__).resolve().parents[1] not in path.parents
    with TemporaryDirectory(prefix="gr86-ki9-") as private:
        home = Path(private) / "kicad"
        cfg = home / "9.0" / "kicad_advanced"
        cfg.parent.mkdir(parents=True)
        cfg.write_text("MaximumThreads=1\n")
        os.environ.update(XDG_CONFIG_HOME=private, KICAD_CONFIG_HOME=str(home))
        import wx

        app = wx.AppConsole()
        assert app is wx.GetApp()
        import pcbnew as k

        assert k.GetBuildVersion().startswith("9.0.9")
        board = k.LoadBoard(str(path))
        assert k.ZONE_FILLER(board).Fill(board.Zones())
        tasks = Path("/proc/self/task")
        if tasks.is_dir():
            # In the supported Linux bundle, only the caller and one worker.
            assert len(list(tasks.iterdir())) == 2, "Unexpected KiCad worker count"
        assert k.SaveBoard(str(path), board)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("refill.py PRIVATE_BOARD")
    fill(sys.argv[1])
