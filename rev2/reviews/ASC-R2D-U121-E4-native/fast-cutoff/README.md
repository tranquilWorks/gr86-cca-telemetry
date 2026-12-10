# E4.10 power-stage trial

**Rejected.** A separate TLV9020-Q1 cutoff comparator and two 220 nF enable-bias capacitors improved restart behavior. All 32 protected-input tests recovered. At the higher initial load, 22 of 132 local tests missed 4.90 V. Across the issued matrix, 446 of 4,512 operating rows failed. All 256 timing-row voltage screens passed, and all 16 hard-connected-bank controls failed as expected. Two of eight slow brownouts fell below 4.90 V before shutdown. [Local tests](evidence/local.csv) · [Issued matrix](evidence/issued.csv.gz) · [Protected MAIN](evidence/main.csv) · [Brownouts](evidence/brownout.csv)

A brief interruption can leave the bias capacitors charged. In that state the passive circuit provides no guaranteed hold time when the auxiliary supply returns. E4.11 uses a reset supervisor that starts a new qualification interval after a qualifying supply dip. [Bias-capacitor corner cases](evidence/bias-hold.csv) · [E4.11](../reset-monitor/README.md)

This archive contains the rejected schematic and its KiCad 9 libraries. Its power circuitry is identified by the native contract. The local footprints were loaded again using KiCad 9. [Schematic delta](schematic-delta.zip) · [Power components](evidence/power-parts.csv) · [Connectivity](power-contract.json)
