# Trial 117 • archived power results

**Rejected circuit, both lots on HOLD.** The [rejection record](../auxiliary/CONTROL.md) identifies this board by hash and explains what the synchronized supply lost on a clock interruption. The [electrical nets](../checks/native.xml), [power terminal matrix](pwm-terminals-HOLD.csv), [transfer results](pwm-transfer-HOLD.csv), [pulse summary](pwm-summary-HOLD.csv), [clock-loss cases](pwm-sync-loss-HOLD.csv) and [overlap control](overlap-HOLD.csv) apply to that board. Do not combine their favorable margins with a different converter.

Use the [current regulator record](../../../buck/README.md) for the issued network. Run the [isolated replay](../auxiliary/replay.sh) from this archive for the superseded supply. Only the retained stages and explicitly identified historical controls are replay targets.
