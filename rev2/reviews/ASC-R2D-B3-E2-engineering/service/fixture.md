# Two-channel calibration and interrupted commissioning

Dock one identified board on an isolated bench, disconnect vehicle power and unplug the pressure sensor. Use a current-limited supply. Isolate the source and measuring front ends as required by their manuals. Establish one return at the local connector. AWG LO terminals may be common or earth-referenced. Verify continuity, polarity, instrument grounding and the absence of a second supply on either DUT node before power-up. Enroll the DMM/switch and dual-channel DC source by their full *IDN? replies, including serial numbers. Record the calibration certificates, DMM range, loading, uncertainty and fixture check date in the unit traveler.

Use a 34972A DMM with voltage multiplexer in slot 1, and a 34903A actuator in slot 2 with the programmed NO contact. Feed AWG channel 1 to the disconnected sensor-signal pin referenced to its local return. The signal input draws current through the board divider. Channel 2 drives the fixture's **20.0 kΩ, 0.1%** series resistor and a pogo to R1402 pad 2 (EXC_FB). Use TP505 or the selected connector excitation pin and its return for the EXC meter channel. Never connect an external voltage supply across the active excitation output. The fixture alters the existing TPS63070 feedback current. Probe first at high impedance, with the injection branch physically open. Verify on the first article that the pogo lands repeatably and neither extreme produces oscillation, overshoot or a latched fault. Scope a step in either direction and a release under rated fixture loads.

The 34903A uses latching contacts. Put a separate, de-energize-to-open contact in series with the feedback pogo, driven by the dock interlock/watchdog. Undocking, host/instrument power loss or loss of the watchdog must open the injection path. Qualify the physical interlock by disconnecting power while commanded on. At entry the program disarms both sources and opens the programmed relay. It closes and reads back that contact for EXC. On success it verifies the contact is open and reads the restored excitation. A failed run stays in the uncommissioned job. Reset the physical interlock and inspect the fixture before repeating it. [Keysight actuator description](https://helpfiles.keysight.com/BenchVueSoftware_HDML5HelpFiles/DAQApp/English/Content/Module%20Information/34903A.htm)

For an enrolled production fixture add a `cal_fixture` object to station.json. Example SCPI topology, with instrument addresses and identity fields to be filled from the bench:

```json
{
  "cal_fixture": {
    "meter": {"host": "DMM_HOST", "port": 5025, "idn": "EXACT_DMM_IDN"},
    "source": {"host": "AWG_HOST", "port": 5025, "idn": "EXACT_AWG_IDN"},
    "channels": {"SIG": 101, "EXC": 102},
    "feedback_relay": 201,
    "expanded_uncertainty_V": 0.0015
  }
}
```

Replace the illustrative uncertainty with the measured expanded uncertainty for this connection. Use a Keysight 33500B-series dual-channel DC-capable source, high-impedance output setting, and verify the instrument command sequence on the enrolled instruments. The host holds SIG at 0.50/4.50 V and EXC at 4.915/5.085 V. The DMM measures actual connector voltage. Three additional levels per channel give independent residual checks. Each endpoint pair must span ≥0.100 V in the firmware's own ADC readback. Each worst interior residual plus expanded uncertainty must be ≤0.025 V. The station restores normal excitation and verifies nonvolatile calibration after a power cycle. Reconnect the real sensor before pressure or in-vehicle tests. The station's manual calibration path is available to engineering. Use the enrolled automated fixture for low-touch production.

On an interrupted first flash retain the original private factory receipt, station state and traveler directory, including backups and the separate commissioned record. Re-enter the same station, image, board serial, original ROM MAC and receipt. Run `python3 tools/service.py blank SERIAL PORT --station station.json --travelers travelers --resume-from travelers/ORIGINAL.factory-recovery.json`. A correct partial image can be reprogrammed up to two times. After full verification only calibration and functional work resume. A foreign receipt, an inconsistent flash or an exhausted retry count goes to bench rework with the flash retained. Do not delete state to force a previously used board through blank commissioning.

