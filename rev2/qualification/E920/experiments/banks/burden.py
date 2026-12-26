"""Cross existing charge, startup timing and 4.2 ms shunt controls."""
from math import exp,log
from profiles import m, floors, BASE, PAIR
from limits import SHUNT_HIGH, SHUNT_LOW, LINK_MAX, C_STRESS, R165_EACH, R165_ERROR
from ramp import F1_BASE

def rise(current,cap,ms,volts=4.55,eta=.8):
    return .1005+(current+cap*.00346/ms)*3.46/(eta*volts)


def source(data,path):
    floors(data,path)
    charges=m.read(path/'bias-ramp-HOLD.csv')
    m.require(len(charges)==7*6*4*3*7,'charge envelopes')
    for r in charges:
        for key in ('avg','peak'):
            inp=rise(.253,float(r[key+'_uF']),float(r['rise_ms']))
            m.require(abs(inp-float(r[key+'_A']))<2.e-8,'ramp arithmetic')
    for n in range(3):
        group=[r for r in charges if int(r['total47'])==n and float(r['rise_ms'])==1.5]
        upper=233.392+39*n
        flat={k:max(float(r['peak_uF'])for r in group if r['scenario']==k)
              for k in ('reference','initial-and-temperature','upper-stress')}
        m.require(0<upper-flat['upper-stress']<.001,'rounded upper')
        stacks={'TY-peak':flat['reference'],'warm-positive':flat['initial-and-temperature'],
                'upper':upper,'upper-plus':upper+1.608}
        for case,cap in stacks.items():
            for load,vin,nf in m.product((.253,.2543),(4.55,4.58,4.7),(10,12,15)):
                target=cap*.00346/((.930-.1005)*.80*vin/3.46-load)
                scaled=1.5*nf/10
                # The SS control equation advances by I/C. Use the minimum
                # reference and the lowest C153 to test its direct slope.
                # The power-stage and loop transient may travel faster.
                ideal=.790*(nf*.94)/3.
                edge=(1.10+.02*.811)*(nf*1.06)
                full=rise(load,cap,scaled,vin)
                yield dict(total47=n,stack=case,peak_uF=cap,load_A=load,Vin_V=vin,C153_nF=nf,
                           required_rise_ms=target,test_1p5_mA=1000.*rise(load,cap,1.5,vin),
                           fixed_spare_mA=1000.*(.930-rise(load,cap,1.5,vin)),scaled_ms=scaled,
                           scaled_mA=1000.*full,scaled_spare_mA=1000.*(.930-full),
                           ideal_direct_ms=ideal,ideal_spare_mA=1000.*(.930-rise(load,cap,ideal,vin)),
                           full_slow_ms=edge,logic_spare_ms=14.78-edge,
                           F1_total_ms=F1_BASE+edge,F1_spare_ms=930.-F1_BASE-edge,
                           keep_overhead_ms=930.-F1_BASE-14.78-(1.10+.02*.811)*(nf-10)*1.06)


def residual():
    ref=m.read(m.AUX/'paired-HOLD.csv')
    for n,added,sd,I in m.product((0,1,2,3),(0.,1.608),(34.788,54.632),(2.9,5.3)):
        cb=233.392+n*39.+added
        r=SHUNT_HIGH+LINK_MAX+.044+.207+.02
        il=13.e-6
        eq=il*r
        cap=cb+sd
        pause=.150+.0001
        free=pause+8.16*I*.001/.30
        tau=cap*.001*r
        threshold=log((3.46-eq)/(.30-eq))*tau
        charge=.0005*8.16*I*I+3.46*I*.0001
        late=free+threshold
        weak=pause+threshold+charge*r/(.30*(.30-eq))
        energy=.0005*cap*3.46**2+charge+il*3.46*4.2
        branches=R165_EACH*(1.-R165_ERROR),R165_EACH*(1.+R165_ERROR)+.122
        share=branches[1]/sum(branches)
        pf=3.46**2/SHUNT_LOW/4.
        pr=3.46**2/branches[0]
        er=energy*share
        ef=min(energy,.150*pf+energy*.75/(SHUNT_LOW+.75))
        z_r=(60.-150*(.30**2/branches[0]+er/(140.-late)))/pr
        z_f=(60.-192*(.30**2/(4.*SHUNT_LOW)+ef/(140.-late)))/pf
        if not (n or added):
            old,=[r for r in ref if abs(float(r["onboard_uF"])-C_STRESS)<1e-6 and
                  float(r["sd_uF"])==sd and float(r['IL_A'])==I]
            m.require(max(abs(float(old[k])-v)for (k,v) in (('freewheel_ms',late),
                      ('energy_only_ms',weak),('branch_Zth_limit_K_W',z_r),
                      ('Q152_Zth_limit_K_W',z_f)))<2.e-6,'paired replay')
        yield dict(total47=n,added_uF=added,logic_uF=cb,socket_uF=sd,IL_A=I,R_ohm=r,
                   tau_ms=tau,freewheel_ms=late,freewheel_spare_us=(4.2-late)*1000.,
                   residual_mV=1000.*(eq+(3.46-eq)*exp(-(4.2-free)/tau)),
                   energy_only_ms=weak,energy_only_spare_us=(4.2-weak)*1000.,
                   total_mJ=energy,branch_mJ=er,Q152_mJ=ef,
                   branch_Zth_limit_K_W=z_r,Q152_Zth_limit_K_W=z_f,
                   # Extrapolation only. Vgs and low dc resistance have
                   # no guaranteed extension beyond 4.2ms.
                   need_to_100mV_ms=free+log((3.46-eq)/(.10-eq))*tau)

