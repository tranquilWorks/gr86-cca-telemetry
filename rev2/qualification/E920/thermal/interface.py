"""Reversible case contacts and thermal qualification thresholds, all on HOLD.

Henkel 6000ULM 40 mil at 10, 20 and 30% deflection. Use the
measured specific impedance, not free-air conductivity. Add unknown
board-side interface, enclosure and travel requirements explicitly.
"""
from itertools import product

MIL40=1.016
THICK=(.90*MIL40,1.10*MIL40)
PADS=((10,.34),(20,.29),(30,.26))
EXTRAS=(0.,50.,100.,150.,200.,300.)
GMIN=.70*THICK[1]
GMAX=.90*THICK[0]


def contact():
    for (compression,imp),offset,net in product(PADS,EXTRAS,(1.,.90,.80)):
        # Specific impedance in K*mm²/W plus any additional spreading,
        # surface, ageing, compression or insulation penalty. Area loss
        # reduces coupling, even with the same diecut outline.
        specific=imp*25.4**2
        k=(specific+offset)/net
        yield dict(deflection_pct=compression,Henkel_K_in2_W=imp,
           added_K_mm2_W=offset,area_ratio=net,raw_K_mm2_W=specific,effective_K_mm2_W=k,
           contact_W_m2K=1.e6/k,
           plate_margin_to_3k=1.e6/k-3000.,plate_margin_to_5k=1.e6/k-5000.,
           D1111_pad_K_W=k/8.,D_to_50_other_K_W=50.-k/8.,
           U201_pad_K_W=k/24.,U_to_35_other_K_W=35.-k/24.,
           status='HOLD')


def mechanics():
    # A rigid stop on one part can satisfy both 10 and 30% only
    # when all height and gap errors fit inside GMAX-GMIN.
    for item,short,tall in (('D1111',2.01,2.62),('U201 reference only',3.10,3.10),
                            ('board from local datum',0.,0.)):
        for tolerance in (0.,.020,.05,.10,.20):
            low=tall+GMIN+tolerance
            high=short+GMAX-tolerance
            yield dict(location=item,h_min_mm=short,h_max_mm=tall,other_plusminus_mm=tolerance,
              gap_min_mm=GMIN,gap_max_mm=GMAX,rigid_low_mm=low,rigid_high_mm=high,
              rigid_spare_mm=high-low,min_independent_stroke_mm=max(low-high,0.),
              fit_by_height_only=high>low,approved=False)


def areas():
    # Lower bound on two-sided area. No sink heat capacitance or external
    # load credit. Only an isothermal ideal surface attains efficiency 1.
    for resistance,h,factor in product((.5,1.,1.5,2.,2.5,3.),(5.,10.,15.,20.),(1.,.8,.5)):
        area=1.e4/(resistance*h*factor)
        yield dict(required_plate_K_W=resistance,outside_film=h,efficiency=factor,
            exposed_cm2=area,square_side_2faces_mm=10.*(area/2)**.5,
            at_assembly_W=5.,plate_at_60C_for_5W_C=60.+5.*resistance,approval='HOLD')
