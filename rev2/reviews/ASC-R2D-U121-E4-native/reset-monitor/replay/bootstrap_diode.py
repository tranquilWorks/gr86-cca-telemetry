"""Restore the published bootstrap-diode forward drop in an otherwise unchanged TI macro; exercise stated parasitic sensitivities."""
import argparse,hashlib,json,math,re
from pathlib import Path

def build(case,out,drop,pin_pf,local_nf,series_ohm):
    if drop not in (.75,.9) or min(pin_pf,local_nf,series_ohm)<0:raise ValueError('invalid characterized drop or parasitic')
    out.mkdir(exist_ok=True,parents=True)
    temp=27.;n=1.3;vthermal=8.617333262e-5*(273.15+temp);i0=.020/math.expm1((drop-.020*series_ohm)/(n*vthermal))
    macro=(case/'controller.lib').read_bytes()
    pattern=rb'(?mi)^(D_U4_D18[ \t]+VCC[ \t]+BST[ \t]+)D_D2([ \t]*)\r?$'
    new,nmac=re.subn(pattern,lambda m:m[1]+b'D_BOOT_MEASURED'+m[2],macro)
    if nmac!=1:raise ValueError('bootstrap macro branch count')
    model=f'.model D_BOOT_MEASURED D(Is={i0:.12g} N={n} Rs={series_ohm:g} Cjo=5p Vj=.65 M=.33 Tt=1n Tnom=27)'
    (out/'controller.lib').write_bytes(new)
    src=(case/'cold.cir').read_text();assert src.count('method=trap')==1
    src=src.replace('.include controller.lib',model+'\n.include controller.lib')
    extra=f'Cbst_package bst sw {pin_pf}p\n' if pin_pf else ''
    if local_nf:
        extra+=f'Rlocal_boot bst boot_land .12\nLlocal_boot boot_land boot_core .6n\nClocal_boot boot_core sw {local_nf:g}n\n'
    src=src.replace('method=trap','method=gear').replace('Rbst_trace bst ',extra+'Rbst_trace bst ')
    (out/'cold.cir').write_text(src)
    basis=dict(original_controller_sha256=hashlib.sha256(macro).hexdigest(),revised_controller_sha256=hashlib.sha256(new).hexdigest(),
               V_at_20mA=drop,formula_check_V=n*vthermal*math.log1p(.020/i0)+.020*series_ohm,nominal_temperature_C=temp,
               diode_series_R_ohm=series_ohm,assumed_diode_Cjo_pF=5,assumed_diode_Tt_ns=1,package_C_pF=pin_pf,
               local_cap_nF=local_nf,model=model)
    (out/'diode.json').write_text(json.dumps(basis,indent=2)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('case','out'):p.add_argument(key,type=Path)
    p.add_argument('--drop',type=float,required=True);p.add_argument('--pin-pf',type=float,default=10)
    p.add_argument('--local-nf',type=float,default=0);p.add_argument('--series-ohm',type=float,default=1)
    build(**vars(p.parse_args()))
