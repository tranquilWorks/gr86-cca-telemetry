"""U154 power-on blanking. Replace the old C165 symbol and footprint before native loading."""
import re
from timing import uid, one, wire, line, copy_ids

NAME="MAX811M_E912"
FP="E912_MAX811M_U4"
PADS=[(-.76,1.,.94),(.96,1.,.55),(.96,-1.,.55),(-.96,-1.,.55)]
NETS={"1":"GND","2":"/Power_3V3/RUN","3":"/Power_3V3/ISO_PG","4":"3V3_ISO_IN"}
PIN=("GND","~{RESET}","~{MR}(PU)","VCC")
# MR is internally biased. Model its 10–30 k pull-up as a passive load on
# open-drain PG. KiCad cannot express an input with an internal pull-up.
# Native net membership and the release threshold are checked separately.
TYPE=("power_in","output","passive","power_in")
ANCHOR="4cb2c729-1667-5442-9c3a-d8bb89b2ab32"


def library(s,prefix=""):
    tag=f'(symbol "{prefix}C_c0ebb9c"'
    size='(effects (font (size 1.27 1.27)))'
    pins=[]
    for i,(x,y,a) in enumerate([(0,-12.7,90),(-15.24,0,0),(15.24,0,180),(0,12.7,270)]):
        pins.append(f'(pin {TYPE[i]} line (at {x} {y} {a}) (length 5.08) '
                    f'(name "{PIN[i]}" {size}) (number "{i+1}" {size}))')
    symbol=(f'(symbol "{prefix}{NAME}" (pin_names (offset 1.27)) (in_bom yes) (on_board yes) '
            f'(property "Reference" "U" (at 5.08 12.7 0) {size}) '
            f'(property "Value" "MAX811M" (at 5.08 10.16 0) {size}) '
            f'(property "Footprint" "RevB:{FP}" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes))) '
            f'(symbol "{NAME}_0_1" (rectangle (start -10.16 7.62) (end 10.16 -7.62) '
            f'(stroke (width 0.254) (type default)) (fill (type background)))) '
            f'(symbol "{NAME}_1_1" {" ".join(pins)}))')
    return one(s,tag,symbol+"\n"+tag)


def schematic(s):
    s=library(s,"H2:")
    for key in ('(wire (pts (xy 220.98 128.27)','(wire (pts (xy 228.6 152.4) (xy 228.6 162.56)',
                '(wire (pts (xy 228.6 172.72)','(wire (pts (xy 228.6 180.34)',
                '(junction (at 228.6 152.4)','(junction (at 228.6 180.34)'):
        for row in [r for r in s.splitlines() if r.startswith(key)]:
            s=one(s,row+"\n")
    s=one(s,line(s,'(wire (pts (xy 220.98 152.4)')+"\n")
    s=one(s,'(xy 228.6 152.4) (xy 241.3 152.4)','(xy 220.98 152.4) (xy 241.3 152.4)')
    s=one(s,line(s,'(wire (pts (xy 177.8 152.4)')+"\n")
    s=one(s,line(s,'(junction (at 193.04 152.4)')+"\n")
    def symbol(r):
        old,=[row for row in s.splitlines() if row.startswith('(symbol (lib_id') and f'"Reference" "{r}"' in row]
        return old
    old=symbol("C165")
    # Keep the sheet and project paths. Assign a fresh identity to the new IC.
    new=old.replace("C_c0ebb9c",NAME).replace("C165","U154").replace(ANCHOR,uid("U154"))
    new=new.replace("228.6 167.64","246.38 128.27").replace("231.2416 166.2176","251.46 113.538").replace("231.2416 169.0624","251.46 116.84")
    new=new[:new.index('(pin "')]+''.join(f'(pin "{n}" (uuid "{uid("U154pin"+n)}")) ' for n in NETS)+new[new.index('(instances'):]
    g=symbol("#PWR05008")
    ground=g.replace("228.6","269.24")
    flag=copy_ids(g).replace("228.6","246.38").replace("182.88","140.97").replace("179.9336","138.0236").replace("#PWR05008","#PWR05007")
    label=copy_ids(line(s,'(global_label "3V3_ISO_IN"'))
    label=label.replace("91.44 67.31 0","246.38 115.57 180").replace("justify left","justify right")
    def local(name,x,y):
        return (f'(label "{name}" (at {x} {y} 0) (effects (font (size 1.2446 1.2446)) '
                f'(justify left bottom)) (uuid "{uid(name+str(x))}"))')
    add=(new,label,local("ISO_PG",261.62,128.27),local("ISO_PG",180.34,152.4),
         wire("pg",177.8,152.4,180.34,152.4),local("RUN",220.98,128.27),
         wire("run",220.98,128.27,231.14,128.27),wire("limit",220.98,128.27,220.98,132.08),wire("R167ret",269.24,180.34,269.24,182.88))
    s=one(s,symbol("#PWR05007"),flag)
    s=one(s,g,ground)
    s=one(s,old,"\n".join(add))
    s=one(s,"R160 and R161 sense the isolated input. When U152 releases PG, R159",
          "R160 and R161 set PG. U154 holds RUN low for 140–560 ms after PG")
    s=one(s,"charges C165. R166 and R167 divide this voltage for the buck enable pin.",
          "releases. R159 limits gate current. R166 and R167 divide RUN for EN.")
    return one(s,"U152 releases the buck through PG.","U154 times the release after PG.")


