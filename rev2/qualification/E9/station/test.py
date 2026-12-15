from calibrate import Simulation,run
for mode in ['','50ohm','interlock','expired','span','disconnect','rail','invalid','save','stale','retention','residual','unconfirmed','wrong']:
    fixture=Simulation(mode)
    report={}
    try:run('bad' if mode=='wrong' else fixture.device,fixture,report,mode!='unconfirmed')
    except (ValueError,IOError) as exc:
        assert mode and report['verdict']=='abort',str(exc)
        print('PASS rejected',mode,str(exc))
    else:
        assert not mode and report['ratio']<.006
        print('PASS simulated two-channel calibration, retention and bounds',report['bounds'],report['ratio'])
    assert report['outputs_off']
