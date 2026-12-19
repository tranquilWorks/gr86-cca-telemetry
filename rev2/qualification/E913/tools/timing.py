"""Local sequencing ECO. Separate GPS and reservoir charge, give R156 a direct return."""
import re
import uuid


def uid(key):
    return str(uuid.uuid5(uuid.NAMESPACE_URL,"gr86:e912:rail:"+key))


def copy_ids(text):
    return re.sub(r'\(uuid "([a-f0-9-]{36})"\)',lambda m:'(uuid "'+uid(m[1])+'")',text)


def one(s,old,new=""):
    assert s.count(old)==1,old
    return s.replace(old,new)


def line(s,start):
    x,=[r for r in s.splitlines() if r.startswith(start)]
    return x


def wire(key,x,y,z,w):
    return (f'(wire (pts (xy {x} {y}) (xy {z} {w})) (stroke (width 0.23) (type default) ) '
            f'(uuid "{uid(key)}"))')


def power_sheet(s):
    # Move the return to the plane beside R156. Retain the ground flag at
    # its drawn location and join it to the old lower feedback node.
    aa,=[r for r in s.splitlines() if '(property "Reference" "R180"' in r]
    a,=[r for r in s.splitlines() if '(property "Reference" "C165"' in r]
    def move(m):
        return f"(at {float(m[1])-228.6+60.96:.4f} {float(m[2])-167.64+134.62:.4f} "
    b=copy_ids(re.sub(r'\(at ([\d.]+) ([\d.]+) ',move,a)).replace('"C165"','"C168"')
    s=one(s,aa,b)
    for token in ('(label "FB_SERIES_TRIM"','(junction (at 429.26 157.48)',
                  '(wire (pts (xy 429.26 157.48) (xy 429.26 153.67))',
                  '(wire (pts (xy 429.26 157.48) (xy 452.12 157.48))',
                  '(wire (pts (xy 452.12 175.26) (xy 452.12 177.8))'):
        s=one(s,line(s,token)+"\n")
    s=one(s,'(xy 426.72 157.48) (xy 429.26 157.48)','(xy 426.72 157.48) (xy 452.12 157.48)')
    s=one(s,'(xy 452.12 157.48) (xy 452.12 165.1)','(xy 452.12 157.48) (xy 452.12 177.8)')
    s=one(s,"1 V × (1 + 11.8k / 4.99k) = 3.365 V.","1 V × (1 + 4.7k / 2k) = 3.350 V.")
    s=one(s,"The 0R return at R180 gives a nominal","R156 returns directly to GND. Nominal")
    s=one(s,"R162 and R163 set the U152 enable ratio. C159 sets the ramp into C162.",
          "C168 delays EN at R163. C159 sets the ramp into C162.")
    # Branch on a real grid point and retain a single ground symbol.
    for x,y,z,w,i,j,label in [(45.72,116.84,76.2,116.84,60.96,116.84,"enable"),
                               (38.1,139.7,38.1,142.24,38.1,140.97,"return")]:
        old=line(s,f'(wire (pts (xy {x} {y}) (xy {z} {w}))')
        branch=[wire(label+"-1",x,y,i,j),wire(label+"-2",i,j,z,w),
                f'(junction (at {i} {j}) (diameter 1.02) (color 0 0 0 0) (uuid "{uid(label)}"))']
        if label=="enable":
            branch.append(wire("en-cap",i,j,60.96,129.54))
        else:
            branch.extend([wire("cap-gnd",60.96,139.7,60.96,j),wire("gnd-cap",i,j,60.96,j)])
        s=one(s,old,"\n".join(branch))
    return s


def gps_sheet(s):
    # Pin 3 only sees the switched rail. Pin 1 remains behind R401.
    for t in ('(wire (pts (xy 73.66 83.82) (xy 73.66 93.98))','(junction (at 73.66 83.82)',
              '(wire (pts (xy 73.66 83.82) (xy 83.82 83.82))'):
        s=one(s,line(s,t)+"\n")
    s=one(s,"(xy 60.96 83.82) (xy 73.66 83.82)","(xy 60.96 83.82) (xy 83.82 83.82)")
    label=copy_ids(line(s,'(global_label "GPS_5V_IN"'))
    label=label.replace("GPS_5V_IN","3V3_VIN").replace("60.96 80.01 0","73.66 93.98 180").replace("justify left","justify right")
    s=one(s,"U403 starts with GPS_5V_IN.","U403 waits for 3V3_VIN.")
    return one(s,'(global_label "GPS_5V_IN"',label+'\n(global_label "GPS_5V_IN"')


