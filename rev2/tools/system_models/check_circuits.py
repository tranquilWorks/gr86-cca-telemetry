"""Source-bound electrical intent checks on a KiCad XML schematic netlist."""
import argparse
from pathlib import Path
import xml.etree.ElementTree as ET


class Circuit:
    def __init__(self, doc):
        self.parts = {c.get("ref"): c for c in doc.findall("components/comp")}
        self.nets = {(n.get("ref"), n.get("pin")): net.get("name")
                     for net in doc.findall("nets/net") for n in net}
        self.checks = 0

    def pin(self, ref, pin, expected):
        actual = self.nets.get((ref, str(pin)))
        if actual != expected:
            raise ValueError(f"{ref}.{pin} expected {expected}, found {actual}")
        self.checks += 1

    def pins(self, ref, mapping):
        for pin, net in mapping.items():
            self.pin(ref, pin, net)

    def value(self, ref, expected):
        actual = self.parts[ref].findtext("value")
        if actual != expected:
            raise ValueError(f"{ref} expected {expected}, found {actual}")
        self.checks += 1

    def members(self, net, expected):
        actual = {f"{ref}.{pin}" for (ref, pin), name in self.nets.items() if name == net}
        if actual != set(expected):
            raise ValueError(f"{net} membership mismatch: {sorted(actual ^ set(expected))}")
        self.checks += 1

    def absent(self, *refs):
        for ref in refs:
            if ref in self.parts:
                raise ValueError(f"Retired component {ref} still fitted or drawn")
            self.checks += 1

    def dnp(self, ref):
        if self.parts[ref].find("property[@name='dnp']") is None:
            raise ValueError(f"{ref} must be DNP")
        self.checks += 1


def check(doc):
    c = Circuit(doc)
    c.pins("U201", {4: "CAN_RX_MCU", 5: "CAN_TX_MCU", 8: "CAN1_STB", 24: "STATUS_LED"})
    c.pins("U301", {1: "CAN_TXD", 2: "GND", 3: "+3V3", 4: "CAN_RXD", 5: "+3V3",
                    6: "CANL", 7: "CANH", 8: "CAN1_STB"})
    c.pins("R307", {1: "+3V3", 2: "CAN1_STB"})
    c.pins("R303", {1: "+3V3", 2: "CAN_TXD"})
    c.pins("R301", {1: "CAN_TX_MCU", 2: "CAN_TXD"})
    c.dnp("R301")
    c.dnp("R306")
    c.pin("R601", 1, "+3V3")
    c.pin("R605", 1, "STATUS_LED")
    c.absent("R602", "R603", "R604", "R606", "D602", "D603", "D604", "D606")
    c.members("CORE_RAILS_GOOD", ("U121.6", "U151.8", "U501.7", "TP124.1", "TP153.1",
                                 "TP507.1", "R508.2", "R509.1", "R510.1"))
    c.pins("R508", {1: "+3V3", 2: "CORE_RAILS_GOOD"})
    c.pin("R509", 2, "GND")
    c.pins("R510", {1: "CORE_RAILS_GOOD", 2: "CORE_GOOD_MCU"})
    c.pins("U201", {25: "CORE_GOOD_MCU", 30: "PORT_FAULT_N"})
    c.pins("U501", {6: "OIL_EFUSE_RTN", 8: "OIL_EFUSE_RTN", 9: "GND",
                    11: "OIL_ILIM", 12: "OIL_DVDT", 14: "PORT_FAULT_N", 17: "OIL_EFUSE_RTN"})
    c.pins("R505", {1: "OIL_ILIM", 2: "OIL_EFUSE_RTN"})
    c.pins("R506", {1: "+3V3", 2: "PORT_FAULT_N"})
    c.pins("R507", {1: "OIL_EFUSE_OUT", 2: "OIL_5V"})
    c.pins("C501", {1: "OIL_DVDT", 2: "OIL_EFUSE_RTN"})
    for ref, value in {"R505": "120k /0.1%", "R506": "10k /1%", "R507": "0.47R /1%",
                       "C501": "2.2u /16V X7R 10%", "R508": "4.7k /1%", "R509": "22k /1%",
                       "R510": "1k /1%"}.items():
        c.value(ref, value)
    c.absent("R127", "R152")
    c.pins("U201", {18: "SD_CD_N", 31: "SD_CMD", 32: "SD_CLK_MCU",
                    34: "SD_DAT0", 35: "SD_POWER_EN"})
    c.pins("J801", {1: "SD_DAT2", 2: "SD_DAT3", 3: "SD_CMD", 4: "SD_3V3", 5: "SD_CLK",
                    6: "GND", 7: "SD_DAT0", 8: "SD_DAT1", 9: "SD_CD_N", 10: "GND", 11: "GND"})
    c.pins("U801", {1: "+3V3", 2: "GND", 3: "SD_POWER_EN", 4: "SD_SLEW",
                    5: "SD_QOD", 6: "SD_3V3"})
    c.pins("D801", {1: "SD_CLK", 2: "SD_CMD", 3: "GND", 4: "SD_CD_N", 5: "SD_DAT0", 8: "GND"})
    for i, net in enumerate(("SD_CMD", "SD_DAT0", "SD_DAT1", "SD_DAT2", "SD_DAT3"), 801):
        c.pins(f"R{i}", {1: "SD_3V3", 2: net})
        c.value(f"R{i}", "10k /1%")
    for ref, net1, net2, val in (
        ("R806", "+3V3", "SD_CD_N", "10k /1%"), ("R807", "SD_CLK_MCU", "SD_CLK", "22R /1%"),
        ("R808", "SD_POWER_EN", "GND", "100k /1%"), ("R809", "SD_QOD", "SD_3V3", "1k /1%"),
        ("C801", "+3V3", "GND", "10u /10V X7R"), ("C802", "SD_SLEW", "GND", "1n /50V C0G"),
        ("C803", "SD_3V3", "GND", "22u /10V X7R"), ("C804", "SD_3V3", "GND", "100n /16V X7R"),
    ):
        c.pins(ref, {1: net1, 2: net2})
        c.value(ref, val)
    check_analog(c)
    check_expansion(c)
    check_host_motion_flex(c)
    return c


