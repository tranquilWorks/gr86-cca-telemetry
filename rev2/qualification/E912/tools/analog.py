"""E9.12 metrology challenge. No device, stimulus, supplier or fixture connection."""
import ctypes as ct
from itertools import product
from pathlib import Path
import math
import subprocess
import sys
import tempfile
from results import BASE,HOME,fitted,require,table,output

target=HOME/'checks/sensors'
station=BASE/'station'
src=BASE/'firmware-source/firmware/rev1/cca_telemetry/src'
sys.path.insert(0,str(station))
import calibrate as cal
parts,pins=fitted()
signs=(-1,1)
gain_nominal=cal.GAIN
fitted_limits=(.0001,)*4
legacy=(1e6,4020,2e5,1e3)
fitted_values=(12700,1000,10000,1000)
ppm=(5,2,2,2)
Amin=10**(106/20)   # OPA2333, datasheet limits for Aol and CMRR in the linear output range
installed_fit=.00130 # Includes meter and both channel errors. Confirm on each assembly.
def nonideality(values,errors,cap_min):
    # True closed-loop gain = ideal / (1+noise_gain/Aol). A parallel
    # leakage R across the lower arm can only reduce passive signal gain.
    a,b,c,d=(v*(1+e) for v,e in zip(values,errors))
    noise=1+c/(values[3]*(1-errors[3]))
    return (1+noise/Amin)*(1+b/cap_min),noise,a*b/(a+b)+c*d/(c+d)

def validate():
    for j,signal,amp,fb,adc,low in ((510,"OIL_SIG","OIL_AMP_OUT","OIL_FB","ADC_OIL_AIN0","OIL_FILTERED"),
                                     (520,"OIL_5V","OIL_EXC_AMP_OUT","OIL_EXC_FB","ADC_EXC_REFP","OIL_EXC_FILTERED")):
        materials=("RNCF0805TKY12K7","RNCF0603TKW1K00","RNCF0805TKW10K0","RNCF0603TKW1K00","CRCW0603100RFKEA")
        for i,(a,b) in enumerate(((signal,low),(low,'GND'),(amp,fb),(fb,'GND'),(amp,adc)),1):
            ref='R'+str(j+i)
            require(parts[ref]["MPN"]==materials[i-1] and parts[ref]["Value"].split()[0]==("12.7k","1k","10k","1k","100R")[i-1] and pins[ref]=={'1':a,'2':b},ref)
        for i,mpn,node in ((1,"GCM188R71C105KA64D",low),(3,"GRM1885C1H472JA01D",adc)):
            ref='C'+str(j+i)
            require(parts[ref]['MPN']==mpn and pins[ref]=={'1':node,'2':'GND'},ref)
    require(parts["U502"]["MPN"]=="OPA2333AIDR" and parts["U905"]["MPN"]=="ADS112C04IPWR","amplifier and converter")
    for ref,pairs in [('U502',enumerate(("OIL_AMP_OUT","OIL_FB","OIL_FILTERED","GND","OIL_EXC_FILTERED",
                                          "OIL_EXC_FB","OIL_EXC_AMP_OUT","5V_ANALOG"),1)),
                      ('U905',((1,'GND'),(8,'GND'),(9,'ADC_EXC_REFP'),(11,'ADC_OIL_AIN0'),(12,'5V_ANALOG')))]:
        require(all(pins[ref][str(i)]==n for i,n in pairs),ref)