def local_sheet(s):
    # C1401 now belongs to the L121 side of the measurement jumper.
    token=line(s,"(wire (pts (xy 76.2 124.46) (xy 76.2 144.78)")
    label=copy_ids(line(s,'(global_label "+5V" (shape bidirectional) (at 53.34 124.46 '))
    label=label.replace("+5V","5V_SOURCE").replace("53.34 124.46","71.12 137.16")
    s=one(s,line(s,"(junction (at 76.2 124.46)"))
    s=one(s,line(s,"(wire (pts (xy 58.42 124.46) (xy 76.2 124.46)"))
    s=one(s,"(xy 76.2 124.46) (xy 109.22 124.46)","(xy 58.42 124.46) (xy 109.22 124.46)")
    return one(s,token,chr(10).join((label,wire("local1",71.12,137.16,76.2,137.16),wire("local2",76.2,137.16,76.2,144.78))))


def preboard(path):
    s=path.read_text()
    blocks=re.findall(r'^\t\(footprint .*?^\t\)$',s,flags=re.M|re.S)
    old,=[r for r in blocks if '(property "Reference" "R180"' in r]
    cap,=[r for r in blocks if '(property "Reference" "C165"' in r]
    new=copy_ids(cap.replace('"Reference" "C165"','"Reference" "C168"'))
    original="4cb2c729-1667-5442-9c3a-d8bb89b2ab32"
    path.write_text(one(s,old,one(new,original,uid(original))))


def pin_delta(old):
    assert len(old)==1145
    q=dict(old)
    assert q.pop(("R180","1"))==q[("R156","2")]=="/Power_3V3/FB_SERIES_TRIM"
    assert q.pop(("R180","2"))=="GND"
    assert q[("U403","3")]=="GPS_5V_IN"
    assert q["C1401","1"]=="+5V"
    q["C1401","1"]="5V_SOURCE"
    q.update({("U403","3"):"3V3_VIN",("R156","2"):"GND",("C168","1"):"3V3_ISO_ENABLE",("C168","2"):"GND"})
    from supervisor import NETS
    assert q.pop(("C165","1"))==q["U152","7"]==q["R159","2"]=="3V3_ENABLE"
    assert q.pop(("C165","2"))=="GND" and q["R159","1"]=="+5V"
    q.update({("U154",k):n for k,n in NETS.items()})
    q["U152","7"]=PG
    q["R159","1"]=RUN
    return q

# Only two short power paths and the new sequencing connections.
# Input trace to pin 1 no longer goes through the former pin 3 tee.
# Two branches share the (37.7205, 7.3843) start so 14 starts delete 15 tracks.
DROP={"GPS_5V_IN":{(37.3814,5.05),(36.6557,5.7757),(36.6557,6.661),(36.7404,6.7457),
        (36.9378,6.7457),(37.0819,6.7457),(37.5744,7.2381),(37.7205,7.3843),
        (37.8625,6.95),(37.1978,7.907),(34.9,8.475)},
      "/Power_3V3/FB_SERIES_TRIM":{(41.25,8.325)},"GND":{(38.8625,6.5875),(64.475,38.0)}}
MOVED=(65.475,38.)
VIAS=(("GND",(63.62,38.10)),("GND",(42.17,9.04)),("GND",(28.80,-2.9)),("3V3_VIN",(39.1,7.05)))
NEW=(
    ("GND",0,.60,[(64.72,38.0),(63.72,38.0),(63.62,38.10)]),
    ("GPS_5V_IN",0,.60,[(34.9,8.475),(35.675,8.475),(36.7,8.475)]),
    ("GPS_5V_IN",0,.49,[(36.7,8.475),(36.7,5.50),(37.15,5.05),(37.7,5.05)]),
    ("3V3_VIN",0,.20,[(37.7,6.95),(39.0,6.95),(39.1,7.05)]),
    ("3V3_VIN",2,.2,[(39.1,7.05),(39.25,7.2),(43.9,7.2)]),
    ("GND",5,.25,[(41.25,8.325),(41.455,8.325),(42.17,9.04)]),
    ("GND",0,.20,[(28.80,-2.9),(28.80,-2.65),(29.38,-2.07)]),
    ("3V3_ISO_ENABLE",0,.20,[(30.82,-2.07),(31.375,-2.625)]),
)


