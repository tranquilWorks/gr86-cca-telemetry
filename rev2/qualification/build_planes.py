"""Build the E7 six-layer routing candidate with KiCad 9 pcbnew.

Retain the E6 signal layer order and put a reference between each pair of
outer and inner routes. Preserve the two isolated eFuse returns and all
assembly keepouts. Stack dimensions are nominal pending the fab drawing.
Usage: pcbpython build_planes.py EMPTY_DIRECTORY
"""
from hashlib import sha256
from pathlib import Path
import json
import shutil
import sys
import uuid
import pcbnew as pcb

BASE = Path(__file__).resolve().parents[1] / "reviews/ASC-R2D-B3-E6-engineering"
NAME = 'GR86_Rev1.kicad_pcb'
SOURCE = 'a5a07af8eed671a70717b2f4721c3a69691d8131fd1b8423bd3559b525651daf'


def expand(text):
    # KiCad's inner copper IDs are even numbers starting at 4.
    a = text.index('\t\t(4 "In1.Cu" signal)')
    b = text.index('\t\t(2 "B.Cu" signal)', a)
    header = text[:a] + ''.join(f'\t\t({2*i+2} "In{i}.Cu" signal)\n' for i in range(1,5))
    a = text.index('\t\t\t(layer "dielectric 1"', b)
    header += text[b:a]
    for i, thickness in enumerate((.203, .160, .574, .160, .203), 1):
        core = i in (2, 4)
        header += f'''			(layer "dielectric {i}"
				(type "{'core' if core else 'prepreg'}")
				(thickness {thickness})
				(material "FR4 Tg170")
				(epsilon_r {4.6 if core else 4.4})
				(loss_tangent 0.02)
			)
'''
        if i < 5:
            header += f'''			(layer "In{i}.Cu"
				(type "copper")
				(thickness 0.035)
			)
'''
    body = text[text.index('\t\t\t(layer "B.Cu"', a):]
    body = body.replace('"In2.Cu"', '"In3.Cu"').replace('"In1.Cu"', '"In2.Cu"')
    for inner in ('"In2.Cu" "In3.Cu"', '"In2.Cu"'):
        old = f'(layers "F.Cu" "B.Cu" {inner})'
        body = body.replace(old, old[:-1]+' "In1.Cu" "In4.Cu")')
    return (header+body).replace('B3-E6','B3-E7').replace('E6 candidate.', 'E7 candidate.')


# Targeted through-ground returns. Comments give the signal transition,
# previous nearest ground distance and new nominal separation in mm.
STITCHES = [
    (59.7297, 50.1658), # CAN2_CS_N [59.0403, 49.5873] 5.32 0.9
    (81.2772, 27.7181), # UART0_TX [82.9548, 26.8261] 4.77 1.9
    (44.2007, 59.2728), # CAN2_RXD [45.0985, 59.21] 3.64 0.9
    (78.6095, 40.519), # IMU_INT_MCU [78.4224, 39.6387] 3.34 0.9
    (48.2849, 22.2341), # CAN1_STB [49.834, 22.18] 3.19 1.55
    (36.1222, 55.6702), # CAN2_RXD [35.6453, 56.4334] 3.04 0.9
    (73.8314, 17.5995), # CAN_TX_MCU [73.8, 16.7] 2.91 0.9
    (28.7336, 18.2095), # GPS_SEARCH_BUFFER [28.765, 19.109] 2.85 0.9
    (82.6967, 16.4349), # CAN_RX_MCU [82.7281, 15.5354] 2.75 0.9
    (43.5671, 23.8107), # CAN_TX_MCU [44.35, 22.65] 2.72 1.4
    (26.0994, 7.278), # CAN_TX_MCU [26.9727, 7.0603] 2.65 0.9
    (67.3177, 23.4705), # CAN2_INT_MCU [67.654801, 24.305] 2.59 0.9
    (26.052, 19.015), # CAN_RX_MCU [25.2, 18.7] 2.58 0.91
    (47.1232, 18.9757), # GPS_FIX_RAW [47.2383, 17.3297] 2.32 1.65
    (56.274, 60.5417), # IMU_INT_MCU [57.4875, 59.66] 2.07 1.5
    (45.1151, 10.0719), # GPS_FIX_RAW [44.8369, 8.9561] 1.7 1.15
    (39.5905, 52.4629), # CAN2_INT_MCU [40.425, 52.8] 1.59 0.9
    (56.3106, 24.1715), # CAN_TX_MCU [57.0, 24.75] 1.34 0.9
]

# Run INT beside the front reference. Leave the SPI bus on the rear
# inner routing layer. Reach the existing module via directly.
INT_PATH = [(48.8389,41.7392), (55.5,35.0781), (55.5,31.8), (59,28.3),
            (62.25,28.3), (66.245,24.305), (67.654801,24.305)]


