"""Signed C407 and header budgets in mm. No assumption confers supplier approval."""
from pathlib import Path
from math import radians,sin,cos,hypot,pi
from itertools import product
import json,csv,sys

E=Path(__file__).resolve().parents[1]
C=E/'checks'
def fmt(v):return round(v,7)
def ring(bore,land,reg,edge):
    return fmt((land-bore)/2-reg-edge-.254)

def slot(length,width,pad_x,pad_y,minus=.08,plus=.13,pos=.075,yaw=.5):
    # Oblong bore eroded by the largest rod. Use shortest guaranteed flat
    # section even when the minor dimension is at its maximum.
    a=radians(yaw)
    x=.25+6.15*(1-cos(a))+pos+.025
    y=6.15*sin(a)+pos+.025
    flat=(length-minus-(width+plus))/2
    return dict(fit_radial=fmt((width-minus-.52)/2-hypot(max(0,x-flat),y)),
                flat_spare=fmt(flat-x),aspect_2_to_1_spare=fmt(length-minus-2*(width+plus)),
                guaranteed_ring_spare=min(ring(b+plus,l,hypot(pos,pos),.050)
                    for b,l in [(width,pad_y),(length,pad_x)]),
                nominal_removed_mm2=fmt((length-width)*width+pi*(width/2)**2))

def circular(yaw,position=.075,center=.025,common=0):
    # A floating fixture places the midpoint of the lead pair at the
    # measured hole midpoint. Pair error per lead is half the DIFFERENCE.
    # Common displacement affects the body and the jig, not the span.
    a=radians(yaw)
    values=[]
    for pitch,side,sx,sy in product((11.3,12.3),(-1,1),(-1,1),(-1,1)):
        dx=side*(pitch*cos(a)-11.8)/2+sx*(position+center)
        dy=side*pitch*sin(a)/2+sy*(position+center)
        values.append((hypot(dx,dy),pitch))
    radius,pitch=max(values)
    # Also bound all interior angles and pitches by independent maxima.
    x=.25+6.15*(1-cos(a))+position+center
    y=6.15*sin(a)+position+center
    spare=(1.50-.08-.52)/2
    return dict(yaw_deg=yaw,pair_error_per_pin_per_axis=position,fixture_error_per_axis=center,
                common_translation_per_axis=common,limiting_pitch=pitch,endpoint_spare=fmt(spare-radius),
                continuous_lower_spare=fmt(spare-hypot(x,y)))

def main():
    if not __debug__ or sys.argv[1:] not in ([],['--write']):raise SystemExit('Use unoptimized Python')
    geometry=json.loads((C/'geometry-HOLD.json').read_bytes())
    with (C/'manual-joints-HOLD.csv').open() as f:j=[r for r in csv.DictReader(f)if r['ref']=='C407']
    assert len(j)==2 and [(p['pin'],p['net'],p['face'],float(p['x']),float(p['y']))for p in j]==[
        ('1','/GPS/GPS_STORE','Bottom',42.08,-4.57),('2','GND','Bottom',30.28,-4.57)]
    assert all(float(p['drill_x'])==float(p['drill_y'])==1.50 for p in j)
    pattern=(E/'cad/libraries/RevB.pretty/E918_PHV474.kicad_mod').read_text()
    assert pattern.count('(size 2.60 2.60) (drill 1.5) (clearance 0.255)')==2
    assert geometry['C407_center']==[36.18,-4.57]
    original=[slot(1.90,.85,2.60,1.90,m,p,e) for m,p,e in ((.05,.05,.05),(.08,.13,.05),(.08,.13,.075))]
    assert [round(x['fit_radial']*1e3,3)for x in original]==[11.332,-3.668,-28.668]
    assert original[-1]['aspect_2_to_1_spare']<0 and original[-1]['guaranteed_ring_spare']<0
    alternative=slot(2.50,1.05,3.60,2.15)
    assert min(alternative.values())>0
    pos=hypot(.075,.075)
    candidates=[circular(yaw)for yaw in (.5,1,2)]
    common=circular(.5,0,.025,.075)
    assert common['continuous_lower_spare']>candidates[0]['continuous_lower_spare']>candidates[1]['continuous_lower_spare']>0
    assert candidates[2]['continuous_lower_spare']<0
    rb=ring(1.63,2.60,pos,.050)
    bore=geometry['C407_min_bore_copper_mm']-.065-pos-.050
    land=geometry['C407_min_pad_copper_mm']-2*.050
    assert rb>0 and bore>.30 and land>.150
    # Assume worst body centered on lead pair. No unstated eccentricity
    # credit. Independent envelope for nearby components and tool motion.
    a=radians(.5)
    hx=8.65*cos(a)+4.50*sin(a);hy=4.50*cos(a)+8.65*sin(a)
    x0,y0,x1,y1=geometry['C407_courtyard']
    body_extra=min((x1-x0)/2-hx,(y1-y0)/2-hy)
    rear=body_extra+min(geometry['C407_back_neighbors'].values())-.075-.025-.100
    edge=10-4.57-hy-.075-.025-.20
    tool=geometry['C407_closest_top_tool_radius_mm']-pos-.10-.10
    assert min(edge,rear)>0 and tool>1.40 and tool<1.50
    header=[ring(1,1.55,.015,.005),ring(1,1.55,.017,.005),ring(1.07,1.70,.075,0)]
    assert header==[.001,-.001,-.014]
    x=dict(units='mm, degrees, mm^2. Conditions and unverified inputs in design/README.md. HOLD.',
           E917_slot_challenges=original,alternative_slot=alternative,
           E918_round_holes=candidates,common_only=common,
           E918_finished_diameter=[1.42,1.63],nominal_removed_mm2=fmt(pi*.75**2),
           min_ring_above_254um=rb,min_bore_copper=fmt(bore),min_land_copper=fmt(land),
           max_bore_aspect_at_1p76=fmt(1.76/1.42),diametral_slack=[fmt(1.42-.52),fmt(1.63-.48)],
           body_half_size_rotated=list(map(fmt,[hx,hy])),limiting_rear_spare=fmt(rear),
           edge_spare=fmt(edge),top_tool_max_radius=fmt(tool),
           header_ring_spare=header,header_diametral_spare=fmt(.98-.91-2*(.015+.015)),
           nominal_header_ring_spare=ring(1.02,1.55,0,0),
           generic_header_ring_spare=ring(1.15,1.55,pos,.05))
    assert x['header_diametral_spare']==.01 and x['generic_header_ring_spare']<0
    report=json.dumps(x,indent=2,sort_keys=True,allow_nan=False)+'\n'
    reportfile=C/'fit-HOLD.json'
    if sys.argv[1:]:reportfile.write_text(report)
    else:assert reportfile.read_text()==report
    print('C407 at 0.5 degrees, conditional lower reserve',candidates[0]['continuous_lower_spare'],'mm. Two degrees refused. Header HOLD.')
if __name__=='__main__':main()
