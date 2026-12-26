"""Counter-test a series true-blocking eFuse while retaining the U152 enable/PG path.

Only explicit arithmetic switching sensitivities. No extrapolation of an
unpublished part model or transfer of the existing copper qualification.
"""
import sys
from itertools import product
import exchange as ex

def allowance():
    # Independent signed total charge. This *lower* bound only applies if
    # bias is needed throughout shutdown, e.g. to retain control of rejoin.
    trace=ex.traces()
    a=trace[0]
    out=[]
    for b in trace:
        dx=b['load_X']-a['load_X']-b['inductor']+a['inductor']
        dy=b['load_Y']-a['load_Y']
        xmin=dx-ex.X*(a['X']-2.5)
        ymax=ex.Y*(a['Y']-2.738-.035)-dy
        net=b['reverse']-a['reverse']-b['forward']+a['forward']
        # The full model has distributed storage, ESR and independent local
        # terminals. Do not silently equate bank averages with pin voltages.
        out.append(dict(us=b['us'],net_Y_to_X_uC=net,drawX_uC=dx,drawY_uC=dy,
            support_X_if_bias_needed_uC=xmin,allow_Y_uC=ymax,
            x_if_blocked_V=a['X']-dx/ex.X,y_if_blocked_V=a['Y']-dy/ex.Y,
            X_equiv_minus_local_mV=(a['X']+(net-dx)/ex.X-b['X'])*1e3,
            Y_equiv_minus_local_mV=(a['Y']-(net+dy)/ex.Y-b['Y'])*1e3,
            ideal_zero_transfer_bias_spare_uC=-xmin,net_supported_width_uC=ymax-max(0,xmin),
            sensor_floor_energy_uJ=.5*ex.Y*(a['Y']**2-2.773**2),
            status='BANK_ONLY'))
    assert min(r['net_supported_width_uC']for r in out)>0
    assert 20.<out[-1]['support_X_if_bias_needed_uC']<21.
    assert abs(out[-1]['allow_Y_uC']-346.432773199)<.0001
    return out

def barrier():
    # Optimistic instant V_X recovery to 4.870. No credit when V_X
    # recovers slowly or the real eFuse stays off longer.
    # At zero load a reclosed series stack still has to recharge the load
    # cap. No credit for a response beginning earlier than the switch delay.
    branches=[]
    upper=(.240+.235+.180+.003421978+.0043)*3.46/(4.70*.80)+.024106+.0011
    for cy,gate,iu,td in product((210.56,251.462575,376.,576.),(.083,.125),
            (.024106,.04,.253,upper), (0.,50.,100.)):
        v=4.87-gate-td*iu/cy
        r=ex.RPATH+.045
        # Threshold behavior and a separate resistive-path comparison.
        steady=4.87-r*iu
        q=cy*(4.70-v)
        branches.append(dict(Cy_uF=cy,gate_V=gate,load_A=iu,delay_us=td,
            limit_delay_us=cy*(.170-gate)/iu,dead_end_V=v,dead_spare_mV=1000*(v-4.70),
            steady_if_45mohm_V=steady,steady_if_45mohm_spare_mV=1000*(steady-4.70),
            needed_additional_charge_uC=max(q,0.),cap_if_no_preload_uF=iu*td/(.17-gate),
            frozen_X_restart_A=(4.87-v)/r,
            status='CONDITIONAL_DELAY'))
    assert min(r['dead_spare_mV']for r in branches if r['delay_us']==0)>0
    assert min(r['dead_spare_mV']for r in branches if r['delay_us']==50)<-100
    return branches

def repayment():
    # A 4.870 V stiff X is a conditional worst-slope source. Close only
    # at X >= Y. Bound the *additional* ramp current from the protected
    # shunt allocation with the same 10 mA uncertainty counted once.
    data=[]
    for cy,initial,base in product((210.56,576.,695.117),(0.,3.729275355795594,4.70),
                                    (.040,.253,.871181-.010)):
        left=.930-.010-base
        q=cy*(4.87-initial)
        data.append(dict(Cy_uF=cy,Y_start_V=initial,other_A=base,
            free_mA=left*1e3,recharge_uC=q,min_us=q/left,max_dV_per_ms=left*1000/cy,
            passive_initial_A=(4.87-initial)/ex.RPATH,
            max_resistive_delta_mV=ex.RPATH*left*1000,
            status='FIXED_X_VOLUME_ONLY'))
    return data

def main(write):
    states=allowance()
    paths=barrier()
    ramps=repayment()
    for k,rows in (('support',states),('barrier',paths),('retry',ramps)):
        ex.report(rows,k,write)
    print('Drop 0 net charge interval, uC',states[-1]['support_X_if_bias_needed_uC'],states[-1]['allow_Y_uC'])
    print('At 50 us',min(r['dead_spare_mV']for r in paths if r['delay_us']==50),'mV vs Y')
    print('Stiff source, minimum ramp us',max(r['min_us']for r in ramps if r['other_A']==.253))
    print('Series change rejected. Need local enable, BIAS, reverse limits and rejoin evidence.')

if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in ([],['--write'])
    main(bool(sys.argv[1:]))
