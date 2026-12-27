"""Extract native segment widths and parallel overlaps for the unsent USB request."""
from collections import defaultdict
import hashlib
import math
import re

from ledger import E,read


def paths(board):
    names=dict(re.findall(r'\(net (\d+) "(USB_D(?:M|P)(?:_MCU)?)"\)',board))
    assert set(names.values())=={'USB_DP','USB_DM','USB_DP_MCU','USB_DM_MCU'}
    legs=[]
    for kind in ('segment','arc'):
        for part in board.split('\n\t('+kind+'\n')[1:]:
            part=part.split('\n\t)')[0]
            net=re.search(r'\(net (\d+)\)',part)[1]
            if net not in names:
                continue
            assert kind=='segment','USB arc needs explicit treatment'
            x,y=[tuple(map(float,t))for t in re.findall(r'\((?:start|end) ([-.\d]+) ([-.\d]+)\)',part)]
            width=float(re.search(r'\(width ([.0-9]+)\)',part)[1])
            layer=re.search(r'\(layer "([^"]+)"\)',part)[1]
            assert math.dist(x,y)>0
            legs.append((names[net],layer,width,x,y))
    return legs


def overlap(x,y,a,b):
    d=math.dist(x,y)
    u,v=(y[0]-x[0])/d,(y[1]-x[1])/d
    def along(t):return (t[0]-x[0])*u+(t[1]-x[1])*v
    def normal(t):return (t[1]-x[1])*u-(t[0]-x[0])*v
    p,q=sorted((along(a),along(b)))
    if abs(normal(a)-normal(b))>1e-5:return 0,0,0
    left,right=max(0,p),min(d,q)
    # Project through the actual common interval, including grid error.
    if right<=left:return 0,0,0
    if along(b)<along(a):a,b=b,a
    offsets=[abs(normal(a)+(normal(b)-normal(a))*(l-p)/(q-p))for l in (left,right)]
    return right-left,min(offsets),max(offsets)


def review(board):
    prior=E.with_name("E915")/"manufacturing/channel-HOLD.csv"
    assert hashlib.sha256(prior.read_bytes()).hexdigest()=="d5261854dbab51fd522516619f52aae5453b6748c990bf7fa9b730c3c0a22fb6"
    request={r["section"]:r for r in read(prior) if r["process"]=="request"}
    assert float(request['top']['max_ohm'])>99
    legs=paths(board)
    summary=defaultdict(list)
    for n,l,w,x,y in legs:
        summary[l,w,n.endswith('_MCU')].append(math.dist(x,y))
    assert {l for l,w,_ in summary}=={'F.Cu','In3.Cu','B.Cu'}
    widths=[]
    for (l,w,mcu),lengths in sorted(summary.items()):
        widths.append(f'| {l} | {"module" if mcu else "connector"} | {w:.3f} | {len(lengths)} | {sum(lengths):.6f} |')
    pairs=[]
    for n,l,w,x,y in legs:
        if n!='USB_DM':continue
        for m,k,t,a,b in legs:
            if m!='USB_DP' or k!=l:continue
            length,near,far=overlap(x,y,a,b)
            if length<=0 or near>.650:continue
            low=near-(w+t)/2-.005
            high=far-(w+t)/2+.005
            pairs.append((l,w,t,near,far,length,low,high))
    assert all(low>0 for *_,low,high in pairs)
    assert any(l=="F.Cu" and abs(near-.4454772721)<.000002 and length>2
               for l,w,t,near,far,length,low,high in pairs)
    assert not any(l=="F.Cu" and abs(near-.51618847)<.000002
                   for l,w,t,near,far,length,low,high in pairs)
    witnesses=[]
    for l,w,t,near,far,length,low,high in sorted(pairs):
        witnesses.append(f'| {l} | {w:.3f}/{t:.3f} | {near:.9f} | {length:.6f} | {low:.9f} | {high:.9f} |')
    cases=[]
    for name in ('top','design','7628B','bottom'):
        r=request[name]
        def limits(s):return r[s+'_min']+'–'+r[s+'_max']
        space=limits('gap') if name!='top' else '0.21340691–0.235'
        cases.append(f'| {name} | L{r["layer"]} | {limits("width")} | {space} | {limits("core")} | {limits("t")} | {limits("Dk")} |')
    return f"""**USB differential pair.** Confirm each coupon and actual routed transition. Use [the retained request cases](../../E915/manufacturing/channel-HOLD.csv) with a revised L1 pitch. At the former 0.51618847 mm pitch the top screen reached {float(request['top']['max_ohm']):.5f} Ω and missed the ceiling. The new sustained diagonal pair uses 0.44547727 mm pitch. Preserve the drawing L4 and alternate 7628B rows separately. Include open and 0.574/0.624 mm remote reference cases on L4. Bracket finished width ±0.005 mm, dielectric thickness ±3%, finished copper ±5% and Dk ±0.10. Confirm etch profile, mask covering, reference spacing and the actual low and high envelopes for the proposed process.

    **No automatic stack substitution.** The December 27 [public selector](https://jlcpcb.com/impedance) for six layers, 1.6 mm and 2/1 oz showed JLC061621-7628 with 203/250/406/250/203 µm spacing and 30 µm internal copper. Neither the drawing nor the earlier 7628B model matches this construction. Can you supply the drawing as pressed, or quote 7628B separately with its full material and dimensional limits? Identify the current code, MOQ, added fee and lead time for each. Return any required width or construction changes for engineering review before altering artwork. The [uniform L4 study](../checks/si/stack-HOLD.csv) exceeds 99 Ω on the public default with existing copper. A change also affects CAN2 clock coupling. No alternate artwork is approved.

    | Request | Layer | Width mm | Coupon gap mm | Core mm | Copper mm | Dk |
    |---|---|---|---|---|---|---|
    {chr(10).join(cases).replace(chr(10),chr(10)+'    ')}

    Review the native inventory on both polarities together. Lengths here include branches. Do not treat the sum as a matched path. Include transitions between 0.18, 0.20, 0.21 and 0.22 mm exterior widths and the 0.15 mm internal pair.

    | Layer | Side of series elements | Width mm | Segments | Sum mm |
    |---|---|---|---:|---:|
    {chr(10).join(widths).replace(chr(10),chr(10)+'    ')}

    The [projection check](usb.py) lists parallel connector-side overlaps within 0.650 mm pitch. The last two columns apply the width allowance at fixed native center spacing. Resolve every interval beyond the coupon range, including grid differences, transitions, launches and open stubs, with the as-fabricated coupled 3D model and TDR. Preserve both same-net tees, ESD loads, branch ends, series resistors, plane changes and ground returns. Coupon agreement alone is insufficient.

    | Layer | DM/DP mm | Min pitch mm | Overlap mm | Min gap mm | Max gap mm |
    |---|---|---|---|---|---|
    {chr(10).join(witnesses).replace(chr(10),chr(10)+'    ')}"""