def build(tmp):
    # Same production command sections as E9/station/corners.py. Use a new shared library in scratch.
    sketch=(src.parent/'cca_telemetry.ino').read_text()
    def section(a,b):
        i=sketch.index('static '+a)
        return sketch[i:sketch.index('static '+b,i)]
    (tmp/'handlers.inc').write_text(section('bool sharedExcitationHealthy(float refVolts) {','recording::OilInputs')+
                     section('void loadOilCalibration() {','void invalidateOilTiming() {'))
    subprocess.run(['c++','-std=c++17','-I',src,'-I',station/'host','-I',tmp,'-shared','-fPIC',
                    station/'probe.cpp',station/'host/commands.cpp','-o',tmp/'gate.so'],check=True)
    dll=ct.CDLL(str(tmp/'gate.so'))
    dll.command.argtypes=(ct.c_char_p,ct.c_double,ct.c_double,ct.c_uint,ct.c_double)
    dll.command.restype=ct.c_char_p
    dll.reset.argtypes=(ct.c_bool,)
    dll.reset.restype=None
    dll.sample.argtypes=(ct.c_double,ct.c_double,ct.c_bool)
    return dll

def gain(r):
    top,bottom,upper,lower=r
    return bottom/(top+bottom)*(1+upper/lower)

def components(direction,errors=fitted_limits,values=fitted_values):
    return tuple(a*(1+d*e) for a,d,e in zip(values,direction,errors,strict=True))

def fit(branches,shunt_errors,rs,fb,load=0):
    t,u,b,d=rs
    result=[]
    for (kind,value),err in zip(branches,shunt_errors,strict=True):
        # Decade tolerance and series contacts, never a live supply into FB.
        r=value*(1+.001*err)+2.
        shift=0
        if kind=='top':
            shift=-(t-t*r/(t+r))*(fb/(b+d)+load)
        elif kind=='bottom':
            shift=(t+u)*fb*(1/(b*r/(b+r)+d)-1/(b+d))
        result.append(shift)
    return result

def div(x,y):
    # Deliberately include the full older fixture extremes in addition to fitted RNCF limits.
    return (4990+x*3.75,360*(1+y*.0025),1000+2*y,14.3*(1+.014*y))
def probe(lib):
    uncertainty=.0006
    require(abs(gain((1e6,4020,2e5,1e3))-gain_nominal)<1e-9,"nominal firmware gain")
    require(abs(gain(fitted_values)-.802919708029197)<1e-12,"assembled gain")
    gains=[gain(components(s)) for s in product(signs,repeat=4)]
    # Amplifier error at 25 C. Budget ±10uV, 400pA across both source impedances,
    # 0.25 V supply movement at 5uV/V, 0.5nA post-cleaning leakage, 10nA ref loading,
    # ADC Vio referred across /4, nonlinearity and an independent noise sensitivity.
    loss,noise,z=nonideality(fitted_values,fitted_limits,400e6)
    offset_V=noise*(10e-6+400e-12*z+5e-6*.25+.5e-9*1001+.40/Amin)+102*10e-9+4*150e-6+.00025+.00025
    slopes=[g*(1+a*.0005)/(1+b*.0015)/factor for g,a,b,factor in product(gains,signs,signs,(loss,1.))]
    require(10.99<noise<11.01 and z<1850 and 1<loss<1.00006,"filter poles")
    require(.06*4.9*min(slopes)-offset_V>.100 and 5.1*max(slopes)+offset_V<4.55-.100,"linear drive")
    results=[]
    for mv in range(4920,5090):
        base=mv*.001
        branches=[cal.choose(base,cal.voltage(w)) for w in ("low","high")]
        pairs=[]
        for x,y,l,h,f,i in product(signs,repeat=6):
            low,high=fit(branches,(l,h),div(x,y),.8+.008*f,i*150e-9)
            pairs.append((base+low,base+high))
        low,high=min(a for a,b in pairs),max(b for a,b in pairs)
        least=min(b-a for a,b in pairs)
        require(4.90+2*uncertainty<low<high<5.1-2*uncertainty,(low,high))
        # Lower bound over arbitrary phase of both endpoint quantizers, including rounding of readback.
        min_span=min(slopes)*least-.000251
        tested=0
        worst=0
        for e,off,polarity in product(slopes,signs,signs):
            for v in (low,high):
                raw=round((v*e+off*offset_V)*4000)/4000
                known=v+polarity*uncertainty
                require(lib.sample(raw,known,True),(mv,e,raw,known))
                worst=max(worst,abs(raw/gain_nominal-known))
                tested+=1
        require(min_span>=.100002 and worst<.04,(mv,min_span,worst))
        results.append(dict(base_V=mv/1000,low_V=low,high_V=high,span_min_V=min_span,
                           max_meter_error_V=worst,offset_V=offset_V,trim_pairs=len(pairs),gate_samples=tested))
    require(not lib.sample(.8*5+.060,5,True) and not lib.sample(4,4.89,True),"guard controls")
    table(target/"trim-gates.csv",results)
    return results

