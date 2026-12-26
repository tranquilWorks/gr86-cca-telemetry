"""E9.20 connector artwork. Preserve drills at F1 and J701–6, and keep
J1201 stake openings unchanged while increasing copper under the mask.
The shop must still confirm the finished/gauged parts and stack.
"""
from pathlib import Path
from collections import Counter
import re
MICRO=set('F1 J701 J702 J703 J704 J705 J706'.split())
POSTS={'J202','J203'}
MICRO_OD=1.85
POST_OD=2.00
POST_HOLE=1.20
# For the LGA, evaluate the pitch gap at the widest terminal. The
# 200 µm branch in ST TN0018 figure 13 retains terminal dimensions.
IMU='ST DS12814 Rev 4 Fig 28. TN0018 Rev 8 Fig 13 at limiting gap 0.20 mm. 0.475 x 0.250 NSMD +50 um. Paste 94 percent linear.'
def imu_land(src):
    out=re.sub(r'\(descr "[^"]*"\)', '(descr "'+IMU+'")',src)
    assert out.count('(size 0.575 0.35)')==8 and out.count('(size 0.35 0.575)')==6
    out=out.replace('(size 0.575 0.35)','(size 0.475 0.25)').replace('(size 0.35 0.575)','(size 0.25 0.475)')
    return out.replace('smd allow_soldermask_bridges','smd').replace('(solder_paste_ratio -0.05)','(solder_paste_ratio -0.03)')

def rncf(text):
    return text.replace('RNCF0603TKY4K99 / C3942722 E9.5.', 'RNCF0603TKW4K99 E9.20.').replace(
        '0603 calibration RNCF0603TKY4K99', '0603 calibration RNCF0603TKW4K99').replace(
        'https://jlcpcb.com/partdetail/C3942722','https://seielect.com/Catalog/SEI-RNCF.pdf')

