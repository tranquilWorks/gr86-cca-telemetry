"""TI DSE0006A land and stencil, mechanical drawing 4220552/B."""
from pathlib import Path

def write(directory):
    name='TI_DSE0006A'
    rows=[f'(footprint "{name}" (version 20241229) (generator "pcbnew") (layer "F.Cu")',
          '(descr "TI DSE0006A WSON, 1.5 by 1.5 mm. https://www.ti.com/lit/ml/mpds287a/mpds287a.pdf") (attr smd)',
          '(property "Reference" "REF**" (at 0 -1.45) (layer "F.SilkS") (effects (font (size .65 .65) (thickness .12))))',
          '(property "Value" "TI_DSE0006A" (at 0 1.5) (layer "F.Fab") (effects (font (size .65 .65) (thickness .1))))',
          '(fp_rect (start -.75 -.75) (end .75 .75) (stroke (width .10) (type default)) (fill none) (layer "F.Fab"))',
          '(fp_rect (start -1.30 -1.00) (end 1.25 1.00) (stroke (width .05) (type default)) (fill none) (layer "F.CrtYd"))',
          '(fp_circle (center -1.12 -.89) (end -1.07 -.89) (stroke (width .1) (type default)) (fill solid) (layer "F.SilkS"))']
    for n,x,y in [(1,-.6,-.5),(2,-.6,0),(3,-.6,.5),(4,.6,.5),(5,.6,0),(6,.6,-.5)]:
        # 1–3 use mask-defined lands. Metal extends 0.05 mm beyond the specified opening.
        left=n<=3; aperture=.8 if n==1 else .7
        width=aperture+(.1 if left else 0);height=.35 if left else .25
        rows.append(f'(pad "{n}" smd roundrect (at {x} {y}) (size {width:.2f} {height:.2f}) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio {(.10 if left else .05)/height:.8g}) (solder_mask_margin {-.05 if left else .04}) (solder_paste_margin {-.05 if left else 0}))')
    (Path(directory)/(name+'.kicad_mod')).write_text('\n'.join(rows)+'\n)\n')
