# E9.21 resume point

**Branch `design/asc-r2d-e921-self-audit` · first article, A and B HOLD.** Parent `b2633a59`. E920 issue 257 frozen. The candidate lives in [E921](../../../qualification/E921).

- First software milestone. Source manifest `6fd3628fe62e5d35`. Two builds each gave identical logger `9e9078593c33ac52` and BOX `5acf9449717c2747` app digests. Bench sender `b52199b5acd20c46` is a separate device. No programming. 16 recorder drivers and the three modes passed locally.
- Control at 1,880 ms showed healthy after read EIO. The corrected worker reports fault 7, errno 5 and socket off. Healthy read still returns the prior bytes. Replayed 48 [read cases](../../../qualification/E921/recorder/read-faults-HOLD.csv). A missed degradation now expires locally at both witness times. Phone-origin acquisition age still needs evidence.
- All 217 listings refreshed Dec 26. Unchanged BOM public estimate $256.63 separate or $220.76 pooled per board. All 217 lack current approved quotes. L121 buying disabled. No inputs to price U401 or landed assembly yet. Check the two 1 kΩ reductions first.
- E920 reference misses remain open including U801 −35.235 mA and −4.263 mV, U1401 −164.106 mA and F101 −237.80 mA. No credit for unbuilt alternatives. All 16 physical gates open.
- Resume from the repository root with `cd rev2/qualification/E921 && python3 -B recorder/read_faults.py && python3 -B recorder/dash_probe.py && bash dash-link/check.sh`. Next implement the sourcing and electrical decisions, correct A03/A08/I05, bind the final production images and run both clean reviews per [assignment](PERSISTENT.md).