def check_analog(c):
    c.pins("U905", {1: "GND", 2: "GND", 3: "ADC_RESET_N", 4: "GND", 5: "GND",
                    6: "ADC_AUX3", 7: "ADC_AUX2", 8: "GND", 9: "ADC_EXC_REFP",
                    10: "ADC_AUX1", 11: "ADC_OIL_AIN0", 12: "5V_ANALOG", 13: "+3V3",
                    14: "ADC_DRDY_N", 15: "I2C_SDA", 16: "I2C_SCL"})
    c.pins("U201", {6: "ADC_READY_MCU", 12: "I2C_SDA", 17: "I2C_SCL"})
    for r, a, b, val in [
        ("R901", "+3V3", "I2C_SDA", "2.2k /1%"), ("R902", "+3V3", "I2C_SCL", "2.2k /1%"),
        ("R903", "+3V3", "ADC_DRDY_N", "10k /1%"), ("R904", "ADC_DRDY_N", "ADC_READY_MCU", "1k /1%"),
        ("R905", "+3V3", "ADC_RESET_N", "10k /1%"), ("R906", "+5V", "5V_ANALOG", "1R /1%"),
    ]:
        c.pins(r, {1: a, 2: b})
        c.value(r, val)
    for ref in ("U502", "U903", "U904"):
        c.pins(ref, {4: "GND", 8: "5V_ANALOG"})
    c.pins("U904", {5: "GND", 6: "SPARE_FOLLOWER", 7: "SPARE_FOLLOWER"})
    channels = [
        (510, "OIL_SIG", "OIL_FILTERED", "OIL_FB", "OIL_AMP_OUT", "ADC_OIL_AIN0", "U502", 1),
        (520, "OIL_5V", "OIL_EXC_FILTERED", "OIL_EXC_FB", "OIL_EXC_AMP_OUT", "ADC_EXC_REFP", "U502", 7),
    ]
    for i, ref, out in [(1, "U903", 1), (2, "U903", 7), (3, "U904", 1)]:
        ch = f"AUX{i}"
        channels.append((900 + 10*i, ch+"_SIGNAL_RAW", ch+"_FILTER", ch+"_FB", ch+"_AMP", "ADC_"+ch, ref, out))
    for base, raw, filtered, fb, output, adc, amp, pin in channels:
        pin_minus, pin_plus = (2, 3) if pin == 1 else (6, 5)
        c.pins(amp, {pin: output, pin_minus: fb, pin_plus: filtered})
        feedback = "200k /0.1%" if base < 900 else "180k /0.1%"
        for ref, v, a, b in [
            (f"R{base+1}", "1M /0.1%", raw, filtered), (f"R{base+2}", "4.02k /0.1%", filtered, "GND"),
            (f"C{base+1}", "220n /16V X7R", filtered, "GND"), (f"R{base+3}", feedback, output, fb),
            (f"R{base+4}", "1k /0.1%", fb, "GND"), (f"R{base+5}", "100R /1%", output, adc),
            (f"C{base+3}", "4.7n /50V C0G", adc, "GND"),
        ]:
            c.value(ref, v)
            c.pins(ref, {1: a, 2: b})
    c.absent("D511", "D512", "D521", "D522", "C512", "C514", "C522", "C524")


