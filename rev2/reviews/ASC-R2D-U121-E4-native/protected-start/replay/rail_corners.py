"""Apply the DC resistance and leakage extrema to an issued transient stimulus."""
import csv,re
def apply_dc(src,parts,corner,extrema):
    which='lowest_rail' if corner=='cold' else 'highest_rail'
    r=next(row for row in extrema if row['extremum']==which)
    for name,value in [('Rupper',r['R122']),('Rbottom',r['R123']),('Rbottom2',r['R132']),('Rauxupper',float(r['R135'])+float(r['R150'])),('Rauxlower',r['R136']),('Rbypass',r['R129'])]:
        src,n=re.subn(r'(?m)^('+name+r' \S+ \S+) [^\n]+',lambda m:m[1]+' '+str(value),src);assert n==1
    return src.replace('Rupper za fb',f"Ioffset fb 0 {float(r['input_bias_A'])+float(r['diode_leakage_A'])}\nRupper za fb")