def reroute(board, ids):
    def add(obj, name):
        board.Add(obj)
        ids[obj.m_Uuid.AsString()] = str(uuid.uuid5(uuid.NAMESPACE_OID,'E7:'+name))

    remove = []
    for t in board.GetTracks():
        if t.GetNetname() != 'CAN2_INT_MCU':
            continue
        if isinstance(t,pcb.PCB_VIA):
            if t.GetPosition() == pcb.VECTOR2I_MM(66.8863,24.1309):
                remove.append(t)
        elif min(t.GetStart().x,t.GetEnd().x) >= pcb.FromMM(48.8389) and t.GetLayer() != pcb.F_Cu:
            remove.append(t)
    assert len(remove)==8, len(remove)
    for item in remove:
        board.Remove(item)
    for i,(a,b) in enumerate(zip(INT_PATH,INT_PATH[1:])):
        t = pcb.PCB_TRACK(board)
        t.SetNet(board.FindNet('CAN2_INT_MCU'))
        t.SetLayer(pcb.In2_Cu)
        t.SetStart(pcb.VECTOR2I_MM(*a))
        t.SetEnd(pcb.VECTOR2I_MM(*b))
        t.SetWidth(pcb.FromMM(.2))
        add(t,'INT'+str(i))
    # Straight exit from the SCK receiver via, then one 45 degree bend.
    # This replaces a dogleg inside the antipad and clears LINE_GOOD.
    dogleg = [t for t in board.GetTracks() if t.GetNetname()=='CAN2_SCK'
              and t.GetLayer()==pcb.In3_Cu and max(t.GetStart().x,t.GetEnd().x)<=pcb.FromMM(41.0116)]
    assert len(dogleg)==3
    for item in dogleg:
        board.Remove(item)
    points=[(39.7243,58.0517),(40.4743,58.0517),(41.0116,58.589)]
    for i,(a,b) in enumerate(zip(points,points[1:])):
        t=pcb.PCB_TRACK(board)
        t.SetNet(board.FindNet('CAN2_SCK'))
        t.SetLayer(pcb.In3_Cu)
        t.SetStart(pcb.VECTOR2I_MM(*a))
        t.SetEnd(pcb.VECTOR2I_MM(*b))
        t.SetWidth(pcb.FromMM(.2))
        add(t,'SCK'+str(i))
    for point in STITCHES:
        v = pcb.PCB_VIA(board)
        v.SetNet(board.FindNet('GND'))
        v.SetPosition(pcb.VECTOR2I_MM(*point))
        v.SetViaType(pcb.VIATYPE_THROUGH)
        v.SetLayerPair(pcb.F_Cu,pcb.B_Cu)
        v.SetWidth(pcb.FromMM(.6))
        v.SetDrill(pcb.FromMM(.3))
        add(v,'GND'+str(point))


def build(dst):
    text = (BASE/'cad'/NAME).read_bytes()
    if sha256(text).hexdigest() != SOURCE:
        raise ValueError('Expected E6 source PCB')
    dst.mkdir(parents=True,exist_ok=True)
    if any(dst.iterdir()):
        raise ValueError('Use an empty target directory')
    for path in (BASE/'cad').iterdir():
        if path.suffix in ('.kicad_dru','.kicad_pro','.kicad_sch','.kicad_wks') or path.name in ('fp-lib-table','sym-lib-table'):
            (dst/path.name).write_bytes(path.read_bytes().replace(b'B3-E6',b'B3-E7').replace(b'E6 candidate.',b'E7 candidate.'))
    for folder in ('libraries','models'):
        shutil.copytree(BASE/"cad"/folder,dst/folder)
    target = dst/NAME
    target.write_text(expand(text.decode()))
    board = pcb.LoadBoard(str(target))
    assert board.GetCopperLayerCount() == 6
    new = {pcb.In2_Cu:pcb.In1_Cu, pcb.In3_Cu:pcb.In4_Cu}
    assert not any(t.GetLayer() in new.values() for t in board.GetTracks())
    count = 0
    ids = {}
    for z in list(board.Zones()):
        z.UnFill()
        if z.GetIsRuleArea() or z.GetLayer() not in new:
            continue
        # CAN2_STB and TXD pass under the display switch on the rear.
        # Keep the new rear reference continuous above them. Its three
        # distinct RTN barrels still land on both original inner layers.
        if z.GetLayer() == pcb.In3_Cu and z.GetNetname() == "DISPLAY_EFUSE_RTN":
            continue
        plane = z.Duplicate()
        plane.SetLayer(new[z.GetLayer()])
        plane.SetZoneName(z.GetZoneName()+'_E7')
        ids[plane.m_Uuid.AsString()] = str(uuid.uuid5(uuid.NAMESPACE_OID, 'E7:'+z.m_Uuid.AsString()))
        board.Add(plane)
        count += 1
    assert count == 11
    reroute(board,ids)
    board.BuildConnectivity()
    pcb.ZONE_FILLER(board).Fill(board.Zones())
    pcb.SaveBoard(str(target),board)
    result = target.read_text()
    for transient, fixed in ids.items():
        assert result.count(transient) == 1
        result = result.replace(transient, fixed)
    target.write_text(result)
    check = pcb.LoadBoard(str(target))
    # KiCad orders copper by UUID. Save once more with the deterministic IDs.
    pcb.SaveBoard(str(target),check)
    layers = [pcb.F_Cu,pcb.In1_Cu,pcb.In2_Cu,pcb.In3_Cu,pcb.In4_Cu,pcb.B_Cu]
    def mm(v):
        return [v.x/1e6,v.y/1e6]
    tracks, vias = [], []
    for t in check.GetTracks():
        if isinstance(t,pcb.PCB_VIA):
            vias.append(dict(n=t.GetNetname(),xy=mm(t.GetPosition()),w=t.GetWidth(pcb.F_Cu)/1e6,d=t.GetDrillValue()/1e6))
        else:
            tracks.append(dict(n=t.GetNetname(),a=mm(t.GetStart()),b=mm(t.GetEnd()),
                               l=layers.index(t.GetLayer()),w=t.GetWidth()/1e6))
    assert not any(t['l'] in (1,4) for t in tracks)
    (dst.parent/'geometry.json').write_text(json.dumps(dict(t=tracks,v=vias)))


if __name__=='__main__':
    build(Path(sys.argv[1]))

