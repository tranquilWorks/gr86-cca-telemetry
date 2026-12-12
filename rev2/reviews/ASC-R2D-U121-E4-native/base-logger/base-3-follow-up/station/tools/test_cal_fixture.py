"""Test the calibration protocol with synthetic converter, instruments and firmware readback."""
from contextlib import contextmanager
from unittest.mock import patch
import io
import unittest
import cal_fixture as c


class Calibration(unittest.TestCase):
    def setUp(self):
        self.travel={}
        self.spec=dict(expanded_uncertainty_V=.0015,source={'idn':'AWG'},meter={'idn':'DMM'},
                       feedback_relay=201,channels={'SIG':101,'EXC':102})
        self.gain=.808
        self.distort=0
        self.points={ch:[[0.,0.],[0.,0.]] for ch in ('SIG','EXC')}
        self.commands=[]
        self.meter=[]
        self.source=[]
        self.volts={1:0.,2:.8}
        self.relay=False
        self.stuck=False
        self.instrument_error=False
        self.outputs={1:False,2:False}

    def uart(self,port,cmd,marker):
        self.commands.append(cmd)
        args=cmd.split()
        if args[1]=='ADC':
            ch=args[2]; idx=int(args[3]); v=float(args[4])
            self.points[ch][idx]=[self.gain*v+(self.distort if abs(v-2.5)<.01 else 0),v]
        if args[1]=='SHOW':
            out=[]
            for ch,(lo,hi) in self.points.items():
                out.append(f"  {ch} points=3 ADC {lo[0]:.6f}/{hi[0]:.6f}V -> connector {lo[1]:.6f}/{hi[1]:.6f}V E=0.001000V verified=no")
            return '\n'.join(out)
        return marker

    def instrument(self,spec):
        board=self
        class Channel:
            identity=spec['idn']
            def put(self,cmd):
                (board.meter if self.identity=='DMM' else board.source).append(cmd)
                if cmd=='OUTP1 OFF;:OUTP2 OFF':board.outputs={1:False,2:False}
                if cmd.startswith('OUTP') and cmd.endswith(' ON'):board.outputs[int(cmd[4])]=True
                if cmd.startswith('ROUT:CLOS '):board.relay=True
                if cmd.startswith('ROUT:OPEN '):board.relay=False
                if ':APPL:DC ' in cmd:board.volts[int(cmd[4])]=float(cmd.split(',')[-1])
            def ask(self,cmd):
                self.put(cmd)
                if cmd=='*OPC?':return '1'
                if cmd.startswith('ROUT:CLOS?'):return str(int(board.relay))
                if cmd in ('OUTP1?','OUTP2?'):return str(int(board.outputs[int(cmd[4])]))
                if cmd=='SYST:ERR?':return '-113,"Undefined header"' if board.instrument_error else '+0,"No error"'
                if cmd.endswith('(@101)'):return str(board.volts[1])
                if cmd.endswith('(@102)'):return str(5.02 if board.stuck or not board.relay else 5.02-(board.volts[2]-.8)*5.35/20)
                raise ValueError(cmd)
            def close(self):pass
        return Channel()

    def run_cal(self):
        with patch.object(c,'Instrument',side_effect=self.instrument),patch.object(c.time,'sleep'):
            c.calibrate(self.spec,None,self.uart,self.travel)

    def test_independent_points_and_restoration(self):
        self.run_cal()
        for ch,r in self.travel['cal_fixture']['channels'].items():
            self.assertEqual(len(r['held_out']),3)
            self.assertGreater(r['measured_span_V'],.100)
            self.assertLess(r['error_bound_V'],.002)
            self.assertEqual(sum(x.startswith('CAL VERIFY '+ch) for x in self.commands),1)
        self.assertFalse(self.relay)
        self.assertIn('OUTP1 OFF;:OUTP2 OFF',self.source)
        self.assertAlmostEqual(self.travel['cal_fixture']['restored_excitation_V'],5.02)

    def test_low_span(self):
        self.gain=.5
        with self.assertRaisesRegex(ValueError,'100 mV'):self.run_cal()
        self.assertFalse(self.relay)
        self.assertFalse(any(s.startswith('CAL VERIFY EXC') for s in self.commands))

    def test_residual(self):
        self.distort=.03
        with self.assertRaisesRegex(ValueError,'residual'):self.run_cal()
        self.assertFalse(self.relay)

    def test_stuck_source(self):
        self.stuck=True
        with self.assertRaisesRegex(ValueError,'limit|settle'):self.run_cal()
        self.assertFalse(self.relay)

    def test_readback_and_instrument_errors(self):
        self.spec['channels']['EXC']=101
        with self.assertRaisesRegex(ValueError,'different'):self.run_cal()
        self.spec['channels']['EXC']=102
        self.instrument_error=True
        with self.assertRaisesRegex(ValueError,'Undefined header'):self.run_cal()
        self.assertFalse(self.relay)
        self.assertFalse(any(self.outputs.values()))

    def test_wrong_instrument(self):
        from unittest.mock import MagicMock
        sock=MagicMock(); sock.makefile.return_value=io.StringIO('OTHER\n')
        with patch.object(c.socket,'create_connection',return_value=sock),self.assertRaisesRegex(ValueError,'identity'):
            c.Instrument({'host':'localhost','idn':'DMM'})
        sock.close.assert_called_once()

if __name__=='__main__':unittest.main(verbosity=2)

