"""Screen candidate R124/R135 pairs at the low-line and release corners only. No design changes."""
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import csv
import sys
from pathlib import Path
import probe_r135 as p
from regulated import conditions, simulate, read, E2

dip = p.dip
parts = dip.v
args = dip.arguments
dip.arguments = lambda v, c: args(v | {'R124': p.state.ra}, c)
row = read(E2 / 'timing.csv')[236]


def low(job):
    rk, ra, mv, dt = job
    p.state.ra = ra
    p.state.override = dict(R135_OHM=str(rk*1000*.9775), R132_OHM=str(2200*.995875),
        R133_OHM=str(180000*.995875), R134_OHM=str(10000*1.004125),
        CMP_RISE='.400', CMP_FALL='.397', CMP_BIAS_NA='-25', CMP_VOL='0', CMP_IQ_UA='11')
    r = dip.run((0, 13.5, mv/1000, 1, .99, 'hot'), timestep=dt)
    return ('low', rk, ra, mv, dt, '', '', r['hold_state'], r['min_cycle_ripple_mV'], r['hold_max_V'], r['pass_case'])


def unload(job):
    rk, ra, dt, esr, shift = job
    c,e = conditions(row, 'fast')
    c.update(CA_sign=-1, CB_sign=1, dt_ns=dt, poly_ESR=esr)
    e.update(I_PEAK='1.75', I_VALLEY='1.4', PROP_NS='100', UNLOAD_SHIFT_NS=str(shift))
    r = simulate(str(Path.cwd()/'phase'), parts | {'R124':ra,'R135':rk*1000}, c, env=e)
    return ('release', rk, ra, '', dt, esr, shift, '', '', r['max_V'], r['pass'])


if __name__ == '__main__':
    pairs = [(1300,5110), (1200,4870)]
    w = csv.writer(sys.stdout, lineterminator='\n')
    w.writerow('probe R135_kohm R124_ohm floor_mV dt_ns branch_ohm shift_ns hold ripple_mV max_V passed'.split())
    with ThreadPoolExecutor(5) as ex:
        w.writerows(ex.map(low, [(k, a, v, d) for k,a in pairs for v,d in product(range(6580,6801,20),(2.5,1.25))]))
        sys.stdout.flush()
        w.writerows(ex.map(unload, [(k,a,d,x,s) for k,a in pairs for d,x,s in product((1.25,.625),(.08,.12),range(0,3201,100))]))
