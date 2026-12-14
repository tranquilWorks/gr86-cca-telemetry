#pragma once

// Integrated Rev1, ESP32-S3-WROOM-1-N8R2 (quad PSRAM).
namespace board {
// The base population omits J705 and its display power stage.
#ifdef GR86_FULL_DISPLAY
constexpr bool wiredDisplay = true;
#else
constexpr bool wiredDisplay = false;
#endif
constexpr unsigned pcbProfile = wiredDisplay ? 5 : 6;
constexpr unsigned harnessContract = 2;
constexpr int flexFrequency = 1;
constexpr int canRx = 4, canTx = 5, canStandby = 15;
constexpr int gpsRx = 18, gpsTx = 17;
constexpr int adcReady = 6, imuInt1 = 7, sda = 8, scl = 9;
constexpr int can2Mosi = 11, can2Clock = 12, can2Miso = 13, can2Int = 14, can2Cs = 40;
constexpr int portFaultN = 37, coreRailsGood = 48;
constexpr int sdClock = 39, sdCommand = 38, sdData0 = 41;
constexpr int sdDetectN = 10, sdEnable = 42;
constexpr int statusLed = 47, usbVbusValid = 2;
constexpr int rs485Tx = 35, rs485Rx = 36, rs485De = 21;
constexpr char settingsNamespace[] = "cca_rev1";
}