def check_expansion(c):
    c.pins("U1001", {1: "CAN2_TXD", 2: "CAN2_RXD", 3: "CAN2_CLKO", 4: "CAN2_INT_N",
                     5: "CAN2_OSC2", 6: "CAN2_OSC1", 7: "GND", 8: "DISPLAY_EN", 9: "CAN2_STB",
                     10: "CAN2_SCK", 11: "CAN2_MOSI", 12: "CAN2_MISO", 13: "CAN2_CS_N", 14: "+3V3"})
    c.pins("U201", {19: "CAN2_MOSI", 20: "CAN2_SCK", 21: "CAN2_MISO", 22: "CAN2_INT_MCU",
                    33: "CAN2_CS_N", 23: "DISPLAY_DE", 28: "DISPLAY_TX", 29: "DISPLAY_RX"})
    for transceiver in ("U301", "U1002"):
        if {p for ref,p in c.nets if ref == transceiver} != set("12345678"):
            raise ValueError(f"{transceiver} must be the eight-pin DDF transceiver")
    c.pins("U1002", {1: "CAN2_TXD", 2: "GND", 3: "+3V3", 4: "CAN2_RXD", 5: "+3V3",
                     6: "CAN2_L", 7: "CAN2_H", 8: "CAN2_STB"})
    c.pins("Y1001", {1: "CAN2_OSC1", 2: "GND", 3: "CAN2_OSC2", 4: "GND"})
    c.pins("D1001", {1: "CAN2_H", 2: "CAN2_L", 3: "GND"})
    c.pins("R1006", {1: "CAN2_H", 2: "CAN2_L"})
    c.dnp("R1006")
    c.members("RAW_12V", ("F1.3", "F101.1", "F1101.1", "TP101.1"))
    c.pins("F1101", {1: "RAW_12V", 2: "DISPLAY_FUSED_RAW"})
    c.members("DISPLAY_FUSED_RAW", ("F1101.2", "Q1102.2", "C1107.1", "C1108.1"))
    for ref in ("C1107", "C1108"):
        c.pins(ref, {1: "DISPLAY_FUSED_RAW", 2: "GND"})
        c.value(ref, "100n /250V X7R")
    c.pins("Q1102", {1: "DISPLAY_LIMIT_GATE", 2: "DISPLAY_FUSED_RAW", 3: "DISPLAY_LIMITED"})
    c.pins("R1112", {1: "DISPLAY_LIMITED", 2: "DISPLAY_LIMIT_GATE"})
    c.pins("D1103", {1: "DISPLAY_LIMIT_GATE", 3: "DISPLAY_ZENER_K"})
    c.pins("D1104", {1: "DISPLAY_ZENER_K", 2: "GND"})
    c.pins("D1105", {1: "DISPLAY_LIMITED", 2: "DISPLAY_LIMIT_GATE"})
    c.value("D1101", "SMCJ24CAQ-13-F")
    c.pins("D1101", {1: "DISPLAY_LIMITED", 2: "GND"})
    c.pins("D1102", {1: "DISPLAY_VIN_PROTECTED", 2: "GND"})
    c.pins("U1101", {1: "DISPLAY_LIMITED", 2: "DISPLAY_LIMITED", 3: "DISPLAY_UV", 5: "DISPLAY_OV",
                     6: "DISPLAY_MODE", 7: "DISPLAY_SHDN", 8: "DISPLAY_EFUSE_RTN", 9: "GND",
                     11: "DISPLAY_ILIM", 12: "DISPLAY_SLEW", 14: "DISPLAY_FLT_N",
                     15: "DISPLAY_VIN_PROTECTED", 16: "DISPLAY_VIN_PROTECTED", 17: "DISPLAY_EFUSE_RTN"})
    c.pins("Q1101", {1: "DISPLAY_EN", 2: "DISPLAY_FLT_N", 3: "PORT_FAULT_N"})
    c.pins("U1102", {1: "DISPLAY_R", 2: "DISPLAY_DE", 3: "DISPLAY_DE", 4: "DISPLAY_TX",
                     5: "GND", 6: "RS485_A", 7: "RS485_B", 8: "+3V3"})
    for ref, a, b, val in [
        ("R1004", "+3V3", "CAN2_STB", "10k /1%"), ("R1005", "+3V3", "CAN2_TXD", "10k /1%"),
        ("R1006", "CAN2_H", "CAN2_L", "120R /1%"), ("R1101", "DISPLAY_LIMITED", "DISPLAY_UV", "130k /0.1%"),
        ("R1102", "DISPLAY_UV", "DISPLAY_OV", "14.7k /0.1%"), ("R1103", "DISPLAY_OV", "DISPLAY_EFUSE_RTN", "10k /0.1%"),
        ("R1104", "DISPLAY_ILIM", "DISPLAY_EFUSE_RTN", "12k /0.1%"), ("R1105", "DISPLAY_MODE", "DISPLAY_EFUSE_RTN", "402k /1%"),
        ("C1101", "DISPLAY_SLEW", "DISPLAY_EFUSE_RTN", "470n /16V X7R"),
        ("R1106", "DISPLAY_EN", "DISPLAY_SHDN", "10k /1%"), ("R1107", "DISPLAY_SHDN", "GND", "10k /1%"),
        ("R1108", "DISPLAY_EN", "GND", "10k /1%"), ("R1109", "DISPLAY_DE", "GND", "100k /1%"),
        ("R1110", "DISPLAY_R", "DISPLAY_RX", "1k /1%"), ("R1111", "RS485_A", "RS485_B", "120R /1%"),
    ]:
        c.pins(ref, {1: a, 2: b})
        c.value(ref, val)


