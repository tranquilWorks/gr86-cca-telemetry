from pathlib import Path
from tempfile import TemporaryDirectory
from calibrate import Simulation, run
from pressure_test import recording, grid
from pressure import read_pressure
fixture = Simulation()
s = {}
run(fixture.device,fixture,s,True)
assert fixture.is_off() and s['outputs_off']
print('station after_boot', s['after_boot'], 'DUT off', fixture.is_off())
fixture.power_on()
fixture.reboot()
assert fixture.command('CAL SHOW') == s['post_cycle']
new_boot=fixture.command('CAL BOOT 1122334455667788').split()[-1]
print('installed boot', new_boot, 'same CAL SHOW bytes')
points=grid(s, {'calibration_sha256':s['readback_sha256']})
with TemporaryDirectory() as tmp:
    p=Path(tmp)/'00000001.GR1'
    for token in [s['after_boot'],new_boot]:
        p.write_bytes(recording(dict(s,after_boot=token),points))
        try:
            groups=read_pressure(p,{row['t_us'] for row in points},s)
            print('GB1', token, 'accepted', len(groups))
        except ValueError as exc:
            print('GB1', token, 'rejected', str(exc))