def libraries(cad,parts):
    lead=cad/'libraries/RevB.pretty/E95_R1401.kicad_mod'
    fresh=rncf(lead.read_text())
    assert parts['R1401']['MPN'] in fresh and 'C3942722' not in fresh
    lead.write_text(fresh)
    # KOA RN73H §3-3 symmetric reflow, GCM18 (Murata Table 2), and
    # a separate PLTU 0805 review envelope for the e1 wraparound grade.
    for name,pitch,a,b,xmax,ymax,x,y,description in (
            ('E920_RU73X_2A',1.,1.,1.35,1.75,.95,1.,.625,'TE RU73X 2A, 1773270-1 A1, symmetric reflow'),
            ('E920_RN73H_1J',.75,.50,.60,1.25,.70,.8,.4,'KOA RN73H 1J, symmetric reflow'),
            ('E920_GCM31_C0G',1.475,1.05,1.60,2.25,1.15,1.6,.80,'GCM31C5C1H823FA16-01A Table 2, 1206 C0G +/-0.2, reflow'),
            ('E920_GCM18_C0G',.675,.65,.75,1.25,.70,.8,.4,'Murata GCM18 C0G, reflow'),
            ('E920_CGA3',.725,.75,.75,1.35,.70,.8,.4,'TDK CGA3, reflow'),
            ('E920_CGA4',.925,.85,1.15,1.60,1.,1.,.625,'TDK CGA4, reflow'),
            ('E920_GRM32',1.55,1.05,2.20,2.35,1.60,1.60,1.25,'Murata GRM32, reflow'),
            ('E920_KEMET_0603',.80,.95,1.,1.525,.75,.80,.40,'KEMET 0603 MLCC nominal B'),
            ('E920_KEMET_0805',.90,1.15,1.45,1.725,1.025,1.,.625,'KEMET 0805 MLCC nominal B'),
            ('E920_KEMET_1210',1.50,1.15,2.70,2.325,1.60,1.60,1.25,'KEMET 1210 MLCC nominal B'),
            ('E920_CRCW0805HP',.975,.95,1.45,1.70,.975,1.,.625,'Vishay 20043 page 9 CRCW0805-HP e3 reflow'),
            ('E920_CRCW1206HP',1.275,1.05,1.80,2.05,1.15,1.55,.8,'Vishay 20043 page 9 CRCW1206-HP e3 reflow'),
            ('E920_CRCW0603HP',.75,.75,1.,1.40,.75,.8,.425,'Vishay 20043 page 9 CRCW0603-HP e3 reflow'),
            ('E920_TNPW_0603',.80,.90,1.,1.50,.75,.775,.425,'Vishay 28950 TNPW 0603 IPC reflow'),
            ('E920_MURATA_1608',.675,.65,.75,1.25,.70,.8,.4,'Murata GCM18 and GRM18 ±0.10, reflow'),
            ('E920_PLTU0805',.9125,.825,1.40,1.6,.975,1.016,.635,'Vishay PLTU0805, e1 wraparound')):
        lines=[f'(footprint "{name}" (version 20241229) (generator pcbnew) (layer "F.Cu")',
               f'(descr "{description}. Confirm 2 oz process.") (attr smd)',
               '(fp_text reference "REF**" (at 0 -1.28) (layer "F.Fab") (effects (font (size .55 .55) (thickness .08))))',
               f'(fp_text value "{name}" (at 0 1.28) (layer "F.Fab") hide (effects (font (size .55 .55) (thickness .08))))']
        for dx,dy,layer,width in ((xmax,ymax,'F.CrtYd',.05),(x,y,'F.Fab',.08)):
            lines.append(f'(fp_rect (start {-dx} {-dy}) (end {dx} {dy}) (stroke (width {width}) (type default)) (fill none) (layer "{layer}"))')
        radius=.25 if name.startswith(('E920_KEMET_','E920_TNPW_','E920_CRCW0603HP','E920_CRCW0805HP','E920_CRCW1206HP')) else .125
        for n,px in enumerate((-pitch,pitch),1):
            lines.append(f'(pad "{n}" smd roundrect (at {px} 0) (size {a} {b}) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio {radius}))')
        (cad/'libraries/RevB.pretty'/(name+'.kicad_mod')).write_text(chr(10).join(lines+[')'])+chr(10))

    # Vishay 20035 page 11 reflow. G/Y/X/Z 0.45 / 0.60 / 0.60 / 1.65.
    name='E920_CRCW0402'
    assert all(parts['R'+str(i)]['Footprint']=='RevB:'+name for i in range(1007,1011))
    lines=[f'(footprint "{name}" (version 20241229) (generator pcbnew) (layer "F.Cu")',
           '(descr "Vishay D10/CRCW0402 e3 reflow. Check 2 oz print, impedance and placement.") (attr smd)',
           '(fp_text reference "REF**" (at 0 -1.18) (layer "F.Fab") (effects (font (size .55 .55) (thickness .08))))',
           f'(fp_text value "{name}" (at 0 1.18) (layer "F.Fab") hide (effects (font (size .55 .55) (thickness .08))))']
    for x,y,layer,width in ((1.075,.55,'F.CrtYd',.05),(.50,.25,'F.Fab',.08)):
        lines.append(f'(fp_rect (start {-x} {-y}) (end {x} {y}) (stroke (width {width}) (type default)) (fill none) (layer "{layer}"))')
    for n,x in enumerate((-.525,.525),1):
        lines.append(f'(pad "{n}" smd roundrect (at {x} 0) (size .6 .6) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio .125))')
    (cad/'libraries/RevB.pretty'/(name+'.kicad_mod')).write_text(chr(10).join(lines+[')'])+chr(10))

    # Murata GC□21, Table 2 reflow a/b/c = 1.2/.70/1.30 mm.
    # New ID and library, no change to the other 0805 capacitors.
    land='E920_MURATA_GCM21'
    assert parts['C134']['Footprint']=='RevB:'+land
    folder=cad/'libraries/RevB.pretty'
    src=(folder/'C_0805_2012Metric.kicad_mod').read_text()
    assert src.count('(size 1 1.45)')==2
    src=src.replace('C_0805_2012Metric',land).replace('(size 1 1.45)','(size 0.7 1.3)')
    src=re.sub(r'\(descr "[^"]*"\)', '(descr "GCM21 0805 reflow, a 1.20 b 0.70 c 1.30. Confirm exact body and process.")',src)
    src=''.join(z.replace('1.7 ','1.55 ').replace('0.98)','0.90)') if 'F.CrtYd' in z else z for z in src.splitlines(True))
    (folder/(land+'.kicad_mod')).write_text(src)
    # U201 is already protected on every board layer. Propagate the
    # rule to future library updates and boards of other stack heights.
    radio=folder/'ESP32-S3-WROOM-1_RVB22_U201_TH48.kicad_mod'
    content=radio.read_text()
    former='(layers "F.Cu" "B.Cu" "In1.Cu" "In2.Cu")'
    assert content.count(former)==content.count('(keepout')==1
    radio.write_text(content.replace(former,'(layers "*.Cu")'))
    seen=set()
    for r in sorted(MICRO|POSTS|{'J1201','U1301','U1401'}):
        lib,name=parts[r]['Footprint'].split(':')
        path=cad/'libraries'/(lib+'.pretty')/(name+'.kicad_mod')
        if path in seen:continue
        seen.add(path)
        src=path.read_text()
        if r=='U1301':
            out=imu_land(src)
        elif r=='U1401':
            assert src.count('(solder_mask_margin .018)')==8
            out=src.replace('(solder_mask_margin .018)','(solder_mask_margin .025)')
            # Shift only the two 1.35 mm exposed switching lands and
            # their four stencil apertures, symmetrically out by 10 um.
            out,n=re.subn(r'(\(at [^ )]+ -?)0\.5\)',r'\g<1>0.51)',out)
            assert n==6
        elif r in MICRO:
            assert src.count('(size 1.55 1.55)')==src.count('(drill 1.02)') in (4,6,8,12)
            out=src.replace('(size 1.55 1.55)',f'(size {MICRO_OD} {MICRO_OD})')
        elif r in POSTS:
            assert src.count('(size 1.7 1.7) (drill 1.1)')==2
            out=src.replace('(size 1.7 1.7) (drill 1.1)',f'(size {POST_OD} {POST_OD}) (drill {POST_HOLE})')
            out=out.replace('recommended finished hole1.10mm.', 'nominal 1.10 mm. E9.20 controlled 1.20 mm finished, inspect against gauge.')
        else:
            assert src.count('(pad "S1" thru_hole oval')==4
            assert src.count('(solder_paste_margin -0.06)')==src.count('(solder_mask_margin -0.06)')==4
            assert src.count('(size 1.12 2.22)')==src.count('(size 1.12 1.92)')==2
            out=src.replace('(size 1.12 2.22)','(size 1.32 2.42)').replace('(size 1.12 1.92)','(size 1.32 2.12)')
            out=out.replace('_margin -0.06)','_margin -0.16)')
        assert out!=src
        path.write_text(out)
    assert len(seen)==8
    path=cad/'GR86_Rev1.kicad_dru'
    anchor='(rule "Protected automotive voltage clearance"'
    text=path.read_text()
    assert text.count(anchor)==1
    # KiCad 9 exposes Reference on the footprint, not child pads.
    # Use the parent predicate consistently in both DRC engines.
    for side in ('A','B'):
        for name in ('J201','U201'):
            member=f"{side}.memberOfFootprint('{name}')"
            text=text.replace(f"{side}.Reference == '{name}'",member)
            text=text.replace(f"{side}.Reference != '{name}'",'!'+member)
    assert '.Reference' not in text
    path.write_text(text.replace(anchor,'''# RNM0015A remains mask-defined on 7 through 13. No spacing exceptions.
(rule "Outer track width"
  (layer outer)
  (constraint track_width (min 0.16mm)))
(rule "Outer copper clearance"
  (layer outer)
  (constraint clearance (min 0.16mm)))
'''+anchor))
def placed(b,k):
    counts=Counter()
    for f in b.GetFootprints():
        r=f.GetReference()
        if r=='R1401':
            f.SetLibDescription(rncf(f.GetLibDescription()))
            f.SetKeywords(rncf(f.GetKeywords()))
        if r=='U1301':
            f.SetLibDescription(IMU)
            f.SetAttributes(f.GetAttributes()&~k.FP_ALLOW_SOLDERMASK_BRIDGES)
            f.SetLocalSolderPasteMarginRatio(-.03)
        for pad in f.Pads():
            no=pad.GetNumber()
            if r=='U1401':
                assert f.GetOrientationDegrees()==0 and not f.IsFlipped()
                dist=(pad.GetPosition()-f.GetPosition()).y
                if abs(dist)==500000:
                    assert no in ('9','11','')
                    pad.SetPosition(pad.GetPosition()+k.VECTOR2I(0,10000 if dist>0 else -10000))
                    counts[r]+=1
                    continue
            if not no:continue
            if r=='U1301':
                size=pad.GetSize()
                assert sorted((size.x,size.y))==[350000,575000]
                pad.SetSize(k.VECTOR2I(size.x-100000,size.y-100000))
            elif r=='U1401' and int(no) in (1,2,3,4,5,6,14,15):
                assert pad.GetLocalSolderMaskMargin()==18000
                pad.SetLocalSolderMaskMargin(25000)
            elif r in MICRO|POSTS:
                d=MICRO_OD if r in MICRO else POST_OD
                pad.SetSize(k.VECTOR2I(k.FromMM(d),k.FromMM(d)))
                if r in POSTS:pad.SetDrillSize(k.VECTOR2I(k.FromMM(POST_HOLE),k.FromMM(POST_HOLE)))
            elif r=='J1201' and no=='S1':
                pad.SetSize(pad.GetSize()+k.VECTOR2I(200000,200000))
                pad.SetLocalSolderMaskMargin(-160000)
                pad.SetLocalSolderPasteMargin(-160000)
            else:continue
            counts[r]+=1
    assert set(counts)==MICRO|POSTS|{'J1201','U1301','U1401'} and sum(counts.values())==78