# Remove the old +5 V branch all the way to its junction, leaving no stub.
DROP["GND"].update(((44.3606,49.6894),(43.4599,49.6894)))
DROP["STATUS_LED"]={(63.0379,23.032),(66.6228,25.4376),(64.2173,23.0321),(63.0379,23.0321)}
DROP["CAN_TX_MCU"]={(67.1,22.75),(65.2,24.55),(65.35,24.5),(65.25,24.5)}
DROP["+5V"]={(43.45,47.9066),(42.2566,49.1),(39.2414,15.9371),(38.3383,15.9371),
             (46.8807,35.2132),(43.45,47.1802),(44.5771,46.0531),(44.5771,37.5168),(46.8807,23.5764)}
RETIRE={("GND",MOVED),("GND",(43.4599,49.6894)),("+5V",(43.45,47.9066)),("STATUS_LED",(63.0379,23.032))}
VIAS+=(("GND",(61.02,23.79)),("5V_SOURCE",(63.82,24.24)),("STATUS_LED",(62.6,22.35)))
NEW+=(
    ("CAN_TX_MCU",0,.20,[(57.2,24.55),(62.,24.55),(63.30,23.25),(66.60,23.25),(67.1,22.75)]),
    ("STATUS_LED",0,.15,[(49.8624,23.032),(61.918,23.032),(62.60,22.35)]),
    ("STATUS_LED",5,.15,[(62.6,22.35),(65.85,22.35),(66.6228,23.1228),(66.6228,25.4376)]),
    # The C1401 shunt branch carries ripple only. Account explicitly
    # for the foil resistance and loop length to the L121.2 terminal.
    ("5V_SOURCE",0,.17,[(63.82,24.24),(64.22,23.84),(65.46,23.84),(66.,24.38),
                         (66.,25.08),(64.85,26.23),(63.90,26.23),(63.48,26.65),(63.48,27.50)]),
    ("5V_SOURCE",5,.17,[(63.82,24.24),(65.365,24.24)]),
    ("GND",5,.60,[(61.02,23.79),(62.275,23.79)]),
)


# U154 has a low-level active MR input and push-pull RESET output.
PG="/Power_3V3/ISO_PG"
RUN="/Power_3V3/RUN"
DROP["GND"].add((27.775,-.5))
DROP["+5V"].update(((39.3375,-1.5),(36.2375,1.6)))
DROP["CAN1_STB"]={(40.042,7.78),(39.034,4.972),(40.042,5.98)}
DROP["3V3_ENABLE"]={(46.825,-1.5),(45.09,4.3),(44.55,4.3),(46.,7.9),(46.,6.1),
                    (46.825,8.775),(45.69,4.14),(45.25,4.14),(47.108,8.892),(45.6,8.3),(26.225,1.)}