def outline():
    # ADI 90-0183D. Wide pin 1 shifted inward by e1 from 21-0052J.
    items=[]
    def add(body):items.append(body+f' (uuid "{uid("U4geo"+str(len(items)))}"))')
    for x,y,layer,w in [(1.77,1.91,"F.CrtYd",.05),(1.5,.7,"F.Fab",.1)]:
        add(f'(fp_rect (start {-x} {-y}) (end {x} {y}) (stroke (width {w}) (type solid)) (fill none) (layer "{layer}")')
    add('(fp_line (start -1.5 -.38) (end -1.5 .38) (stroke (width .12) (type solid)) (layer "F.SilkS")')
    add('(fp_line (start 1.5 -.38) (end 1.5 .38) (stroke (width .12) (type solid)) (layer "F.SilkS")')
    add('(fp_circle (center -1.54 1.28) (end -1.43 1.28) (stroke (width .08) (type solid)) (fill solid) (layer "F.SilkS")')
    add('(fp_line (start -1.5 .18) (end -.98 .7) (stroke (width .1) (type solid)) (layer "F.Fab")')
    for i,(x,y,w) in enumerate(PADS):
        add(f'(pad "{i+1}" smd rect (at {x} {y}) (size {w} 1.31) (layers "F.Cu" "F.Mask" "F.Paste") '
            f'(pinfunction "{PIN[i]}") (pintype "{TYPE[i]}")')
    return "\n".join(items)


def preboard(path):
    s=path.read_text()
    cap,=[r for r in re.findall(r'^\t\(footprint .*?^\t\)$',s,re.M|re.S) if '(property "Reference" "C165"' in r]
    head=cap[:cap.index('\t\t(fp_')]
    head=head.replace("RevB:I32_PROCUREMENT_C165","RevB:"+FP).replace(ANCHOR,uid("U154")).replace('"C165"','"U154"')
    head=head.replace('(at 0 -1.8 0)','(at 0 -2.6 0)').replace('edd51990-3d8b-5da9-aaca-912f53b24a1e',uid('U154pcb'))
    shape=outline()
    path.write_text(one(s,cap,head+shape+"\n\t)"))
    lib=path.parent/"libraries/RevB.pretty"/(FP+".kicad_mod")
    assert not lib.exists()
    lib.write_text(f'(footprint "{FP}" (version 20241229) (generator "pcbnew") (layer "F.Cu") (attr smd) '
        '(property "Reference" "U**" (at 0 -2.6 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness .15)))) '
        '(property "Value" "MAX811M" (at 0 2.6 0) (layer "F.Fab") (effects (font (size 1 1) (thickness .15)))) '
        +shape+")\n")
