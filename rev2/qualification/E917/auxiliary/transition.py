"""Independent SPICE checks of the bypass, reset release and rapid loss."""
from itertools import product
from storage import integration
from report import require


def deck():
    lines=["E917 Q155 handoff and U153 cutoff challenge",
           ".options method=gear reltol=1e-6 abstol=1e-12",
           ".model pm PMOS (LEVEL=1 VTO=-.5 KP=7 RD=.025 RS=.025 IS=1e-13)",
           ".model rst SW (RON=500 ROFF=1e10 VT=.5 VH=.1)"]
    names=[]
    settings=[
        (100000, 1.0, 0., .0),
        (100000, 1.0, 1.0, .020),
        (100000, 1.0, .005, .005),
        (100000, 1.0, .005, .020),
        (10000, 1.0, .005, .020),
        (4700, 1.0, .005, .020),
        (100000, 1.0, .005, .020),  # U155 has released
        (100000, 1.0, .005, .020),  # U155 remains asserted
    ]
    for i,(r,edge,lag,jump) in enumerate(settings):
        t=.001*(edge+lag)
        # U202 open drain, no C203, ESP pad 20 pF as a sensitivity.
        if i<6:
            driver=[f"R172x{i} raw{i} gate{i} {r}"]
        else:
            driver=[f"R172x{i} rail{i} gate{i} {r}",f"S155x{i} gate{i} 0 gs{i} 0 rst",
                    f"Vgs{i} gs{i} 0 {0 if i==6 else 1}"]
        lines.extend([f"Vctl{i} en{i} 0 PWL(0 1 1m 1 1.0001m 0)",
            f"Vrail{i} rail{i} 0 PWL(0 3.35 {t} 3.35 {t+1e-6} 3.29 {t+20e-6} 3.29",
            f"+ {t+21e-6} {3.35+jump} {t+28e-6} {3.35+jump} {t+30e-6} 3.35)",
            f"R201x{i} rail{i} cpu{i} 10k",
            f"R203x{i} cpu{i} raw{i} 1k",
            f"Cpin{i} cpu{i} 0 20p",
            f"S202x{i} raw{i} 0 en{i} 0 rst",
            *driver,
            f"Cgs{i} gate{i} tap{i} 2n",
            f"Cgd{i} gate{i} cell{i} .4n",
            f"R158x{i} rail{i} met{i} 4.468",
            f"Vmet{i} met{i} tap{i} 0",
            f"R168x{i} tap{i} 0 990",
            f"M155x{i} cell{i} gate{i} tap{i} tap{i} pm W=1u L=1u",
            f"R171x{i} tap{i} cell{i} 319.11",
            f"Resr{i} cell{i} loss{i} .018",
            f"Vcharge{i} loss{i} core{i} 0",
            f"C206x{i} core{i} 0 544u",
            f"Ileak{i} cell{i} 0 428.4u",
            f".meas tran ca{i} MAX i(Vcharge{i}) FROM=.995m TO=3.1m",
            f".meas tran hi{i} MAX i(Vmet{i}) FROM=.995m TO=3.1m",
            f".meas tran lo{i} MIN i(Vmet{i}) FROM=.995m TO=3.1m",
            f".meas tran cpu{i} WHEN v(cpu{i})=2.5125 RISE=1",
            (f".meas tran gate{i} WHEN v(gate{i})=2.98 RISE=1" if i<6 else
             f".meas tran gate{i} FIND v(gate{i}) AT=1.028m")])
        names += [k+str(i) for k in ("ca","hi","lo","cpu","gate")]
    return "\n".join(lines+[".tran .25u 3.2m 0 .25u",".end",""]),names,settings


def study(spice,write):
    definition,names,settings=deck()
    digits=integration("handoff",definition,names,spice,write)
    if digits is None:
        return
    controls=[]
    for i,_ in enumerate(settings):
        row={key:digits[key+str(i)] for key in ("ca","hi","lo","cpu","gate")}
        controls.append(row)
        print("handoff",i,row)
    require(controls[0]["ca"]<.0005 and controls[1]["ca"]<.0005
            and controls[3]["ca"]>.0005 and controls[3]["hi"]>.005
            and controls[6]["hi"]+.0005<.005 and controls[6]["ca"]+.00005<.0005
            and controls[7]["ca"]>.0005,"transition witnesses")

