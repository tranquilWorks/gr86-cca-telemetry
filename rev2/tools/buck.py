"""Calculate ideal CCM ripple for the ASC-R2B protected 3.3 V supply."""
import csv
import itertools
import sys

writer = csv.writer(sys.stdout, lineterminator="\n")
writer.writerow(("case", "vin_V", "vout_V", "frequency_kHz", "L_uH", "load_A", "ripple_pp_A", "peak_A", "rms_A"))
def emit(label, vin, vout, frequency, inductance, load):
    ripple = vout * (1 - vout / vin) * 1000 / (frequency * inductance)
    writer.writerow([label, vin, vout, frequency, inductance, load,
                     f"{ripple:.6f}", f"{load + ripple/2:.6f}", f"{(load**2 + ripple**2 / 12)**.5:.6f}"])
emit("nominal", 5, 3.336449, 400, 6.8, .75)
# 20% material tolerance and an additional independent 20% L-drop screen.
# The resulting rows are conditional bounds over these inputs, excluding startup and shorts.
for vin, vout, frequency, inductance in itertools.product(
        (4.75, 5.25), (3.279860, 3.393206), (360, 440), (6.8*.8*.8, 6.8*1.2)):
    emit("screen", vin, vout, frequency, round(inductance, 4), .75)