RETIRE.update({("GND",(28.5,-.5)),("3V3_ENABLE",(46.825,-.1)),("3V3_ENABLE",(45.25,4.14))})
VIAS+=((PG,(45.25,4.14)),(PG,(35.35,.14)),(PG,(46.825,-.1)),("3V3_ENABLE",(35.68,7.2)))
NEW+=(
    (PG,5,.15,[(44.55,4.3),(45.09,4.3),(45.25,4.14)]),
    (PG,0,.18,[(35.35,.14),(37.04,-1.55),(45.375,-1.55),(46.825,-.1)]),
    (PG,3,.18,[(46.825,-.1),(46.825,2.565),(45.25,4.14)]),
    (PG,5,.18,[(35.35,.14),(35.35,3.09),(36.22,3.96)]),
    ("3V3_ISO_IN",5,.32,[(38.14,3.96),(38.68,4.5),(39.825,4.5)]),
    ("GND",5,.30,[(37.94,5.96),(38.8225,5.96),(38.8625,6.)]),
    ("CAN1_STB",5,.20,[(37.56,2.95),
                        (37.14,3.37),(37.14,4.56),(37.54,4.96),(39.03,4.96),(40.042,5.972),(40.042,7.78)]),
    (RUN,5,.20,[(36.22,5.96),(36.22,6.73),(37.33,7.84),(37.33,8.675)]),
    ("3V3_ENABLE",5,.20,[(35.68,8.675),(35.68,7.2)]),
    ("3V3_ENABLE",3,.15,[(26.225,1.),(35.38,1.),(39.3,1.)]),
    ("3V3_ENABLE",3,.15,[(35.38,1.),(35.38,6.02),(35.68,6.32),(35.68,7.2)]),
    ("3V3_ENABLE",3,.15,[(45.6,8.3),(46.192,8.892),(47.108,8.892)]),
)


# Direct GPS takeoff at the first edge of R401. End the +5 V route
# on the pad without passing beyond it and doubling back through two vias.
# Connect the two retained +5 V barrels across In2 with a short, wide trace.
DROP["GPS_5V_IN"].update({(37.1978,8.475),(37.325,8.6022)})
DROP["+5V"].update({(36.4679,9.4071),(36.8091,9.7483),(69.4999,33.3091),
                     (69.6117,33.4209),(69.6117,36.2445)})
DROP["5V_SOURCE"]={(66.3,36.5)}
VIAS+=(("GND",(71.475,36.175)),)
RETIRE.update({("GND",(70.8101,37.2564)),("+5V",(36.4679,9.4071)),("+5V",(69.4999,33.3091))})
NEW+=(
    ("GPS_5V_IN",0,.60,[(35.675,8.475),(35.675,10.20)]),
    ("+5V",0,.60,[(38.3383,10.3805),(38.1578,10.20),(37.325,10.20)]),
    ("+5V",2,1.04,[(69.4625,36.3937),(69.4625,36.0541),(66.7175,33.3091)]),
    # Separate the two loads at a Y. Keep the R128 leg clear of the
    # adjacent 3V3 barrel and enter the pad on its centre line.
    ("5V_SOURCE",0,1.00,[(65.5,33.85),(66.,34.35),(66.,36.30),(66.435,36.735),(66.435,38.)]),
)

# Provide iron access to the two C407 tails, above the MCU enable divider.
# Keep both existing vias. R167 pad 2 now lands on the old 45-degree segment.
for circuit,starts in (
    ("GND",{(39.825,-7.5)}),
    ("3V3_ENABLE",{(32.5,-8.6),(33.075,-8.6)}),
    ("3V3_BUCK_ENABLE",{(35.825,-7.5),(35.538,-7.189999),(35.321999,-7.189999)})):
    DROP.setdefault(circuit,set()).update(starts)
NEW+=(
    ("3V3_ENABLE",0,.15,[(32.5,-8.6),(33.375,-8.6),(33.975,-8.)]),
    ("3V3_BUCK_ENABLE",0,.15,[(35.625,-8.),(38.175,-8.)]),
    ("3V3_BUCK_ENABLE",0,.20,[(34.962,-6.83),(35.625,-7.493),(35.625,-8.)]),
)
import winding
for key,starts in winding.DROP.items():
    DROP.setdefault(key,set()).update(starts)
RETIRE.update(winding.RETIRE)
VIAS+=winding.VIAS
NEW+=winding.NEW

# The old R1301 escape folded back across a 65 um slot and entered
# the same via twice. Exit the barrel at 45 degrees in the pad direction.
DROP["IMU_INT_MCU"]={(57.4875,59.66),(56.265,59.66),(56.212,59.713),(56.299813,59.925)}
NEW+=(("IMU_INT_MCU",0,.20,[(57.4875,59.66),(57.7525,59.925),(58.45,59.925)]),)
# Clear J1201's locating post. Keep both USB lanes unchanged.
RETIRE.add(("GND",(17.16,-4.445)))
VIAS+=(("GND",(17.16,-4.58)),)


