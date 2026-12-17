"""Scalar sensitivity only. Use the full power models for engineering acceptance."""
def rail(e, drift):
    # E9/tools/sense.py setpoint with explicit R155 tolerance and drift.
    upper = 11800 * (1 + e*drift)
    lower = 4990 * (1 - e*.0006) + (.05 if e < 0 else 0)
    return (1 + e*.015)*(1 + upper/lower) + e*100e-9*upper

for scenario, tol in [
        ("original 10 ppm/K",.002),
        ("substitution 25 ppm/K",.0035),
        ("25 ppm/K plus 0.05% and 0.01 ohm",.0035+.0005+.01/11800),
        ("25 ppm/K plus 0.50% and 0.05 ohm",.0035+.005+.05/11800)]:
    hi=rail(1,tol)+.030
    print(f"R155 {scenario}: low DC {rail(-1,tol):.6f} V, high with ripple {hi:.6f} V, margin {(3.46-hi)*1000:.3f} mV")
print(f"R165 worst initial resistor-only power {3.46**2/(4.7*.99):.3f} W")

# TPS63070 nominal feedback. Isolate R1404. Other components are ideal here.
def exc(r):
    return 0.8*(1 + (4990+360)/(1000+r))

for ppm in (10,25):
    error = .001 + 100*ppm/1e6
    shift = 1000*max(abs(exc(14.3*(1+s*error))-exc(14.3)) for s in (-1,1))
    print(f"R1404 alone at {ppm} ppm/K: maximum shift {shift:.4f} mV, 100 K excursion")
