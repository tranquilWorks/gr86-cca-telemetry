"""Independent static identities, leg tolerances, logic, heat and duty."""
from itertools import product
from math import sqrt
from pathlib import Path
import sys
from inlet import write


def divider():
    rows=[]
    for name,a,b,c,d,trim in [('E916 proposal',39900,10000,0,.001,0),
                              ('prior 16.2 ohm',10000,2490,16.2,.0012,.0037),
                              ('fitted 100K+200ppm',10000,2490,15.,.0012,.0037),
                              ('125K+1000ppm',10000,2490,15.,.002125,.005125)]:
        for mode,ref,sign,offset in [('PWM low',.987,-1,1.),('PWM nominal',1.006,0,1.),
                                     ('PWM high',1.017,1,1.),('auto no-load sensitivity',1.006,0,1.02)]:
            top=a*(1+d*sign)
            bottom=b*(1-d*sign)+c*(1-trim*sign)
            v=ref*offset*(1+top/bottom)+sign*60e-9*top
            rows.append(dict(selection=name,mode=mode,Vref_V=ref,upper_ohm=top,lower_ohm=bottom,
                Vset_V=v,low_mV=(v-4.9005)*1e3,high_mV=(5.0995-v)*1e3,
                dc_uA=v/(top+bottom)*1e6,link_exit_V=v-.930*.025))
    return rows


def timing():
    rows=[]
    for vin,vo,f,L in product((8,10,12,14,16,24,40,60),(4.9005,5.0995),(440,560),(11.52,18,21.6)):
        i=.930
        d=(vo+i*(.085+.037))/(vin-i*(.150-.085))
        pp=vo*(1-vo/vin)*1000/(L*f)
        peak=i+pp/2
        rms=sqrt(i*i+pp*pp/12)
        # Worst pessimistic delay during a short neglects Vo. Keep physical
        # saturation as a separate gate from normal control.
        rows.append(dict(VIN=vin,case='service' if 10<=vin<=16 else 'dip' if vin==8 else 'off-product',
            Vout=vo,kHz=f,uH=L,duty_lossy=d,ripple_A=pp,peak_A=peak,valley_A=i-pp/2,
            HS24_spare_A=3.2-peak,LS24_peak_spare_A=2.3-peak,legacy_1p25_spare_A=1.25-peak,
            reverse_idle_A=-pp/2,preload_for_CCM_A=pp/2,nominal_skip_threshold_A=.5-pp/2,
            on_spare_ns=(vo/vin)*1e6/f-95,off_spare_ns=(1-d)*1e6/f-130,
            period_spare_ns=1e6/f-1001,rms_A=rms,Cu_mW=rms*rms*37,
            MOS_mW=rms*rms*(d*150+(1-d)*85),delay_to_typ_7p5_ns=1e3*(7.5-5.3)*L/vin,
            fault_150ns_A=5.3+vin/L*.15,fault_300ns_A=5.3+vin/L*.3,
            fault_600ns_A=5.3+vin/L*.6,typ_7p5_spare_600ns_A=7.5-5.3-vin/L*.6,
            ideal_Cin_rms_A=i*sqrt(d*(1-d)),ideal_Cin_pp_mV=i*d*(1-d)*1e6/(7.805*f),
            ideal_min_effective_uH=vo*(1-vo/vin)*1000/(f*2*(1.25-i))))
    return rows


def startup():
    rows=[]
    for c,ss,load in product((13.2+160+7.7+6.65,39.6+200+18+16.44,380.16,102.96+240+34.32+16.44),
                             (3500,9000,11000,24200/1.8),(.150,.821142148,.912)):
        q=c*5.0995
        charge=q/ss
        # Additional 22.606 mA is a deliberate out-of-order control.
        total=load+.018+.022606+charge
        rows.append(dict(total_uF=c,SS_us=ss,command_A=load,charge_uC=q,charge_mA=charge*1e3,
            simultaneous_plus_backup_A=total,spare_mA=(.93-total)*1e3,
            time_to_1pct_SS_us=4.60517*44,
            energy_mJ=.5*c*5.0995**2/1000))
    return rows


def logic():
    rows=[]
    for v,mode,load in product([0,3.11605,3.28,3.46],['released','PG5 low','PG3 low'],[-10.25,10.25,60]):
        top=4700*(1.02 if mode=='released' else .98)
        bottom=22000*(.98 if mode=='released' else 1.02)
        sink={'PG5 low':100,'PG3 low':150,'released':1e15}[mode]
        vc=(v/top-load*1e-6)/(1/top+1/bottom+1/sink)
        rows.append(dict(rail_V=v,state=mode,sink_load_uA=load,common_V=vc,
            sink_mA=vc/sink*1e3,MCU_high_spare_mV=(vc-.00005-.75*v)*1e3,
            MCU_low_spare_mV=(.25*v-vc-.00005)*1e3,excite_on_spare=vc-.83,
            excite_off_spare=.67-vc,shutdown_spare=.55-vc))
    return rows


def duty(limit,base,pulse):
    if base>=limit:
        return 0.
    if pulse<=limit:
        return 1.
    return (limit**2-base**2)/(pulse**2-base**2)


def heat():
    rows=[]
    for vin,load,eff in product((8,10,10.25,11,12,14,16),(.861748148,.930),(.80,.85,.90)):
        watts=load*5.10
        power=watts/eff+.100
        avg=power/vin+.010
        rms=sqrt(avg*avg+.050**2)
        # Compare independent efficiency assumption to a switching-loss
        # sensitivity. Do not sum two estimates of the same heat.
        diss=watts/eff-watts+.20
        ratio=(5.0995+load*.122)/(vin-.065*load)
        ripple=5.0995*(1-5.0995/vin)/(.440*11.52)
        irms=sqrt(load*load+ripple*ripple/12)
        peak=load+ripple/2
        conduction=irms*irms*(.150*ratio+.085*(1-ratio)+.037)
        base=conduction+.010*vin+.120
        switched_loss=base+.5*vin*peak*560e3*50e-9
        rows.append(dict(VIN=vin,load_A=load,efficiency=eff,avg_input_A=avg,assumed_rms_A=rms,
            F101_peak_headroom_before_ripple_A=.8-avg,F101_RMS_spare_A=.6-rms,
            eta_min_for_DC=watts/(vin*(.6-.010)-.100),
            max_pulse_800_fraction=duty(.600,rms,.800),
            rms_150ms_per_2s_A=sqrt(rms**2*.925+.8**2*.075),
            rms_2ms_per_140ms_A=sqrt((rms**2*138+.8**2*2)/140),
            F1101_max_duty_900_at_700=duty(.750,.700,.900),aggregate_peak_A=.8+.9,
            F1_peak_spare_A=1.80-.8-.9,cable_mV_at_1p8A=.100*1.80*1000,
            converter_loss_W=diss-.20,all_heat_W=diss,
            thermal_spare_43p4_K=125-60-43.4*diss,thermal_spare_70_K=125-60-70*diss,
            maximum_path_K_W=65/diss,conduction_loss_W=conduction,
            independent_50ns_loss_W=switched_loss,independent_spare_K=65-43.4*(switched_loss+.20),
            max_edge_ns_for_RMS=(vin*(sqrt(.6**2-.05**2)-.01)-watts-.1-base)*2e9/(vin*peak*560e3)))
    return rows


def run(dest):
    for name,fn in [('divider',divider),('thermal',heat),('logic',logic),('timing',timing),('startup',startup)]:
        write(dest/(name+'-HOLD.csv'),fn())


if __name__=='__main__':
    run(Path(sys.argv[1]))
