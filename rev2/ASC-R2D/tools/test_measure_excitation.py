import io
import unittest

from measure_excitation import COLUMNS, analyze


def capture(*lines):
    return io.StringIO(",".join(COLUMNS)+"\n"+"\n".join(lines))


class ExcitationTest(unittest.TestCase):
    def test_cross_both_limits_in_one_interval(self):
        result=analyze(capture("0,5.00,5.00,4.5","2,5.00,5.00,5.5"))
        self.assertEqual(result["channels"]["remote_B_minus_A_V"]["estimated_seconds_outside"],1)
        self.assertEqual(result["channels"]["tp122_V"]["samples_outside"],0)

    def test_exact_window_edges_and_constant_fault(self):
        result=analyze(capture("0,4.9,4.8,4.75","1,5.1,4.8,5.25"))
        self.assertEqual(result["channels"]["tp505_V"]["estimated_seconds_outside"],1)
        self.assertEqual(result["channels"]["remote_B_minus_A_V"]["estimated_seconds_outside"],0)

    def test_reject_bad_measurements(self):
        for row in ("0,5,5,5","1,5,nan,5","1,5,5","1,5,5,5,extra"):
            with self.assertRaises(ValueError):
                analyze(capture("0,5,5,5",row))


if __name__=="__main__":
    unittest.main()
