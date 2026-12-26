# E9.21 observer and BOX roles · HOLD

The [issued display](../images/README.md) is the only BOX image for optical acceptance. Its six-channel PHONE mode shares the receiver in [the observer](stage.py). Use that mode for the original PHASE and A06 trace comparisons. The separate GR86RX10 instrumented build measures internal decisions and observer overhead only. It has no Monitor or eight-channel route. Never install it as the product, use it to claim a visible frame, or interchange it with the spare S3 sender.

Rebuild from E921 with the [image toolchain](../../E920/VERIFICATION.md) and new private output paths outside the repository.

~~~sh
bash characterize/build.sh "$work/observer-a"
bash characterize/build.sh "$work/observer-b"
cmp "$work/observer-a/profile.json" "$work/observer-b/profile.json"
cmp "$work/observer-a/observe.ino.bin" "$work/observer-b/observe.ino.bin"
~~~

The [profile](profile.json) pins all eight sources, the application, partition table and embedded ELF digest. Two clean builds reproduced application SHA-256 `9c4a286e439a21253a03d4970592e269e38edf31437d3472e51c468206282409`. The [station stage](../tools/native_stage.py) verifies the receiver and profile and replaces the historical observer identity in scratch before inspection.

Retain the [trace protocol, captures and checks](../../E9/bench/first-article/trace/README.md) and [six outages](../../E9/bench/first-article/trace/OUTAGES.md) in the staged [E9.21 procedure](../operator/SEQUENCE.md). Use this revision's files, receipts and target identities. Historical applications and historical build commands are controls. On the product acquire independent [three-mode captures](../display/EXPIRY.md) as well. No hardware work is authorized here.
