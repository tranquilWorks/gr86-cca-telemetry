# GR86 R2D BASE-2 engineering review

The firmware and serial station are ready for independent review. Both production lots remain on hold while the regulator is verified against startup, low-line and load-step cases. The first article still needs physical measurements.

- [Rebuilt firmware, flash station and host tests](BASE-2-firmware-and-station.zip)
- [First-article checks and proposed fixes](HUMAN-REVIEW.md) and [serial traveler](first-article.csv)
- [Supplier instructions](supplier-instructions.md)

The 22 µF C128 trial passed all 13,632 normal cases and all 2,048 brownout cases. One crossed-silicon load release rose to 5.102782 V against 5.100 V. The evidence includes the exact CAD, all case results and four timestep replays. [22 µF trial and captured regressions](trials/22uF-brownout-and-unload.zip)

The 47 µF revision passed all 192 load-release phases. Fifteen low-input cases fell below the 12 mV feedback-ripple requirement at 0.99 A. This trial remains on hold. [47 µF CAD and low-line results](trials/47uF-low-line-feedback.zip)

The 33 µF revision corrected all 15 low-line cases and passed all 2,048 brownout tests. Four additional tolerance tests reached 5.10055–5.10110 V. This complete package is available for independent review while engineering continues. Ordering remains on hold. [33 µF editable CAD, manufacturing outputs and full verification](trials/33uF-full-engineering-review.zip)
