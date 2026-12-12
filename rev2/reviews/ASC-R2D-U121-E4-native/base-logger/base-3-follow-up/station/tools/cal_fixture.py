"""Measure independent connector and native ADC points on an isolated H2 calibration dock."""
from contextlib import ExitStack, contextmanager
import math
import re
import socket
import time


def check(condition, message):
    if not condition:
        raise ValueError(message)


class Instrument:
    def __init__(self, address):
        self.sock = socket.create_connection((address["host"], address.get("port", 5025)), timeout=8)
        try:
            self.stream = self.sock.makefile("r", encoding="ascii")
            self.identity = self.ask("*IDN?")
            check(self.identity == address["idn"], "Fixture instrument identity differs from its enrollment")
        except BaseException:
            self.close()
            raise

    def put(self, command):
        self.sock.sendall((command + "\n").encode("ascii"))

    def ask(self, command):
        self.put(command)
        result = self.stream.readline(4096)
        check(result.endswith("\n"), "Incomplete SCPI response")
        return result.strip()

    def close(self):
        if hasattr(self, "stream"):
            self.stream.close()
        self.sock.close()


def complete(instrument):
    check(instrument.ask("*OPC?") == "1", "Fixture operation did not complete")
    error = instrument.ask("SYST:ERR?")
    check(error.split(",", 1)[0].strip() in ("0", "+0"), f"{instrument.identity} reported {error}")


@contextmanager
def dock(spec):
    channels = {name: int(spec["channels"][name]) for name in ("SIG", "EXC")}
    check(len(set(channels.values())) == 2 and all(101 <= n <= 120 for n in channels.values()),
          "Enroll two different DC voltage multiplexer channels")
    relay = int(spec["feedback_relay"])
    check(201 <= relay <= 220, "Select the enrolled excitation injection relay")

    with ExitStack() as stack:
        meter = Instrument(spec["meter"])
        stack.callback(meter.close)
        source = Instrument(spec["source"])
        stack.callback(source.close)

        def release():
            try:
                meter.put(f"ROUT:OPEN (@{relay})")
            finally:
                source.put("OUTP1 OFF;:OUTP2 OFF")

        def confirm_disarmed():
            complete(meter)
            complete(source)
            check(meter.ask(f"ROUT:CLOS? (@{relay})") == "0", "Excitation contact stayed closed")
            check(all(source.ask(f"OUTP{n}?") == "0" for n in (1, 2)), "Fixture source stayed enabled")

        stack.callback(release)
        release()
        confirm_disarmed()

        def read(channel):
            value = float(meter.ask(f"MEAS:VOLT:DC 10,0.0001,(@{channels[channel]})"))
            check(math.isfinite(value), "Invalid meter reading")
            return value

        def drive(channel, volts):
            source.put(f"OUTP{channel}:LOAD INF")
            source.put(f"SOUR{channel}:APPL:DC DEF,DEF,{volts:.6f}")
            source.put(f"OUTP{channel} ON")
            complete(source)

        def apply(channel, target):
            if channel == "SIG":
                drive(1, target)
                time.sleep(.20)
                measured = read(channel)
            else:
                # Higher drive through 20.0 kΩ raises FB and lowers the regulated output.
                control = .8
                drive(2, control)
                meter.put(f"ROUT:CLOS (@{relay})")
                complete(meter)
                check(meter.ask(f"ROUT:CLOS? (@{relay})") == "1", "Feedback relay failed")
                for _ in range(7):
                    time.sleep(.20)
                    measured = read(channel)
                    check(4.80 <= measured <= 5.20, "Excitation escaped the fixture operating range")
                    if abs(measured - target) <= .003:
                        break
                    control += .85 * (measured - target) * 20 / 5.35
                    check(.05 <= control <= 1.95, "Excitation servo reached its drive limit")
                    drive(2, control)
            check(abs(measured - target) <= .004, "Fixture point did not settle")
            time.sleep(.12)
            return read(channel)

        def verify_restored():
            release()
            confirm_disarmed()
            time.sleep(.30)
            value = read("EXC")
            uncertainty = float(spec["expanded_uncertainty_V"])
            check(4.90 + uncertainty <= value <= 5.10 - uncertainty,
                  "Restored board excitation outside acceptance range")
            return value

        yield apply, {"meter": meter.identity, "source": source.identity}, verify_restored


def capture(uart, port, channel, index, apply, target):
    connector = apply(channel, target)
    check(math.isfinite(connector) and abs(connector - target) <= .005, "Connector reading outside the requested point")
    uart(port, f"CAL ADC {channel} {index} {connector:.7f}", "ADC point saved")
    response = uart(port, "CAL SHOW", r"^  EXC .*verified=\w+\r?$")
    row = re.search(r"^  " + channel + r" .*?ADC ([\d.]+)/([\d.]+)V -> connector ([\d.]+)/([\d.]+)V",
                    response, re.M)
    check(row is not None, "Missing firmware calibration readback")
    values = list(map(float, row.groups()))
    check(abs(values[index + 2] - connector) <= .0000011, "Firmware and DMM connector readings disagree")
    return {"target_V": target, "connector_V": connector, "adc_V": values[index]}


def calibrate(spec, port, uart, travel):
    uncertainty = float(spec["expanded_uncertainty_V"])
    check(math.isfinite(uncertainty) and 0 < uncertainty < .025, "Enter the enrolled DMM measurement uncertainty")
    with dock(spec) as (apply, instruments, verify_restored):
        log = travel["cal_fixture"] = {
            "instruments": instruments, "expanded_uncertainty_V": uncertainty,
            "meter_channels": spec["channels"], "feedback_relay": spec["feedback_relay"], "channels": {},
        }
        points = (("SIG", (.50, 4.50), (1., 2.5, 4.)), ("EXC", (4.915, 5.085), (4.95, 5., 5.05)))
        for channel, endpoints, interior in points:
            data = log["channels"][channel] = {"held_out": [], "endpoints": []}
            # CAL ADC exposes a fresh native sample. Acquire the independent sweep first,
            # then replace both stored calibration points with the intended final endpoints.
            for target in interior:
                data["held_out"].append(capture(uart, port, channel, 0, apply, target))
            for index, target in enumerate(endpoints):
                data["endpoints"].append(capture(uart, port, channel, index, apply, target))
            low, high = data["endpoints"]
            span = high["adc_V"] - low["adc_V"]
            check(span >= .100, "Two measured ADC levels are less than 100 mV apart")
            slope = (high["connector_V"] - low["connector_V"]) / span
            for row in data["held_out"]:
                check(low["adc_V"] < row["adc_V"] < high["adc_V"], "Held-out sample is outside the fit interval")
                fitted = low["connector_V"] + (row["adc_V"] - low["adc_V"]) * slope
                row["error_V"] = fitted - row["connector_V"]
            bound = max(.001, max(abs(row["error_V"]) for row in data["held_out"]) + uncertainty)
            check(bound <= .025, "Calibration residual including uncertainty exceeds 25 mV")
            uart(port, f"CAL VERIFY {channel} {bound:.7f}", "ADC measured error bound saved")
            data.update(measured_span_V=span, error_bound_V=bound)
        log["restored_excitation_V"] = verify_restored()