def check_host_motion_flex(c):
    c.pins("U201", {7: "IMU_INT_MCU", 13: "USB_DM_MCU", 14: "USB_DP_MCU",
                    38: "USB_VBUS_VALID", 39: "ETH_FREQ_MCU"})
    c.members("USB_HOST_VBUS", ("J1201.A4", "J1201.A9", "J1201.B4", "J1201.B9", "R1205.1"))
    c.pins("J1201", {"A1": "GND", "B1": "GND", "A12": "GND", "B12": "GND", "S1": "GND",
                     "A5": "USB_CC1", "B5": "USB_CC2", "A6": "USB_DP", "B6": "USB_DP",
                     "A7": "USB_DM", "B7": "USB_DM"})
    c.pins("D1201", {1: "USB_DP", 2: "USB_DM", 3: "GND"})
    c.pins("U1201", {1: "USB_VALID_OUT", 2: "GND", 3: "USB_VBUS_DIV", 4: "USB_REF", 5: "USB_REF", 6: "+3V3"})
    c.pins("U1202", {1: "ETH_FREQ_OUT", 2: "GND", 3: "ETH_IN_PLUS", 4: "ETH_IN_MINUS", 5: "ETH_REF", 6: "+3V3"})
    c.pins("D1202", {1: "GND", 3: "ETH_CLAMP"})
    c.pins("D1203", {1: "OIL_5V", 3: "ETH_PULL"})
    c.dnp("D1203")
    c.dnp("R1217")
    for r, a, b, val in [
        ("R1201", "USB_CC1", "GND", "5.1k /1%"), ("R1202", "USB_CC2", "GND", "5.1k /1%"),
        ("R1203", "USB_DM_MCU", "USB_DM", "22R /1%"), ("R1204", "USB_DP_MCU", "USB_DP", "22R /1%"),
        ("R1205", "USB_HOST_VBUS", "USB_VBUS_DIV", "267k /0.1%"), ("R1206", "USB_VBUS_DIV", "GND", "100k /0.1%"),
        ("R1207", "USB_VALID_OUT", "USB_VBUS_VALID", "1k /1%"),
        ("R1211", "RAW_ETHANOL_FREQUENCY_INPUT", "ETH_CLAMP", "10k /0.1% 1W"),
        ("R1212", "ETH_CLAMP", "ETH_IN_PLUS", "100k /0.1%"), ("R1213", "ETH_IN_PLUS", "GND", "27.4k /0.1%"),
        ("R1214", "ETH_REF", "ETH_IN_MINUS", "100k /0.1%"), ("R1215", "ETH_IN_MINUS", "GND", "100k /0.1%"),
        ("R1216", "ETH_FREQ_OUT", "ETH_FREQ_MCU", "1k /1%"),
        ("R1217", "ETH_PULL", "RAW_ETHANOL_FREQUENCY_INPUT", "10k /0.1% 1W"),
        ("R1218", "OIL_5V", "GND", "100k /1%"),
    ]:
        c.pins(r, {1: a, 2: b})
        c.value(r, val)
    c.pins("U1301", {1: "GND", 2: "GND", 3: "GND", 4: "IMU_INT1", 5: "+3V3", 6: "GND",
                     7: "GND", 8: "+3V3", 9: "IMU_INT2", 12: "+3V3", 13: "I2C_SCL", 14: "I2C_SDA"})
    c.pins("R1301", {1: "IMU_INT1", 2: "IMU_INT_MCU"})
    for ref, pin in [("U1301", 10), ("U1301", 11), ("D1202", 2), ("D1203", 2),
                     ("J1201", "A8"), ("J1201", "B8")]:
        key = (ref, str(pin))
        if not c.nets[key].startswith("unconnected-"):
            raise ValueError(f"{ref}.{pin} should be explicitly unconnected")
        c.checks += 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("netlist", type=Path)
    circuit = check(ET.parse(parser.parse_args().netlist))
    print(f"{circuit.checks} native circuit checks passed")