class Fixture(cal.Simulation):
    """Pass a quantized, independently perturbed signal and REF to the real E9.11 firmware."""
    def __init__(self,lib,base,sign,attack=False):
        super().__init__()
        self.lib=lib
        lib.reset(True)
        self.base=base
        self.p=sign
        self.attack=attack
        self.repeated=False
        self.excg=gain(components((-sign,sign,sign,-sign)))
        self.sigg=gain(components((sign,-sign,-sign,sign)))
    def set(self,sig,mode):
        super().set(sig,mode)
        self.exc=self.base+fit([self.plan[mode]],(self.p,),div(-self.p,self.p),.8+.008*self.p,150e-9*self.p)[0]
    def reboot(self):
        self.lib.reset(False)
        self.repeated=True
        return "simulated-cycle"
    def command(self,s):
        # The ADS conversion uses the physical amplified excitation as reference.
        # The separate REF monitor uses the internal 2.048 V source and a /4 divider.
        p=self.p
        ref=self.exc*self.excg+p*.003
        sig=self.signal*self.sigg-p*.003
        ratio=(sig/ref)*(1-.0005*p)
        monitor=round(4000*(ref*(1+.0005*p)/(1-.0015*p)+.0006*p))/4000
        if self.attack and self.mode=="high" and self.repeated and s=="CAL RAW":
            ratio+=.040/monitor
        v=self.lib.command(s.encode(),ratio*monitor,monitor,1000,5.).decode()
        return v if s=="CAL SHOW" else v.strip()

def station_runs(lib):
    records=[]
    for mv,p in product(range(4920,5090),signs):
        fixture=Fixture(lib,mv/1000,p)
        report={}
        cal.run(fixture.device,fixture,report,True,nonces=iter(f'{i:016X}' for i in range(1,32)))
        require(report["outputs_off"] and report["verdict"]=="electrical sweep only","station exit")
        paired=max(r['ratio_upper'] for r in report["readings"] if "ratio_upper" in r)
        records.append(dict(base_V=fixture.base,sign=p,SIG=report["bounds"]["SIG"],EXC=report["bounds"]["EXC"],
                        ratio=report["ratio"],max_pair=paired,post_revision=report["revision"],crc=report["crc"]))
    require(len(records)==340 and max(max(r['ratio'],r['max_pair']) for r in records)<=.006,"paired checks")
    table(target/"station.csv",records)
    bad=[]
    for base,p in product((4.92,5.,5.089),signs):
        fixture=Fixture(lib,base,p,True)
        report={}
        try:
            cal.run(fixture.device,fixture,report,True)
        except ValueError as e:
            require(report["outputs_off"] and "ratio" in str(e),(base,str(e)))
            bad.append(dict(base=base,sign=p,signal_error_V=.040,refused=str(e),off=fixture.is_off()))
        else:
            raise ValueError("40 mV injection escaped")
    table(target/"station-controls.csv",bad)
    return records

def run():
    validate()
    with tempfile.TemporaryDirectory() as d:
        lib=build(Path(d))
        gates=probe(lib)
        print("Gates",len(gates),min(r["span_min_V"] for r in gates),max(r["max_meter_error_V"] for r in gates))
        station_data=station_runs(lib)
        print("Station",len(station_data),max(r["ratio"] for r in station_data))
        temperature(station_data)
        time_domain()

