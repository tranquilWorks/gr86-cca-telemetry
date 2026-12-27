"""Compile-check the active Rev1 firmware assignments against the original proposal and SD-B pin exchange."""
import csv
from pathlib import Path
import subprocess

REV1 = Path(__file__).resolve().parents[1]
CONTRACT = REV1.parents[1] / "docs/engineering/rev1/proposal/gpio_assignment.csv"
BINDINGS = {
    "ETH_FREQ": "board::flexFrequency", "CAN1_RX": "board::canRx", "CAN1_TX": "board::canTx", "CAN1_STB": "board::canStandby",
    "GPS_PPS": "GPS_PPS_GPIO", "GPS_RX": "board::gpsRx", "GPS_TX": "board::gpsTx",
    "ADC_DRDY_N": "board::adcReady", "IMU_INT1": "board::imuInt1", "I2C_SDA": "board::sda", "I2C_SCL": "board::scl",
    "CAN2_SPI_MOSI": "board::can2Mosi", "CAN2_SPI_SCK": "board::can2Clock",
    "CAN2_SPI_MISO": "board::can2Miso", "CAN2_CS_N": "board::can2Cs", "CAN2_INT_N": "board::can2Int",
    "PORT_FAULT_N": "board::portFaultN", "CORE_RAILS_GOOD": "board::coreRailsGood",
    "USB_VBUS_VALID": "board::usbVbusValid", "RS485_TX": "board::rs485Tx",
    "RS485_RX": "board::rs485Rx", "RS485_DE": "board::rs485De",
    "SD_CLK": "board::sdClock", "SD_CMD": "board::sdCommand", "SD_D0": "board::sdData0",
    "SD_PWR_EN": "board::sdEnable", "SD_CD_N": "board::sdDetectN", "SD_LATCH_OK": "board::sdArmed",
}


def main():
    with CONTRACT.open(newline="") as source:
        rows = list(csv.DictReader(source))
    pins = {row["Signal"]: int(row["GPIO"]) for row in rows}
    if len(rows) != len(pins) or len(rows) != len(set(pins.values())):
        raise ValueError("Multiple assignments for the same GPIO or signal")
    # SD-B exchanges the two module pads. Check what the superseded table assigned
    # before applying the board effectivity change to the compile-time contract.
    if (pins["SD_D0"], pins["SD_CD_N"]) != (10, 41):
        raise ValueError("Review the SD-B delta against the original GPIO assignment")
    pins["SD_D0"], pins["SD_CD_N"] = pins["SD_CD_N"], pins["SD_D0"]
    # Rev 2 E9.22 drives the LED from U601 P7. GPIO47 now reads the latch.
    if pins.pop("STATUS_LED") != 47:
        raise ValueError("Review the GPIO47 latch assignment")
    pins["SD_LATCH_OK"] = 47
    checks = ['#include "config.h"', '#include "src/board.h"']
    checks.extend(("static_assert(board::pcbProfile == 7);", "static_assert(board::harnessContract == 2);"))
    for signal, constant in BINDINGS.items():
        checks.append(f'static_assert({constant} == {pins[signal]}, "{signal}");')
    subprocess.run(["c++", "-std=c++17", "-Werror", "-fsyntax-only", "-I", str(REV1 / "cca_telemetry"),
                    "-x", "c++", "-"], input="\n".join(checks), text=True, check=True)
    print(f"{len(BINDINGS)} firmware GPIO bindings match the E9.22 board contract")


if __name__ == "__main__":
    main()
