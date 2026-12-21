"""Cycle evidence for initial, retry and routine socket measurements."""

SD_TIMING = """For every A01 cycle and routine startup retain the calibrated J801
scope traces with the original packet receipt. Add an ordered array
`bus.socket` to the startup packet. Supply exactly one object for every
attempt with an access, including failed initialization. Record the attempt
number in `attempt`. Use absolute integer microseconds on the cycle clock
for `off_us` (start of confirmed discharge), `t10_us`, `v05_us`
(first 0.5 V crossing), `t90_us`, `stable_us` (last entry into valid
supply), `through_us` (end of continuous valid coverage), and `cmd_us`
(first command start). Decode the first command at the socket and enter
its integer `cmd_index` and `cmd_arg`. Both must be zero. Include integer `off_max_mv` through enable,
`min_mv` and `max_mv` from stable through coverage, and positive
`error_mv` covering all voltage errors. Include `rising_ns`, the first
75 successive rising edges in absolute integer nanoseconds at the socket,
and positive `edge_error_ns` bounding each relative edge error. Set `monotone` and `cmd_high` to JSON true only after checking
the entire rise and the complete CMD-high preamble. Include
threshold uncertainty in the common clock error. Count full periods before
the first command with CMD held high. Preserve raw data to establish that
no earlier traffic or voltage interruption was omitted.

Require at least 1 ms below 0.5 V before enable, off through enable at
or below 0.30 V, a 0.5 V to stable ramp of 0.1–35 ms, at least 20 ms
of uninterrupted 2.7–3.6 V before activity and at least 110 ms from
enable to access. Require 74 complete clocks from 100 to 400 kHz at
J801. Hold through at least first data sync or the end of an abandoned
attempt. Guard the bounds for measurement errors. Record switch enable
to 90% and 10% to 90% separately. Neither establishes valid VDD.
See [SD Physical Layer Simplified 5.10, §6.4.1](https://www.sdcard.org/cms/wp-content/themes/sdcard-org/dl.php?f=Part1_Physical_Layer_Simplified_Specification_Ver5.10.pdf#page=192).
Keep the separate off-time, contact, discharge, no-rebound and five-second
recovery requirements. A missing channel, non-monotone rise, truncated
capture, unknown clock count or uncalibrated error leaves the unit on HOLD."""
