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
def libraries(cad,parts):
    seen=set()
    for r in sorted(MICRO|POSTS|{'J1201'}):
        lib,name=parts[r]['Footprint'].split(':')
        path=cad/'libraries'/(lib+'.pretty')/(name+'.kicad_mod')
        if path in seen:continue
        seen.add(path)
        src=path.read_text()
        if r in MICRO:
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
    assert len(seen)==6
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
    path.write_text(text.replace(anchor,'''# F.Cu and B.Cu artwork. The nine different-net gaps within
# the two OEM land patterns remain at the original 0.150 mm
# rule. No exceptions for tracks, vias, or foreign copper.
(rule "Outer track width"
  (layer outer)
  (constraint track_width (min 0.16mm)))
(rule "Outer copper clearance"
  (layer outer)
  (condition "!(A.Type == 'Pad' && B.Type == 'Pad' && ((A.memberOfFootprint('U1301') && B.memberOfFootprint('U1301')) || (A.memberOfFootprint('U1401') && B.memberOfFootprint('U1401'))))")
  (constraint clearance (min 0.16mm)))
'''+anchor))
def placed(b,k):
    counts=Counter()
    for f in b.GetFootprints():
        r=f.GetReference()
        for pad in f.Pads():
            no=pad.GetNumber()
            if not no:continue
            if r in MICRO|POSTS:
                d=MICRO_OD if r in MICRO else POST_OD
                pad.SetSize(k.VECTOR2I(k.FromMM(d),k.FromMM(d)))
                if r in POSTS:pad.SetDrillSize(k.VECTOR2I(k.FromMM(POST_HOLE),k.FromMM(POST_HOLE)))
            elif r=='J1201' and no=='S1':
                pad.SetSize(pad.GetSize()+k.VECTOR2I(200000,200000))
                pad.SetLocalSolderMaskMargin(-160000)
                pad.SetLocalSolderPasteMargin(-160000)
            else:continue
            counts[r]+=1
    assert set(counts)==MICRO|POSTS|{'J1201'} and sum(counts.values())==50
