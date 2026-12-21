"""Native E9.17 project-local land patterns and maximum-body STEP review envelopes."""
import re,uuid
from pathlib import Path

def patterns(out):
    lib=out/'libraries/RevB.pretty'
    step='ENVELOPE_E912_WE_HCI1365'
    def envelope(tag,x,y,z):
        label='ENVELOPE_'+tag
        data=(out/'models'/(step+'.step')).read_text()
        for i in range(8):
            xs=x/2 if i%4 in (1,2) else -x/2
            ys=y/2 if i%4>=2 else -y/2
            zs=z if i>=4 else 0.
            line=f"#{8+i} = CARTESIAN_POINT('',({xs:.5f},{ys:.5f},{zs:.5f}));"
            data,n=re.subn(r'^#'+str(8+i)+' = CARTESIAN_POINT.*$',line,data,flags=re.M)
            assert n==1
        (out/'models'/(label+'.step')).write_text(data.replace(step,label).replace('2026-12-18','2026-12-20').replace('E912 procurement box generator','E917 engineering envelope generator').replace("'E912'","'E917'"))
        return '$'+'{KIPRJMOD}/models/'+label+'.step'
    def save(name,doc):
        ix=iter(range(400))
        doc=re.sub(r'\(uuid "[-a-f0-9]{36}"\)',lambda m:'(uuid "'+str(uuid.uuid5(uuid.NAMESPACE_URL,f'GR86/E917/{name}/{next(ix)}'))+'")',doc)
        (lib/(name+'.kicad_mod')).write_text(doc.rstrip()+'\n')
    def build(name,ref,desc,shape,pads,size,attr,graphics):
        w,h,z=size
        d=[f'(footprint "{name}" (version 20241229) (generator "pcbnew") (layer "F.Cu")',
           f' (descr "{desc}") (tags "E9.17 provisional HOLD")',
           f' (property "Reference" "{ref}**" (at 0 0 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))',
           f' (property "Value" "{name}" (at 0 {h/2+1.5} 0) (layer "F.Fab") (hide yes) (effects (font (size 1 1) (thickness 0.15))))',
           f' (attr {attr})']
        for x,y,layer,s in [(w/2,h/2,'F.Fab',0.1),(*shape,'F.CrtYd',0.05)]:
            d.append(f' (fp_rect (start {-x} {-y}) (end {x} {y}) (stroke (width {s}) (type default)) (fill none) (layer "{layer}"))')
        for x,y,xe,ye,lay in graphics:
            d.append(f' (fp_line (start {x} {y}) (end {xe} {ye}) (stroke (width 0.16) (type default)) (layer "{lay}"))')
        d+=pads
        d.append(' (embedded_fonts no)')
        d.append(f' (model "{envelope(name,w,h,z)}" (offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))')
        d.append(')')
        save(name,'\n'.join(d))
    def smd(n,x,y,w,h,layers='"F.Cu" "F.Mask" "F.Paste"'):
        # Radius 0.05 mm on 0.25 mm-wide TI terminals.
        return f' (pad "{n}" smd roundrect (at {x} {y}) (size {w} {h}) (layers {layers}) (roundrect_rratio {round(.05/min(w,h),7)}))'
    pads=[]
    for i in range(11):
        pads.append(smd(1+i,-1.825,-2.5+i*.5,.75,.25))
        pads.append(smd(26-i,1.825,-2.5+i*.5,.75,.25))
    for i in range(4):
        pads.append(smd(12+i,-.75+i*.5,2.9,.25,.60))
        pads.append(smd(30-i,-.75+i*.5,-2.9,.25,.60))
    pads.append(smd(31,0,0,1.8,4.5,'"F.Cu" "F.Mask"'))
    for x in [-.5,.5]:
        for y in [-1.71,-.57,.57,1.71]:
            pads.append(smd('',x,y,.80,.94,'"F.Paste"'))
    build('E917_RNP0030','U','TI RNP0030B and E. 0.5 pitch. Ground EP31 with eight segmented apertures. Pin 1 at chamfer.',
          (2.55,3.55),pads,(4.1,6.1,.8),'smd',
          [(-2.05,-2.15,-1.15,-3.05,'F.Fab'),(-2.18,-3.24,-1.45,-3.24,'F.SilkS'),(-2.18,-3.24,-2.18,-2.97,'F.SilkS')])
    pads=[]
    for number,x in [(1,5.9),(2,-5.9)]:
        style='roundrect' if number==1 else 'oval'
        extra=' (roundrect_rratio 0.1)' if number==1 else ''
        pads.append(f' (pad "{number}" thru_hole {style} (at {x} 0) (size 2.6 1.9) (drill oval 1.9 0.85) (layers "*.Cu" "*.Mask"){extra})')
    build('E917_PHV474','C','Eaton PHV-5R4V474-R vertical pack. Pin 1 positive. Slot major axis along pitch. Factory install rear after SMT.',
          (8.95,4.8),pads,(17.3,9,14.5),'through_hole',
          [(4.95,-2.1,6.85,-2.1,'F.SilkS'),(5.9,-3.05,5.9,-1.15,'F.SilkS'),(-6.85,-2.1,-4.95,-2.1,'F.SilkS'),
           (4.95,-2.1,6.85,-2.1,'F.Fab'),(5.9,-3.05,5.9,-1.15,'F.Fab')])
    doc=(lib/'E912_WE_HCI1365.kicad_mod').read_text().replace('E912_WE_HCI1365','E917_WE_HCI1365').replace('7443551600','7443551181').replace(' C6089378','')
    envelope('E917_WE_HCI1365',13.3,14,6.5)
    save('E917_WE_HCI1365',doc)
