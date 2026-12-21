"""Selected E9.20 component, rail and charge allocations."""
CT_PF=9400.
CT_MPN="GRM1885C1H472JA01D"
CT_TOL=.06
WAIT_MS=110.
SOCKET_WAIT_MS=150.
DWELL_MS=20.
OFF_MS=140.
CFF_PF=330.
# CORE_RAILS_GOOD loading, SD switch and logic decoupling are checked in pins.py.
MUX=True
EXTRA_CAP=.5
PROTECTION_A=.003
R175_K=25.5
FSW_KHZ=15770./R175_K
FMIN=490.
FMAX=775.
BLEED_MAX_A=4e-6
# Direct source plus bus, excluding the switched SD domain.
C_MAX=161.94+1.56*(EXTRA_CAP+(CT_PF+CFF_PF)*1.e-6)
C_STRESS=197.34+1.56*(EXTRA_CAP+(CT_PF+CFF_PF)*1.e-6)
# R153 100 mΩ and R177 33 mΩ. Includes an additional inter-pad allowance.
LINK=.133
LINK_MAX=.146
LINK_MIN=.120
PG_LEAK_UA=.30+10.55+(6. if MUX else 0.)
# Already includes the 10 mA current uncertainty once.
V5_FIXED=.027+.055+.008+.010
V5_FULL=V5_FIXED+.022606+BLEED_MAX_A+.085*5.10/(.80*4.65)
