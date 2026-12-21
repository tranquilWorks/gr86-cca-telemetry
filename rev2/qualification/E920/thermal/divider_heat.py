"""Upper heat estimates at the three issued high-resistance ladders."""
# Carry the 4500 ppm high-arm adverse beside full temperature and
# initial terms. The low arms retain the installed 2000 ppm bound.
TOP=33200.*(.0005+.000625+.0045)+.30
TRIM=10000.*(.0001+.00025+.002)+.05
PLTU=100000.*(.0001+.00025+.0045)+.30
FOOT=14.3*.0125+.05
UV=16./(43200.-TOP-TRIM)+50.e-9
MON=16./(120014.3-PLTU-2.*TRIM-FOOT)+.2e-6
REF=3.46/(53200.-TOP-2.*TRIM)+.2e-6


def powers():
    # Upper ends are deliberately crossed with the largest branch
    # current. Independent transient pulse capability still needs checking.
    return dict(R133=UV**2*(33200.+TOP),R185=UV**2*(10000.+TRIM),
                R812=MON**2*(100000.+PLTU),R819=MON**2*(10000.+TRIM),
                R813=MON**2*(10000.+TRIM),R821=MON**2*(14.3+FOOT),
                R814=REF**2*(33200.+TOP),R820=REF**2*(10000.+TRIM),
                R815=REF**2*(10000.+TRIM))