# Adjacent VCC pads at U151. A symmetric split at the bypass replaces
# overlapping traces. Bring both VIN pads to the feed at the land edge.
# U501 connects adjacent OUT pins before the two branch vias.
NEW+=(
    ("3V3_VCC_INTERNAL",5,.30,[(29.975,12.),(30.08,12.),(30.755,12.675),(32.1375,12.675)]),
    ("3V3_VCC_INTERNAL",5,.30,[(30.08,12.),(30.705,11.375),(32.1375,11.375)]),
    ("3V3_VCC_INTERNAL",5,.30,[(32.1375,12.675),(32.1375,13.325)]),
    ("3V3_VIN",5,.40,[(37.8625,12.675),(38.275,12.675)]),
    ("3V3_VIN",5,.50,[(38.275,12.675),(38.80,13.20)]),
    ("3V3_VIN",5,.40,[(37.8625,13.325),(38.675,13.325),(38.80,13.20)]),
    ("OIL_EFUSE_OUT",5,.45,[(21.4,27.125),(21.4,27.775)]),
    ("+3V3",5,.45,[(43.175,19.),(43.175,19.225),(42.45,19.95)]),
    # Give the R204 tap an explicit graph vertex within the pad. It
    # lies on the centreline of the existing 0.60 mm diagonal trunk.
    ("+3V3",5,.60,[(74.9908,8.2379),(75.5037,7.725),(77.4287,5.8)]),
    ("+3V3",5,.40,[(76.5,10.25),(76.5,11.20),(75.75,11.20),(75.225,11.725)]),
    ("+3V3",5,.40,[(75.225,13.9),(75.425,13.9)]),
    ("+3V3",5,.26,[(75.225,16.725),(76.4,17.90),(76.8,17.90)]),
    # R111 taps the switched-rail via near the U101 sense branch.
    ("PROTECTED_12V",0,.18,[(28.30,23.9427),(29.7573,25.4),(35.475,25.4),
                           (37.45,27.375),(37.685,27.375),(38.34,26.72)]),
    ("PROTECTED_12V",5,.25,[(35.1125,30.825),(36.24,30.825),(37.115,29.95),(37.8046,29.95),(37.9951,29.7595)]),
)


# Join the two existing CMD barrels on the approach to the pull-up,
# with one centred J801 entry. Keep the SD clock and D0-D3 untouched.
# Terminate both AUX3 branches on C931, eliminating the duplicate stub.
NEW+=(
    ("SD_CMD",0,.20,[(79.7605,64.425),(80.975,64.425),(81.765,64.425),(82.04,64.15)]),
    ("SD_CMD",0,.20,[(82.04,64.15),(82.4442,63.7458),(82.4442,63.4996)]),
    ("AUX3_FILTER",5,.20,[(72.0875,68.05),(72.0875,65.3925),(71.24,64.545)]),
    ("AUX3_FILTER",5,.20,[(71.24,64.545),(69.88,64.545),(69.5,64.925)]),
    ("AUX3_FILTER",5,.20,[(71.24,64.545),(70.5,63.805),(70.5,63.75)]),
)


# The old free-angle 5 V return to the reservoir clipped the L3 ground
# zone into three very thin slivers in a K10 export. Retain both barrels.
# A 45-degree approach and 0.9 mm width give <= the old squares and
# centre the vertical run between the SCL and ground barrels.
# Pick up U121 feedback at the common feed to the two ceramics. Keep
# the reservoir and TP122 at C127.1. Avoid a sense tap inside the arm.
NEW+=(
    ("5V_SOURCE",0,1.30,[(65.5,30.25),(65.5,33.85),(63.65,35.7)]),
    ("5V_SOURCE",0,1.80,[(63.65,35.7),(61.56,35.7)]),
    ("5V_SOURCE",0,1.0,[(61.56,38.),(61.56,35.7)]),
    ("5V_SOURCE",0,.90,[(61.56,35.7),(61.10,36.16),(57.1,36.16),(56.38,36.88),(56.38,38.)]),
    ("5V_SOURCE",0,.20,[(55.,36.5),(55.48,36.5),(56.71,35.27),(61.13,35.27),(61.56,35.7)]),
    ("5V_SOURCE",0,.70,[(55.48,39.16),(56.38,38.26),(56.38,38.)]),
)
DROP["5V_SOURCE"].update({(51.24,49.56),(55.32,44.44)})
NEW+=(("5V_SOURCE",2,.9,[(51.24,49.56),(51.24,49.),(55.2875,44.9525),
                          (55.2875,39.3525),(55.48,39.16)]),)


