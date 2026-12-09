"""Exercise the FA29 reducer without presenting synthetic points as hardware evidence."""
import csv
from pathlib import Path
import tempfile
import unittest
from fa29 import review

class PressureReview(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory=Path(temp.name)
        (self.directory/"samples.bin").write_bytes(b"synthetic test fixture")
        self.rows=[dict(board_serial="fixture",loom_id="sim",firmware_sha256="a"*64,
            instrument="synthetic",condition="example",sweep=d,reference_psi=p,recorded_psi=p,
            expanded_uncertainty_psi=.20,board_excitation_V=5,remote_B_minus_A_V=4.95,
            signal_C_minus_A_V=2.5,return_A_to_board_V=.01,raw_SIG=128,raw_EXC=255,
            valid="1",raw_capture="samples.bin") for d in ("up","down") for p in ((0,75,150) if d=="up" else (150,75,0))]
    def result(self):
        path=self.directory/"measurements.csv"
        with path.open("w",newline="") as f:
            w=csv.DictWriter(f,fieldnames=self.rows[0]);w.writeheader();w.writerows(self.rows)
        return review(path,3,["example"],[0,75,150],.5)
    def test_complete(self):self.assertTrue(self.result()["passed"])
    def test_missing(self):
        self.rows.pop();self.assertFalse(self.result()["passed"])
    def test_duplicate_cannot_replace_point(self):
        self.rows[-1]=self.rows[-2];self.assertFalse(self.result()["passed"])
    def test_extra_duplicate(self):
        self.rows.append(self.rows[-1].copy());self.assertFalse(self.result()["passed"])
    def test_downward_sweep_taken_upward(self):
        self.rows[3:]=reversed(self.rows[3:]);self.assertFalse(self.result()["passed"])
    def test_capture_pinned(self):
        self.assertEqual(len(self.result()["raw_capture_sha256"]["samples.bin"]),64)
    def test_rail(self):
        self.rows[0]["board_excitation_V"]=4.899;self.assertFalse(self.result()["passed"])
    def test_guard(self):
        self.rows[0]["recorded_psi"]=2.81;self.assertFalse(self.result()["passed"])
    def test_mixed_serial(self):
        self.rows[-1]["board_serial"]="other"
        with self.assertRaises(ValueError):self.result()
    def test_missing_capture(self):
        self.rows[0]["raw_capture"]="missing.bin"
        with self.assertRaises(ValueError):self.result()
    def test_nonfinite(self):
        self.rows[0]["remote_B_minus_A_V"]="nan"
        with self.assertRaises(ValueError):self.result()
if __name__=="__main__":
    unittest.main(verbosity=2)
