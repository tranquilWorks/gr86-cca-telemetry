"""R521/522, R1218 and C521 loading at the port, in the issued network.

The port load is lumped at the selected header. Fit the initial condition
to its actual voltage rather than subtracting 75 mA from a nominal value.
"""
import json
from itertools import product
from pathlib import Path
import tracking
from tracking import coupled,port_cold,port_path,terminals,require

BASE=Path(__file__).resolve().parent.parent
VALUES={'R521':'RU73X2A20KLTDF','R522':'RNCF0603TKW499R','R1218':'CRCW0603100KFKEA'}
MODES=('open','300uA','321uA','spread_low','spread_high','legs2','legs3','legs6')


def profile(mode):
    if mode=='open':return (0.,)*6
    if mode=='300uA':return 0.,0.,0.,0.,.0003,0.
    if mode=='321uA'or mode.startswith('legs'):return 0.,0.,0.,0.,.000321,.002
    # Keep both opposed life and TCR resistive endpoints. The lower
    # impedance endpoint also pays .300 mA for C507 and 2 mA in aggregate
    # for U501 supply and other SENSOR_REG overhead.
    s=1 if mode=='spread_low' else -1
    lo=s<0
    return (20000.*(1+s*.0035),499.*(1+s*.0035),1.e5*(1+s*.05),
            1.56 if lo else .2,.00030 if lo else 0.,.002 if lo else 0.)


def network(config,port,wire,vin,pre,after,slew,load_cap,k,p,rb,esr):
    deck=port_path.portnet(config,port,wire,vin,pre,after,slew,load_cap,k,p,rb,esr)
    rt,rbias,rd,cf,bias,aux=profile(config['mode'])
    index=port_path.ENDS.index(port.split('.')[0])
    u=vin-.001*pre*config['resistance'][index,index]
    q=u*(1./(rt+rbias)+1./rd) if rt else 0.
    require(abs(min(pre,after)-bias-q)<1.e-11,'DC electrode current')
    if not rt:return deck
    # Off-board current keeps its signed shape, while the electrode
    # divider draws dynamically. The actual local input is high impedance.
    marker=f'Iload port 0 PWL(0 {pre} 5u {pre} {5+slew}u {after})'
    require(deck.count(marker)==1,'load marker')
    sink=pre-q
    parts=f"""Iload port 0 PWL(0 {sink} 5u {sink} {5+slew}u {after-q})
R521 port oilfiltered {rt}
R522 oilfiltered 0 {rbias}
R1218 port 0 {rd}
C521 oilfiltered 0 {cf}u IC={u*rbias/(rt+rbias)}"""
    return deck.replace(marker,parts)


def rows():
    fitted=json.loads((BASE/'parts.json').read_bytes())
    require(all(fitted[k]['MPN']==v for k,v in VALUES.items()) and
            fitted['C521']['Value'].startswith('1u '),'electrode partition')
    materials=terminals.matrix()
    cases=(('grid',1.,'cold',1,.012,.020),('nominal',.4,'cold',1,.012,.020),
           ('fine',1.,'fine',-1,.096,.020),('fine',1.,'fine',-1,.096,.210))
    for pin,(label,factor,signal,sign,rb,te),ff,mode in product(
                    port_path.PLUGS,cases,(206.8,233.2),MODES):
        film,res,L=materials[label]
        optics={True:{k:v*factor for k,v in res.items()}}
        config=dict(sensor=98,common=22,c503=21,c507=45,harness=128,
                   resistance=factor*film,coupling=L,pad_esr=.003,ESL=.1,
                   pad_uF=.35,network=network,mode=mode)
        full=mode.startswith('legs')
        n=int(mode[-1])if full else 2
        d=.85+.05+14.3*.00175+n*(14.3*.005+.05)
        top=5350.+sign*5.4215
        lower=1014.3-d if sign>0 else 1014.35+d
        values=port_cold.dc(2,14.3,n,125.,True)
        args=(.2,.2,.64,0.,.25 if sign<0 else .001,2500,.5,rb,.1/6.,sign,True,.1,ff,
              .512,te,optics,values)
        gain=5.1/(4.65*.70)
        dc=.005
        offset=-.000010 if sign>0 else .000075
        rt,rbias,rd,cf,bias,aux=profile(mode)
        solve=coupled(signal,pin,gain,dc,offset,(0.,0.,0.),electrode=profile(mode),
                      legs=(top,lower)if full else None)
        q=solve(args,14.3,bias,(pin+'.1',.2,config,.10,.003))
        bound=.005+q['peak_drive_A']*q['max_source_V']/(4.65*.70)
        high=gain*q['peak_drive_A']+dc
        margin=q['raw_guard_mV']-5.
        yield dict(mode=mode,profile=label,port=pin,scale=factor,sense=signal,
             sign=sign,Cff_nF=ff,esr507=rb,esr1404=te,R521=rt,R522=rbias,
             history=n,top_before_IR_ohm=top if full else 5350.*(1.+sign*.0015),
             lower_ohm=lower if full else 1014.3*(1.-sign*.0011),
             R1218=rd,C521_uF=cf,extra_A=bias,local_A=aux,quiescent_at_start_A=q['fixed_A'],
             extra_foot_mV=offset*1000.,x_gain=gain,dc_A=dc,
             start_reg_V=q['DC_V'],pre_step_foot_mV=1.e3*q['gfoot'],kcl_uV=q['error_uV'],
             implied_peak_A=bound,applied_max_A=high,low=q['low_V'],high=q['high_V'],
             margin_mV=margin,max_U501_A=q['u501_peak'],
             passed=margin>=0. and q['u501_peak']<=.080 and bound<=.480 and high<=.480)