NEW+=(
 ("FUSED_12V",0,2.,[(15.275,32.5),(19.658,32.5)]),
 ("FUSED_12V",0,1.3,[(20.578,31.58),(19.658,32.5),(20.578,33.42)]),
 ("REV_BLOCKED_12V",0,1.5,[(24.52,32.5),(27.30,32.5),(30.80,29.),(32.04,29.)]),
 ("REV_BLOCKED_12V",0,.60,[(24.52,32.5),(25.,32.98),(25.,34.8)]),
 ("REV_BLOCKED_12V",0,.60,[(29.5,26.7),(29.74,26.7),(32.04,29.)]),
)

# Clear the PowerDI-5 tab and separate it from low-voltage control nodes.
RETIRE.update({("PROTECTED_12V",(24.625,32.925)),("PROTECTED_12V",(25.2,36.575)),
               ("OIL_DVDT",(17.345,39.8302))})
VIAS+=(("OIL_DVDT",(26.17,39.15)),("PROTECTED_12V",(30.125,34.90)),
       ("CAN_RX_MCU",(33.825,41.20)))
NEW+=(
    ("OIL_OVP",2,.20,[(11.1623,32.2213),(17.2831,32.2213),(19.5724,29.932)]),
    ("OIL_DVDT",3,.20,[(23.1427,28.2865),(23.1427,29.78),(28.24,34.8773),
                       (28.24,37.08),(26.17,39.15)]),
    ("OIL_DVDT",2,.20,[(26.17,39.15),(26.17,43.0552),(26.305,43.1902)]),
    ("PORT_FAULT_N",3,.20,[(22.9801,27.2389),(23.78,28.0388),(23.78,29.74),(24.28,30.24),(24.81,30.24),
                           (29.12,34.55),(29.12,37.60),(26.8754,39.8446),(21.368,39.8446)]),
    ("PROTECTED_12V",2,.18,[(37.9951,29.7595),(33.4155,29.7595),(29.425,33.75),
                            (29.425,34.33),(29.995,34.9),(30.125,34.9)]),
    ("PROTECTED_12V",0,.18,[(30.125,34.9),(27.375,34.9),(24.5375,37.7375),(24.5375,38.)]),
    ("CAN_RX_MCU",2,.20,[(25.2,18.7),(25.2,25.325),(27.25,27.375),(27.25,34.625),(33.825,41.2)]),
    ("CAN_RX_MCU",0,.20,[(33.825,41.2),(41.95,41.2),(42.63,40.52),(43.76,40.52),
                         (44.07,40.83),(44.97,40.83),(45.1,40.7)]),
)

DROP["+5V"].update({(72.,38.2),(69.6625,38.2)})
NEW+=(("+5V",0,.60,[(72.12,38.08),(69.5425,38.08),(69.4625,38.)]),)

# Clear the shifted TP121 fixture target with one bevel instead of
# the eleven short chords in the old path. Retain the line to the via.
DROP["CAN_RX_MCU"]={(77.8,33.1),(73.1,37.8),(73.1,38.5),(73.,38.6),(73.,38.7),(72.9,38.8),
                    (72.9,38.9),(72.7,39.1),(72.6,39.1),(72.5,39.2),(72.4,39.2),(72.3,39.3)}
NEW+=(("CAN_RX_MCU",0,.20,[(77.8,33.1),(73.29,37.61),(73.29,38.43),(72.42,39.3),(71.2,39.3)]),)

