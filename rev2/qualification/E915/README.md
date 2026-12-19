# GR86 Rev 2 • E9.15 order review

**HOLD both 25-board lots.** The physical board remains **E9.13**. U121 loses current margin on the issued build. The best trial fixes the sampled normal-current cases but fails the ramp and restart review. No fitted changes, order, supplier upload or release.

| Start here | Decision |
|---|---|
| [Results and remaining actions](../../reviews/B3-E9/3747ddd/RESULTS.md) | Design and supplier gates remain open before I01 approval. |
| [Power comparison](power/README.md) | Six combinations, 259 cases, 1,606 phase windows. No experimental BOM is authorized. |
| [Held physical package](../E914/preferred-25-HOLD.zip) · [21 sheets](../E914/package/review/E913-HOLD-schematics.pdf) · [24-page board review](../E914/package/review/E913-HOLD-visual-review.pdf) | The sealed package is the single physical reference for review. Its older inspection and RFQ references are superseded here. Keep all restrictions. Do not upload. |
| [Manufacturing evidence](manufacturing/README.md) · [Unsent RFQ](manufacturing/RFQ.md) · [I01 gates](manufacturing/SIGNOFF.md) | JLCPCB sources and fits 366 positions including C407 and solders all four J1201 stakes. Owner fits only U401 PA1616D. No out-of-channel purchases. |
| [Operator traveler](operator/TRAVELER.md) · [Capture instructions](operator/SEQUENCE.md) | E9.15 inspection on E9.13 hardware. Blank electrical checks, full pre-boot proof, station shutdown, fresh loaded recording and independent acceptance. |
| [Verification](VERIFICATION.md) · [SHA-256 inventory](SHA256SUMS) | Run `python3 -B tools/verify.py` here. A successful check grants no authority. |

All inherited restrictions, unclosed physical gates and lot-specific approvals still apply. An approved design or process change requires a new reconciled package and the affected checks before either lot.
