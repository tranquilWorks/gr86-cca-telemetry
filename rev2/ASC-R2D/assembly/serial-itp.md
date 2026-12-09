# Blank-board programming and field service

Use a current-limited isolated supply, H2 loom, UART0 programming fixture with EN/BOOT control, USB CDC, a 250000-baud automatic-direction RS485 adapter, a terminated ACK-equipped SocketCAN fixture, calibrated voltage source and meter, GNSS signal/antenna and a sacrificial SD card. Keep the vehicle disconnected. Install U401 with the board unpowered. Inspect the module marking and bind the physical serial to its ROM MAC at enrollment. Record the instrument IDs and lot.

Create a private station JSON with keys `operator`, `fixture`, `meter`, `usb_port`, `rs485_port`, `isolated_can1` and `serials`. Each serial maps to `mac`, `board` (ASC-R2D), `module` (ESP32-S3-WROOM-1-N8R2), `harness` (H2) and `lot`. The adapter must support Linux termios2 BOTHER on this fixture. Use esptool 5.1.0 and zstd. Start from the repository root.

```sh
python3 rev2/ASC-R2D/tools/service.py blank SERIAL /dev/ttyUSB0 --station station.json --travelers travelers
python3 rev2/ASC-R2D/tools/service.py field SERIAL /dev/ttyUSB0 --station station.json --travelers travelers
```

The blank flow checks all 8 MiB for erased flash and compares full readback before calibration. Apply the two SIG and two EXC points to the selected connector using a common reference and input values measured with the calibrated meter. Keep sensor excitation healthy when driving SIG. Isolate the board's own feed before driving EXC. Sweep independent check points for each and enter the largest measured residual. For an approved per-serial pressure endpoint calibration use the existing procedure before final readback. Power-cycle for persistence.

Field service captures the existing device-bound calibration, validates the issued partition table and reads the two boot-selection sectors. It writes only the selected app slot, verifies the whole flash, reboots and compares CAL SHOW. A refusal identifies, for example, an unsupported partition table or pending OTA state. Recover interrupted field programming on an isolated service fixture from the same issued app, preserved NVS and a verified selector. Preserve the failed traveler.

The operator measures both supply rails and remote excitation and provides a GNSS fix. The program requests USB status, exchanges a polled RS485 request and sends a random challenge on the isolated CAN1 transmitter. Finish on the readable GR1 family from that run. The decoder verifies the checksum chain, source identity, calibrated oil, live challenge, GNSS fix/PPS and IMU. The traveler contains the numeric results and calibration readback. Attach the raw session, instrument captures and per-serial FA32 sheet. A controlled pressure standard, thermal chamber and vehicle are separate qualification equipment.

Host tests exercised blank and both app slots, NVS preservation, corrupted selection, a wrong image and changed partitions. Physical station qualification is pending. Run the entry point on one real serial and repeat with the isolated CAN lead unplugged. Retain both travelers and the raw files with an observed pass and a CAN1-specific failure before releasing the station for a lot.

When the approved calibration plan requires individual pressure endpoints, add a `pressure_calibration` object to that serial’s station entry. Supply the actual `approval_id`, reference `instrument`, `expanded_uncertainty_psi` and `endpoint_tolerance_psi`. The blank-board flow records both sealed-gauge reference measurements, rejects a point outside its guard band, sends CAL 0 and CAL 1, then checks that both saved points survive power cycling. Field updates verify the existing values. The independent low-to-high and high-to-low qualification sweeps still use FA29.
