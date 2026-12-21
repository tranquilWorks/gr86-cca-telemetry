"""Selected E9.19 component, rail and charge allocations."""
CT_PF=9400.
CT_MPN="GRM1885C1H472JA01D"
CT_TOL=.06
WAIT_MS=90.
DWELL_MS=20.
OFF_MS=140.
CFF_PF=330.
MUX=False
EXTRA_CAP=.1 if MUX else 0.
# Direct source plus bus, excluding the switched SD domain.
C_MAX=161.94+1.56*(EXTRA_CAP+(CT_PF+CFF_PF)*1.e-6)
C_STRESS=197.34+1.56*(EXTRA_CAP+(CT_PF+CFF_PF)*1.e-6)
LINK=.10
LINK_MAX=.108
LINK_MIN=.092
PG_LEAK_UA=10.55+(6. if MUX else 0.)
# Already includes the 10 mA current uncertainty once.
V5_FIXED=.027+.055+.008+.010
V5_FULL=V5_FIXED+.022606+.085*5.10/(.80*4.65)