# Give the U151 input damper its own toe and take CAN1_STB down
# the centre of the gap. Approach C161 on its axis. Preserve the
# PG connection and its through via as well as the supply barrel.
NEW+=(
    ("+5V",5,.90,[(36.2375,1.6),(36.3875,1.45),(37.485,1.45)]),
    ("3V3_ISO_IN",5,.70,[(40.935,1.45),(40.935,2.32),(39.825,3.43),(39.825,4.5)]),
    ("GND",5,.2,[(41.375,4.5),(41.375,3.345),(42.10,2.62),(42.10,2.40),(42.50,2.0)]),
    ("CAN1_STB",5,.20,[(40.6,-.7),(39.21,.69),(39.21,2.45),(38.71,2.95),(37.56,2.95)]),
)

# E9.13. Restrict rework to the two local escapes, in board mm.
# Enter the TVS pair earlier. Widen both channels and the common return.
# Keep the original stitch, adding a second connection to both references.
NEAR_TVS = (69.69, 77.75)
VIAS += (("GND", NEAR_TVS),)
REMOVE_913 = {
    ("OIL_SIG", 5, .35): {(69.,76.25), (70.5,76.25), (71.05,76.8)},
    ("OIL_5V", 5, .50): {(69.,79.25), (70.5,79.25), (71.05,78.7)},
    ("GND", 5, .60): {(70.1125,77.75), (69.955,77.75), (69.87,77.835)},
    ("GND", 0, .30): {(18.025,25.5)},
    ("OIL_EFUSE_OUT", 0, .66): {(20.6,25.95)},
}
NEW += (
    ("OIL_SIG",5,.48,[(69.,76.25),(69.65,76.90),(71.8,76.90),(71.9,76.80),(72.7875,76.80)]),
    ("OIL_5V",5,.66,[(69.,79.25),(69.55,78.70),(72.7875,78.70)]),
    ("GND",5,.80,[(70.9125,77.75),NEAR_TVS]),
    ("GND",5,.60,[NEAR_TVS,(69.175,77.75),(69.09,77.835)]),
    ("GND",0,.30,[(18.025,25.35),(18.025,24.70)]),
    ("OIL_EFUSE_OUT",0,.66,[(20.60,25.95),(20.,25.35),(19.575,25.35)]),
)

def del_key(net,point,l,width):
    if tuple(point) in REMOVE_913.get((net,l,width),()): return True
    if l==5:
        if net=="+5V" and tuple(point) in ((36.2375,1.6),(37.0375,1.6)):return True
        if net=="3V3_ISO_IN" and point[0]==40.0625:return True
        if net=="GND" and point[0]==41.375 and 3<=point[1]<=4.5:return True
        if net=="CAN1_STB" and point[0] in (39.034,38.656) and point[1]<=2.95:return True
    x,y=point
    if net=="5V_SOURCE" and l==0:
        if (x,y)==(56.525,38.):return width==.25
        if (x,y)==(65.5,35.7):return width in (.8,1.2)
        if (x,y)==(65.5,30.25):return width==1.2
        if (x,y) in ((61.525,38.),(56.525,36.55),(55.48,39.16),(56.44,38.2)):return True
    if net=="OIL_OVP" and l==0:return True
    if net=="OIL_DVDT" and l in (0,3):return True
    if net=="PORT_FAULT_N" and l==0 and x<24:return True
    if net=="CAN_RX_MCU" and l==0 and x<64.9 and y>=18.7:return True
    if net=="PROTECTED_12V" and (l==0 and 24.4<x<27.2 and y>24.8 or l==5 and x<27 and y>=29.5):return True
    if net=="FUSED_12V" and l==0:return tuple(point)==(15.275,32.5)
    if net=="REV_BLOCKED_12V" and l==0:
        return tuple(point) in ((27.24,32.5),(29.54,30.2),(26.8,32.5),(25.,34.3),(29.5,26.7))
    if net=="5V_SOURCE" and tuple(point) in ((51.24,49.56),(55.32,44.44)):return l==2
    if net=="+5V" and tuple(point)==(36.2375,1.6):return l==0
    if net=="+5V" and tuple(point)==(38.3383,15.9371):return l==2
    x,y=point
    if net=="SD_CMD" and l==0 and 80.9<x<82.5 and 63<y<65:return True
    if net=="AUX3_FILTER" and l==5 and y>63:return True
    if net=="PROTECTED_12V":
        if l==0 and width==.15 and x>26.56 and y<=29.76 and (x,y)!=(26.8,28.75):return True
        if l==5 and x>33:return True
    if l==5:
        if net=="+3V3" and (x,y)==(74.9908,8.2379):return True
        if net=="3V3_VCC_INTERNAL":return True
        if net=="3V3_VIN" and 37.8625<=x<=38.8 and 12.675<=y<=13.325 and width<.85:return True
        if net=="OIL_EFUSE_OUT" and (x,y) in ((21.4,27.125),(21.85,27.125),(22.30,27.575)):return True
        if net=="+3V3" and 74.9<x<76.8 and 7<y<=17.9 and width<.6:return True
        if net=="+3V3" and 43<=x<43.7 and 18<y<=21:return True
    return tuple(point) in DROP.get(net,())


