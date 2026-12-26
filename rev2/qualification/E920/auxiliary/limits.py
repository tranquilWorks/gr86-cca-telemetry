"""Selected E9.20 component, rail and charge allocations."""
CT_PF=9400.
CT_MPN="C0603X472F5GACAUTO"
CT_TOL=.02
WAIT_MS=110.
SOCKET_WAIT_MS=150.
DWELL_MS=20.
OFF_MS=140.
R165_EACH=4.7
R165_ERROR=.08
SHUNT_LOW=.5*R165_EACH*(1.-R165_ERROR)
SHUNT_HIGH=.5*R165_EACH*(1.+R165_ERROR)+.75+.122
CFF_PF=220.
# CORE_RAILS_GOOD loading, SD switch and logic decoupling are checked in pins.py.
MUX=True
# Include even the 470 pF downstream of R814 as a direct bypass.
DIRECT=("C807","C808","C809","C813","C814","C815","C410","C1410","C1413","C1414")
# C1410 and C205 exchange bypass locations. C205 was already on
# the parent board. Count any earlier displaced sites only once.
EXTRA_CAP=.1*(len(DIRECT)+1)+.000470+.000027+.000033
PROTECTION_A=.003
R175_K=232.
FSW_KHZ=750.
FMIN=570.
FMAX=1090.
BLEED_MAX_A=4e-6
# Direct source plus bus, excluding the switched SD domain.
C_PHYSICAL=189.77+1.56*(EXTRA_CAP+(CT_PF+CFF_PF)*1.e-6)
C_MAX=C_PHYSICAL+6.49
C_STRESS=231.66+1.56*(EXTRA_CAP+(CT_PF+CFF_PF)*1.e-6)
# R153 100 mΩ and R177 33 mΩ. Includes an additional inter-pad allowance.
LINK=.133
LINK_MAX=.146
LINK_MIN=.120
PG_LEAK_UA=.75+.30+10.55+(8. if MUX else 0.)
# Already includes the 10 mA current uncertainty once.
V5_FIXED=.027+.055+.008+.010
V5_FULL=V5_FIXED+.022606+BLEED_MAX_A+.085*5.10/(.80*4.65)
