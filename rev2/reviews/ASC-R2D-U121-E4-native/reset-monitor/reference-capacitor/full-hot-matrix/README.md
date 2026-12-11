# Issued voltage sweep on the hot, thinner four-layer stack

This sweep used the fully routed E4.24 PCB, with both input capacitors connected, 80% etched trace width, 18 µm via plating and half the current on each load branch. The regulator fixture assumes functional control connections. 4,768 of 4,768 operating and timing cases passed. All 16 hard-connected-bank controls failed the operating screen as expected. [All 4,784 rows](issued.csv.gz) · [Board hash and totals](summary.json)

The minimum regulated TP122 voltage was 4.907469 V (timing row 10). The maximum across the whole waveform was 5.093181 V (main row 1447). Acceptance is 4.90–5.10 V. [Both limiting input decks, outputs and logs](limiting-decks.zip) · [Full sweep replay](../../replay/ground_issued.py)

Every accepted solver time step was screened. The lowest regulated shunt current was 0.499180 mA (timing row 133) against the 0.120 mA limit. The archive also contains that deck and its output summary. The full current and voltage behavior of a physical board remains subject to measurement.

All six limiting-case repeats also passed at maximum steps of 0.375 and 0.1875 µs. [Refined extrema](fine.csv) · [Decks, samples and logs](fine-samples.zip)