def digest(old,new):
    from collections import Counter
    import json
    def counts(a):
        return Counter(json.dumps(r,sort_keys=True) for r in a)
    keep=[r for r in old["t"] if not del_key(r["n"],r["a"],r["l"],r["w"])]
    assert len(old["t"])==5301 and len(old["v"])==808
    assert len(keep)+545+11==5301
    fresh=[dict(n=n,l=l,w=w,a=list(a),b=list(b)) for n,l,w,ps in NEW for a,b in zip(ps,ps[1:])]
    assert counts(keep+fresh)==counts(new["t"])
    other=[v for v in old["v"] if (v["n"],tuple(v["xy"])) not in RETIRE]
    assert len(other)==786
    assert counts(other+[dict(n=n,xy=list(v),w=.6,d=.3) for n,v in VIAS])==counts(new["v"])
    return len(keep),len(fresh)


def reroute(b,k,ids):
    def xy(a):return k.VECTOR2I(round(a[0]*1e6),round(a[1]*1e6))
    def net(n):return b.FindNet(n)
    def add(x,i):
        ids[x.m_Uuid.AsString()]=uid(i)
        b.Add(x)
    from supervisor import NETS
    for n in (PG,RUN):
        assert not b.FindNet(n)
        b.Add(k.NETINFO_ITEM(b,n))
    for r,p,n in [*(("U154",p,n) for p,n in NETS.items()),("U152","7",PG),("R159","1",RUN),("C1401","1","5V_SOURCE"),("U403","3","3V3_VIN"),("C168","1","3V3_ISO_ENABLE"),("R156","2","GND")]:
        b.FindFootprintByReference(r).FindPadByNumber(p).SetNet(net(n))
    existing=b.GetTracks()
    vias=[v for v in existing if isinstance(v,k.PCB_VIA)]
    drop=[t for t in existing if not isinstance(t,k.PCB_VIA) and del_key(t.GetNetname(),[u/1e6 for u in t.GetStart()],{k.F_Cu:0,k.In2_Cu:2,k.In3_Cu:3,k.B_Cu:5}.get(t.GetLayer(),-1),t.GetWidth()/1e6)]
    assert len(drop)==545+11,len(drop)
    for t in drop:b.Delete(t)
    retired=[v for v in vias if (v.GetNetname(),tuple(u/1e6 for u in v.GetPosition())) in RETIRE]
    assert len(retired)==22
    for v in retired:b.Delete(v)
    for i,(n,l,w,ps) in enumerate(NEW):
        for j,(a,c) in enumerate(zip(ps,ps[1:])):
            t=k.PCB_TRACK(b)
            t.SetLayer({5:k.B_Cu,0:k.F_Cu,2:k.In2_Cu,3:k.In3_Cu}[l])
            t.SetNet(net(n))
            t.SetStart(xy(a))
            t.SetEnd(xy(c))
            t.SetWidth(round(w*1e6))
            add(t,f"track:{i}:{j}")
    for i,(n,point) in enumerate(VIAS):
        v=k.PCB_VIA(b)
        v.SetPosition(xy(point))
        v.SetDrill(300000)
        v.SetWidth(600000)
        v.SetNet(net(n))
        v.SetLayerPair(k.F_Cu,k.B_Cu)
        add(v,f"via:{i}")
    b.Remove(net("/Power_3V3/FB_SERIES_TRIM"))
