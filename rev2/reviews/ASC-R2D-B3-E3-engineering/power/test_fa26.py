import unittest
from fa26 import analyze
class Check(unittest.TestCase):
    def setUp(self):
        self.r=[dict(time_s=i*5e-9,tp122_V=5.,fb_V=1.20+.018*(i%400)/399,sw_V=12. if i%400<100 else 0.,inductor_A=.8) for i in range(4001)]
        self.s=dict(probe_ids='test',scope='mock',serial='test',trigger='synthetic',case='test',pcb_sha256='0'*64,regulated_s=(0,19.9e-6),settled_ccm_s=(.05e-6,19e-6),rail_uncertainty_V=.002,fb_uncertainty_V=.001,current_uncertainty_A=.01,edge_uncertainty_s=1e-9,sw_thresholds_V=(2.,6.))
    def test_nominal(self):self.assertAlmostEqual(analyze(self.r,self.s)['max_active_Hz'],500000)
    def test_pulse(self):
        for i,r in enumerate(self.r):r['sw_V']=12 if i%400<6 else 0
        with self.assertRaisesRegex(ValueError,'on-time'):analyze(self.r,self.s)
    def test_ripple(self):
        self.s['fb_uncertainty_V']=.004
        with self.assertRaisesRegex(ValueError,'ripple'):analyze(self.r,self.s)
    def test_current(self):
        self.r[118]['inductor_A']=0.
        with self.assertRaisesRegex(ValueError,'CCM'):analyze(self.r,self.s)
    def test_rail(self):
        self.r[150]['tp122_V']=5.099
        with self.assertRaisesRegex(ValueError,'TP122'):analyze(self.r,self.s)
    def test_fast(self):
        for i,r in enumerate(self.r):r['sw_V']=12 if i%174<84 else 0
        with self.assertRaisesRegex(ValueError,'frequency'):analyze(self.r,self.s)
if __name__=='__main__':unittest.main(verbosity=2)

