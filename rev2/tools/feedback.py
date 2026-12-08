"""DC setpoint bounds for the adjustable LM63615-Q1 and LM63625-Q1. Output the review CSV to stdout."""
import csv
import sys


def limits(part, temperature):
    resistance, tolerance, ppm = part
    error = tolerance + ppm * 1e-6 * abs(temperature - 25)
    return resistance * (1 - error), resistance * (1 + error)


top = (11800, .001, 10)
legs = {"ASC-H3": [(5050, .0001, 5)], "ASC-R2B": [(4990, .0001, 5), (60.4, .001, 25)]}
writer = csv.writer(sys.stdout, lineterminator="\n")
writer.writerow(("board", "ambient_C", "nominal_V", "worst_low_V", "worst_high_V"))
for board, leg in legs.items():
    nominal = 1 + top[0] / sum(part[0] for part in leg)
    for temp in (-40, 25, 105):
        rt_low, rt_high = limits(top, temp)
        lower, upper = zip(*(limits(part, temp) for part in leg))
        # TI adjustable reference at 0.985..1.015 V. Bound either leakage sign at 100 nA.
        low = .985 * (1 + rt_low / sum(upper)) - 100e-9 * rt_high
        high = 1.015 * (1 + rt_high / sum(lower)) + 100e-9 * rt_high
        writer.writerow((board, temp, f"{nominal:.9f}", f"{low:.9f}", f"{high:.9f}"))
