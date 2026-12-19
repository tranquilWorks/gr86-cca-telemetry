"""Reconstruct the rejected early E9.12 buck trials before work on the main fuse.
The sealed E9.11 control has its own independent replay. All values here use SI units.
"""
from power import retrofit
from results import require


def prior(v,proposal=None):
    require(round(1e6*v['C131'])==200 and v["R121"]==23700,"combined C131+C136")
    q=dict(v,legacy=True,C401=22*1.e-6,C1401=10*1.e-6,R121=32000,R124=47000,R132=10000,R134=10200,R137=220,
           R129=22000,R122=1330,R123=15800,L121=15e-6,DCR_max_25C_ohm=.028,
           C125=2.2e-9,C126=560e-12,C131=440e-6,C136=220e-6,C103=10e-6,C129=10e-6,C102=10e-9,
           Irms_A=9,Isat_A=12.5)
    if proposal:
        require(proposal in (120,220),"bias")
        q.update(R121=34800,R124=43200,R132=2200,R134=10000,R137=proposal,C102=4.7e-9)
    return q


def earlier_model(work,pilot):
    # Reproduce the exact prior sensitivities. No change to rail, shunt or timing limits.
    old=work/"power"/("proposal.py" if pilot else "intermediate.py")
    old.write_bytes((work/"power/model.py").read_bytes())
    retrofit(old,"sign*.005200","sign*.009200",2)
    if not pilot:
        retrofit(old,"n('RA_sign')*.009200","n('RA_sign')*.033000")
    retrofit(old,"sign*.0092)","sign*"+(".028)" if pilot else ".033)"))
    retrofit(old,"sign*.010)]","sign*"+(".028)]" if pilot else ".033)]"))
    retrofit(old,"n('CA_sign')*.024)","n('CA_sign')*.014)")


def remote(v):
    return dict(v,legacy=True,C401=22*1e-6,C1401=10*1e-6,L121=5.6e-6,
                DCR_max_25C_ohm=.010,Irms_A=12,Isat_A=23,R121=22100,R124=8250,R122=22100)


def switch_layout(values,old):
    """Replay the last remote layout and restore the fitted values on the next call."""
    if old:
        require((round(values["C401"]*1e6),round(values["C1401"]*1e6))==(10,22),"local pair")
        values.update(remote(values))
    else:
        require(values.pop("legacy") and (round(values["C401"]*1e6),round(values["C1401"]*1e6))==(22,10),"pilot pair")
        values.update(C401=10*1e-6,C1401=22*1e-6,L121=6e-6,DCR_max_25C_ohm=.00943,Irms_A=12,
                      Isat_A=14,R121=23700,R124=8450,R122=22000)