def temperature(station_data):
    # Exact post-fit channel gains. Each resistor's initial error and subsequent drift can have either sign.
    # The measured REF monitor code multiplies both channels. Internal-reference scale error therefore
    # cancels in the ideal synchronous ratio. Keep it in each absolute channel bound and challenge skew.
    data=[]
    B=max(installed_fit,max(r["ratio"] for r in station_data))
    require(B==installed_fit,"measurement budget")
    for model,T,age in product(("offer","pilot","gain101","E912"),(0,20,35,45,50,55,60,65,85,100,125),(False,True)):
        fitted= model=="E912"
        pilot=model=="pilot"
        prev=model=="gain101"
        tcr=ppm if fitted else (10,5,2,2) if prev else (10,10,10,2) if pilot else (25,25,10,25)
        tolerances=fitted_limits if fitted else (.001,.0001,.0001,.0001) if prev else (.001,.0002,.001,.0001) if pilot else (.001,)*4
        # Separate endurance stresses. No assertion that these are field drift or service-life limits.
        extra=(tuple(.0005+.01/x for x in fitted_values) if fitted else
               (.001+.01/62000,.0005+.01/499,.0005+.01/10000,.0005+.01/100) if prev else
               (.005+.05/1e6,.0005+.01/4020,.001+.01/200000,.0005) if pilot else
               (.001+.02/1e6,.001+.01/4020,.001+.01/200000,.001+.02/1000))
        drift=tuple(a*T*1e-6+b*age for a,b in zip(tcr,extra))
        nom=fitted_values if fitted else (62000,499,10000,100) if prev else legacy
        maximum=tuple((1+t)*(1+d)-1 for t,d in zip(tolerances,drift))
        # 50 ohm-F / (1.1 uF) > 45 Mohm. Round down to 40 Mohm and
        # challenge independent loss and recovery in both channels.
        loss,noise,z=nonideality(nom,maximum,40e6 if fitted or not prev else 5e6)
        values=[]
        for si,st in product(product(signs,repeat=4),repeat=2):
            start=components(si,tolerances,nom)
            end=tuple(v*(1+d*e) for v,d,e in zip(start,st,drift))
            values.append(gain(end)/gain(start))
        ideal=max(values)/min(values)
        factor=ideal*loss**2
        # 0.94 is the diagnostic guard. The narrower 0.76-span pressure fit also has a stricter limit.
        temp_error=.94*(factor-1)
        for budget,ib,pcb,skew in (("matched",.2,.1,0.),("drift",.6,.5,.001),("step",1.,1.,.05)):
            # Per-channel movement after trim. Ib includes drift and sign reversal. Surface leakage
            # is an independent imposed limit. The 5uV/V PSRR term is evaluated at 250mV.
            common=5.1*nom[1]*(1+maximum[1])/(nom[0]*(1-maximum[0])+nom[1]*(1+maximum[1]))
            ach=noise*(T*.05e-6+5e-6*.25+ib*1e-9*z+pcb*1e-9*nom[1]*(1+maximum[1])
                        +2*common/Amin+1.e-6)
            # The ADC rows are sensitivities. Normal-mode INL and PGA-on limits are
            # not guaranteed for turbo single-ended bypass. Keep two quantization errors.
            offset=(ach+2*.000125+.6e-6*T+.000125+.00001)/.800
            gain_adc=2e-6*T
            bound=B+temp_error+.94*gain_adc+(1+.94*factor)*offset/(4.9-offset)+.94*skew/(4.9-skew)
            monitor=T*30e-6+age*110e-6
            channel=max(1-min(values)/loss,max(values)*loss-1)
            unc=5.1*((1+channel)*(1+gain_adc)/(1-monitor)-1)+offset
            data.append(dict(network=model,delta_K=T,endurance_stress=age,case=budget,Ib_change_nA=ib,
                    board_leak_change_nA=pcb,exc_change_V=skew,gain_low=min(values),gain_high=max(values),
                    independent_gain_error=.94*(ideal-1),finite_gain_and_IR=temp_error-.94*(ideal-1),noise_gain=noise,Ib_ohm=z,
                    total_gain_error=temp_error,common_ref_scale=monitor,fit_guard=B,analog_change_V=offset,
                    absolute_added_V=unc,allocated_ratio=bound,ratio_headroom=.006-bound,pressure_span_076_spare=.0057-bound,
                    electronic_psi=bound*150/.8,meets_ratio=bound<=.006,meets_tight_span=bound<=.0057))
    table(target/"thermal-ratio.csv",data)
    ref={(r["network"],r["delta_K"]):r for r in data if not r["endurance_stress"] and r["case"]=="drift"}
    require(ref["offer",60]["independent_gain_error"]>.006 and not ref["pilot",60]["meets_ratio"] and ref["E912",60]["meets_tight_span"],"independent drift")
    require(any(not r["meets_ratio"] and r["network"]=="E912" for r in data),"missing stress cases")
    print("Steady drift budget",[(k,round(ref["E912",k]["allocated_ratio"],7)) for k in (35,45,50,55,60)])

