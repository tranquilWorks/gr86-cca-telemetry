# Issued voltage sweep on the hot, thinner four-layer stack

This sweep used the five-open E4.20 PCB, with both input capacitors connected, 80% etched trace width, 18 µm via plating and half the current on each load branch. The regulator fixture assumes functional control connections. 4,624 of 4,768 operating and timing cases passed. All 16 hard-connected-bank controls failed the operating screen as expected. [All 4,784 rows](issued.csv.gz) · [Board hash and totals](summary.json)

The minimum regulated TP122 voltage was 4.918449 V (timing row 14). The maximum across the whole waveform was 5.102402 V (main row 4114). Acceptance is 4.90–5.10 V. [Both limiting input decks, outputs and logs](limiting-decks.zip) · [Full sweep replay](../../replay/ground_issued.py)

The smaller limiting-case sweep missed 144 startup overshoots. All 144 settled inside the window after startup. Track the entire-waveform peak independently of the regulated minimum on the next board.
