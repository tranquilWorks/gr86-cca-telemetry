"""F96 nominal toe geometry. Execute with targets.csv as first argument."""
import csv,math,sys
with open(sys.argv[1]) as stream:
    for row in csv.DictReader(stream):
        x=float(row['x_mm'])
        ref,pad=row['ref'],row['pad']
        extension=float(row['extension_mm'])
        tip=float(row['radius_mm'])
        tilt=float(row['stroke_mm'])*math.tan(math.radians(2))
        reg=float(row['registration_mm'])
        m = extension/2 - tip - tilt - .050
        for col in ['mask_etch_margin_mm','paste_margin_mm']:
            assert abs(m-reg-float(row[col]))<.000001
        print(ref,pad, 'max registration for >25um reserve <%.2fum, nominal margin %.2fum, at 75um registration %.2fum' % ((m-.025)*1000,(m-reg)*1000,(m-.075)*1000))