def time_domain():
    cases=[]
    for c,amp,r,sign,band in product((.20,.35,1.,1.47,1.56),(.5,1,1.5),(.95,1.05),signs,(1,10,20,50,100,150,200)):
        # 350 kHz GBW and 0.16 V/us are typical. This cascade excludes output loading and chopper dynamics.
        tau1=1e-6*c*(1000*12700/13700)*(1+.002*sign)
        tau2=11/(2*math.pi*350e3*amp)
        tau3=100*4.7e-9*r*(1+.033*sign)
        A=1.
        phase=0
        for tau in (tau1,tau2,tau3):
            A/=math.hypot(1,2*math.pi*band*tau)
            phase+=math.atan(2*math.pi*band*tau)
        # Union bound for the sum of three exponential delays and a full-scale slew delay.
        wait=(tau1+tau2+tau3)*math.log(3*5.1/.00025)+5.1/(.16e6*amp)
        cases.append(dict(C_fraction=c,GBW_factor=amp,C0G_ratio=r,sign=sign,Hz=band,
                    input_ms=1e3*tau1,amplifier_us=1e6*tau2,output_us=1e6*tau3,
                    gain=A,phase_deg=-math.degrees(phase),delay_ms=1e3*phase/(2*math.pi*band),settle_ms=wait*1e3))
    table(target/"filter.csv",cases)
    # A remote return error is not recovered by a board-side ratiometric measurement.
    cable=[]
    for exc,ratio,dplus,dneg in product((4.9,5.,5.1),(.08,.1,.5,.9,.92),(.0,.0475,.095),(.0,.0475,.095)):
        sensor=exc-dplus-dneg
        observed=(sensor*ratio+dneg)/exc
        cable.append(dict(excitation_V=exc,ratio=ratio,supply_drop_V=dplus,return_shift_V=dneg,sensor_V=sensor,
                  meets_drop=dplus+dneg<=.095,within_supply=4.75<=sensor<=5.25,observed=observed,
                  error=observed-ratio,psi_at_nominal=(observed-ratio)*150/.8,within_006=abs(observed-ratio)<=.006))
    table(target/"loom.csv",cable)
    require(all(r['within_supply'] for r in cable if r['meets_drop']) and
            any(not r['within_006'] for r in cable if r['meets_drop']),"remote errors")
    print("Settle",max(r['settle_ms'] for r in cases),"worst cable alone",max(abs(r['error']) for r in cable if r['meets_drop']))

if __name__=="__main__":
    run()
