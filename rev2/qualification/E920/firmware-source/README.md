# E9.20 logger source · engineering hold

The [source inventory](firmware/rev1/SOURCE_MANIFEST.json) identifies the profile 7 H2 logger and the pinned build options. Start with the [isolated build and package comparison](../images/README.md). Use [host fault injection and recovery](../recorder/README.md) to replay power loss, terminal media faults, logging gaps, status reporting and the first transaction of each SD mount. The [firmware history](firmware/rev1/README.md) and [record format](firmware/rev1/RECORDING.md) retain the earlier Rev1 context. References to the original project tree describe its historical layout.

Use the [pinned build script](firmware/rev1/build.sh) to link and verify the SD phase correction. The [clock controls](../recorder/README.md#sd-clock-controls) explain the divider readback, unsupported toolchain gate and physical timing limits.

The logger supports an externally withdrawn GPIO48 signal and GPIO10 card detection. Validity checks cannot stop in-flight electrical activity. Keep both lots on hold until the candidate hardware, absorbed energy, signal isolation, actual startup and recovery timing and independent acceptance evidence have been reviewed.