def shutdown_deck():
    lines=["E917 U153 cutoff and PMOS discharge check",
           ".options method=gear reltol=1e-6 abstol=1e-12",
           ".model pm PMOS (LEVEL=1 VTO=-.9 KP=7 RD=.025 RS=.025 IS=1e-13)",
           ".model shed SW (RON=.001 ROFF=1e10 VT=.5 VH=.01)",
           ".model shunt SW (RON=.750 ROFF=1e10 VT=2.5 VH=.001)",
           ".model u153 SW (RON=.05 ROFF=1e10 VT=.5 VH=.01)",

           "Vrail supply 0 3.46",
           "Vrun en 0 PWL(0 1 .99999m 1 1m 0)",
           "Vdisc disc 0 PWL(0 0 1.00001m 0 1.00002m 1 5.200m 1 5.201m 0)"]
    names=[]
    # No external load or Q154 re-enable. R154 and reverse leakage
    # remain after the discharge gate loses drive at 4.2 ms.
    samples=[(50,816,50,4.418),(150,816,50,5.731),
             (150,1432.08,50,5.731),(300,1432.08,50,5.731),(330,1432.08,50,5.731),
             (50,816,50,4.418),(150,816,50,5.731),(150,1432.08,50,5.731),
             (150,816,50,5.731),(150,544,50,5.731),(330,1432.08,50,5.731)]
    for i,(local,c,us,r) in enumerate(samples):
        # Keep the first five pre-shunt controls. Then challenge
        # strong gate drive late, early loss, partial and hot startup.
        shunt=4.05 if i>=5 else 0.
        if i==8:
            shunt=1.
        weak=0. if not shunt else 2.60
        on=1.150
        stop=on+max(shunt,.01)
        lines.extend([f"Ven{i} ctl{i} 0 PWL(0 1 {1000+us-.01}u 1 {1000+us}u 0)",
            f"Ssrc{i} supply src{i} en 0 shed",
            f"Clocal{i} src{i} 0 {local}u",
            f"R154x{i} src{i} 0 1033",
            f"Vdr{i} dr{i} 0 PWL(0 0 {on-.00001}m 0 {on}m {weak} {stop}m {weak} {stop+.00001}m 0)",
            f"Sdis{i} src{i} q{i} {'dr' if i>=5 and i!=8 else 'disc'}{i if i>=5 and i!=8 else ''} 0 shed",
            f"S156x{i} bleeder{i} 0 dr{i} 0 shunt",
            f"R173x{i} cell{i} draind{i} 4.982",
            f"Vsh{i} draind{i} bleeder{i} 0",
            f"R165x{i} q{i} 0 {r}",
            f"R172x{i} src{i} gate{i} 103.3k",
            f"B155x{i} ctl155x{i} 0 V=.5+.5*tanh((3.116-v(tap{i}))/.001)",
            f"Rlat{i} ctl155x{i} det{i} 30k",
            f"Clat{i} det{i} 0 1n",
            f"Bsink{i} gate{i} 0 I=v(gate{i})*(1e-10+(.5+.5*tanh((v(det{i})-.63)/.015))/150)",
            f"Cgs{i} gate{i} tap{i} 2n",
            f"Cgd{i} gate{i} cell{i} .4n",
            f"S153x{i} src{i} out{i} ctl{i} 0 u153",
            f"Coff{i} out{i} 0 100p",
            f"Csn{i} tap{i} 0 22p",
            f"Brev{i} out{i} src{i} I=11u*(1-v(ctl{i}))",
            f"R158x{i} out{i} met{i} 4.418",
            f"Vmet{i} met{i} tap{i} 0",
            f"R168x{i} tap{i} 0 1002.5",
            f"M155x{i} cell{i} gate{i} tap{i} tap{i} pm W=1u L=1u",
            f"R171x{i} tap{i} cell{i} 340.89",
            f"Resr{i} cell{i} core{i} .018",
            f"C206x{i} core{i} 0 {c}u",
            f".meas tran lo{i} MIN i(Vmet{i}) FROM=1m TO=1.05m",
            f".meas tran hi{i} MAX v(src{i}) FROM=5.2m TO=141m",
            f".meas tran cell{i} FIND v(core{i}) AT=141m",
            f".meas tran flush{i} FIND v(core{i}) AT=5.2m",
            f".meas tran pk{i} MAX i(Vsh{i}) FROM=1m TO=5.2m",
            f".meas tran heat{i} INTEG par('v(cell{i})*i(Vsh{i})') FROM=1m TO=5.2m"])
        names += [k+str(i) for k in ("hi","lo","cell","flush","pk","heat")]
    return "\n".join(lines+[".tran 5u 141m 0 5u",".end",""]),names,samples


def post(spice,write):
    definition,names,samples=shutdown_deck()
    d=integration("shutdown",definition,names,spice,write)
    if d is not None:
        for i,(local,c,us,r) in enumerate(samples):
            print("cutoff",i,{key:d[key+str(i)] for key in ("hi","lo","cell","flush","pk","heat")})
            require((d["hi"+str(i)]<.3)==(local<=300),"4.2 ms shutdown control")
            if i in (5,6,7,9):
                require(d["flush"+str(i)]<2.583 and d["cell"+str(i)]<2.583 and
                        0<d["pk"+str(i)]<.784 and 0<d["heat"+str(i)]<.009,"discharge challenge")
            if i==8:
                require(d["flush8"]>2.583,"short flush witness")
            if c<=816:
                require(d["cell"+str(i)]<3.2,"retained charge at restart")
