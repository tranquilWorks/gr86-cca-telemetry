"""Acquire held-out readings and fit the two ADC calibration channels on a docked H2 logger."""
from contextlib import contextmanager
import math
import re
import socket
import time


def check(condition,why):
    if not condition:raise ValueError(why)


class Instrument:
    def __init__(self,address):
        self.sock=socket.create_connection((address["host"],address.get("port",5025)),timeout=8)
        self.stream=self.sock.makefile("r",encoding="ascii")
        try:
            self.identity=self.ask("*IDN?")
            check(self.identity==address["idn"],"Fixture instrument identity differs from its enrollment")
        except BaseException:
            self.close()
            raise

    def put(self,command):
        self.sock.sendall((command+"\n").encode("ascii"))

    def ask(self,command):
        self.put(command)
        result=self.stream.readline(4096)
        check(result.endswith("\n"),"Incomplete SCPI response")
        return result.strip()

    def close(self):
        self.stream.close()
        self.sock.close()


@contextmanager
def dock(spec):
    from contextlib import ExitStack
    with ExitStack() as stack:
        meter=Instrument(spec["meter"]);stack.callback(meter.close)
        source=Instrument(spec["source"]);stack.callback(source.close)
        relay=int(spec["feedback_relay"])
        check(201<=relay<=220,"Select a dedicated normally-open fixture relay")
        def release():
            try:meter.put(f"ROUT:OPEN (@{relay})")
            finally:source.put("OUTP1 OFF;:OUTP2 OFF")
        stack.callback(release)
        release()
        check(meter.ask("*OPC?")=="1" and source.ask("*OPC?")=="1","Fixture initialization failed")
        def read(ch):
            n=int(spec["channels"][ch])
            check(101<=n<=120,"Select a DC voltage channel on the enrolled multiplexer")
            v=float(meter.ask(f"MEAS:VOLT:DC 10,0.0001,(@{n})"));check(math.isfinite(v),"Invalid meter reading")
            return v
        def drive(n,v):
            source.put(f"OUTP{n}:LOAD INF")
            source.put(f"SOUR{n}:APPL:DC DEF,DEF,{v:.6f}")
            source.put(f"OUTP{n} ON")
            check(source.ask("*OPC?")=="1","Fixture source failed")
        def apply(ch,target):
            if ch=="SIG":
                drive(1,target);time.sleep(.20);v=read(ch)
            else:
                drive(2,.8)
                meter.put(f"ROUT:CLOS (@{relay})")
                check(meter.ask("*OPC?")=="1" and meter.ask(f"ROUT:CLOS? (@{relay})")=="1","Feedback relay failed")
                control=.8
                for _ in range(7):
                    time.sleep(.20);v=read(ch)
                    check(4.80<=v<=5.20,"Excitation escaped the fixture operating range")
                    if abs(v-target)<=.003:break
                    # 20.0 kΩ injection resistor, 5.35 kΩ fitted top divider. Higher drive lowers VOUT.
                    control+=.85*(v-target)*20/5.35
                    check(.05<=control<=1.95,"Excitation servo reached its drive limit")
                    drive(2,control)
            check(abs(v-target)<=.004,"Fixture point did not settle")
            time.sleep(.12)
            return read(ch)
        def verify_restored():
            release()
            check(meter.ask("*OPC?")=="1" and source.ask("*OPC?")=="1","Fixture disarm failed")
            check(meter.ask(f"ROUT:CLOS? (@{relay})")=="0","Excitation contact stayed closed")
            time.sleep(.30)
            value=read("EXC")
            u=float(spec["expanded_uncertainty_V"])
            check(4.90+u<=value<=5.10-u,"Restored board excitation outside acceptance range")
            return value
        yield apply,dict(meter=meter.identity,source=source.identity),verify_restored


def capture(uart,port,ch,index,apply,target):
    v=apply(ch,target)
    check(math.isfinite(v) and abs(v-target)<=.005,"Connector reading is outside its requested point")
    uart(port,f"CAL ADC {ch} {index} {v:.7f}","ADC point saved")
    text=uart(port,"CAL SHOW",r"^  EXC .*verified=\w+\r?$")
    row=re.search(r"^  "+ch+r" .*?ADC ([\d.]+)/([\d.]+)V -> connector ([\d.]+)/([\d.]+)V",text,re.M)
    check(row is not None,"Missing firmware calibration readback")
    data=list(map(float,row.groups()))
    check(abs(data[index+2]-v)<=.0000011,"Firmware and DMM connector readings disagree")
    return dict(target_V=target,connector_V=v,adc_V=data[index])


def calibrate(spec,port,uart,travel):
    uncertainty=float(spec["expanded_uncertainty_V"])
    check(math.isfinite(uncertainty) and 0<uncertainty<.025,"Enter the enrolled DMM measurement uncertainty")
    with dock(spec) as (apply,ids,verify_restored):
        log=travel["cal_fixture"]=dict(instruments=ids,expanded_uncertainty_V=uncertainty,channels={})
        for ch,ends,interior in (("SIG",(.50,4.50),(1.,2.5,4.)),("EXC",(4.915,5.085),(4.95,5.,5.05))):
            # CAL ADC exposes the firmware's own fresh ADC sample. Save independent points
            # before restoring both final endpoints; each acquisition is retained in the traveler.
            data=log["channels"][ch]={"held_out":[],"endpoints":[]}
            for target in interior:data["held_out"].append(capture(uart,port,ch,0,apply,target))
            for index,target in enumerate(ends):
                data["endpoints"].append(capture(uart,port,ch,index,apply,target))
            a,b=data["endpoints"];span=b["adc_V"]-a["adc_V"]
            check(span>=.100,"Two measured ADC levels are less than 100 mV apart")
            slope=(b["connector_V"]-a["connector_V"])/span
            for r in data["held_out"]:
                check(a["adc_V"]<r["adc_V"]<b["adc_V"],"Held-out sample is outside the fit interval")
                r["error_V"]=a["connector_V"]+(r["adc_V"]-a["adc_V"])*slope-r["connector_V"]
            bound=max(.001,max(abs(r["error_V"]) for r in data["held_out"])+uncertainty)
            check(bound<=.025,"Calibration residual including uncertainty exceeds 25 mV")
            uart(port,f"CAL VERIFY {ch} {bound:.7f}","ADC measured error bound saved")
            data.update(measured_span_V=span,error_bound_V=bound)
        log["restored_excitation_V"]=verify_restored()
