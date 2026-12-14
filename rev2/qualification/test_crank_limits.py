"""Synthetic end-to-end tests with the E6 station's coarse timebase."""
import json
import unittest
from unittest.mock import patch
import crank_limits as limits
import test_crank_capture as fixture


class Timing(unittest.TestCase):
    def setUp(self):
        self.f = fixture.Crank()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)

    def run_profile(self, boots=(810,), last=2080000, same=False):
        f = self.f
        f.config.write_text(json.dumps(f.s))
        records = [(50000, f.pre)]
        if last:
            records.append((last,'77'*8))
        if same:
            for r in f.rows:
                r.update(pg_V=3.3,u121_en_V=3.3,u202_reset_V=3.3,esp_en_V=3.3,
                         rail3v3_V=3.3,sd_power_V=3.3,tp122_V=5,load_A=.99)
            records += [(t+2805000,data) for t,data in f.motion]
            f.new.unlink()
        f.frame(f.active,1000,records)
        if boots is not None:
            for i,r in enumerate(f.rows):
                r['app_entry'] = int(i in boots)
        pre = [dict(f.rows[0],time_s=i/1000) for i in range(-2000,0)]
        fixture.csv_file(f.trace,pre+f.rows)
        fixture.csv_file(f.bus,f.markers)
        with patch.dict(limits.PROFILE, max_gap_s=.001):
            return limits.analyze(f.config,f.trace,f.bus,f.saved,f.closed,f.active,
                                  f.active if same else f.new)['d04']

    def test_restart(self):
        r = self.run_profile()
        self.assertAlmostEqual(r['restart_upper_s'],.402002)
        self.assertAlmostEqual(r['recording_gap_upper_s'],1.039)
        self.assertAlmostEqual(r['first_recovered_s'],1.115)

    def test_continued(self):
        self.assertIsNone(self.run_profile((),same=True)['restart_upper_s'])

    def test_missing_or_repeated_app(self):
        for entry in (None, (), (650,), (900,1050), (1200,)):
            with self.subTest(entry=entry), self.assertRaisesRegex(ValueError,'app|release'):
                self.run_profile(entry)

    def test_continuity_conflict(self):
        with self.assertRaisesRegex(ValueError,'continuing'):
            self.run_profile(same=True)

    def test_marker_only_before(self):
        with self.assertRaisesRegex(ValueError,'bracket'):
            self.run_profile(last=None)

    def test_post_marker_is_never_a_sample(self):
        f = self.f
        f.frame(f.new,f.header,f.motion[1:])
        self.assertAlmostEqual(self.run_profile()['first_recovered_s'],1.3)

    def test_excess_gap_despite_restart(self):
        with self.assertRaisesRegex(ValueError,'gap'):
            self.run_profile(last=1500000)

    def test_uncertainty_changes_decision(self):
        limits.limits(.41,1.407,.01,1.505,.002,.001)
        with self.assertRaisesRegex(ValueError,'restart'):
            limits.limits(.41,1.409,.01,1.505,.002,.001)
        with self.assertRaisesRegex(ValueError,'gap'):
            limits.limits(.41,1.407,.01,1.507,.002,.001)

    def test_limits_cannot_be_relaxed(self):
        limits.check_plan(limits.PROFILE)
        for key in ('max_gap_s','max_record_gap_s','clock_uncertainty_s','ready_s'):
            with self.subTest(key=key), self.assertRaises(ValueError):
                limits.check_plan(dict(limits.PROFILE,**{key:2}))


if __name__=='__main__':
    unittest.main()

