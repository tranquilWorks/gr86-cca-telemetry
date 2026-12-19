"""Refresh active footprint metadata, and supply portable local solids for visual review."""
from collections import defaultdict
from pathlib import Path
import json
import re
from selection import require

# Generic visualization proxies where the control referred to external models or had no solid.
# These are deliberately separate from dimensioned study envelopes in build.py.
# Coordinates relative to footprint mount point, local KiCad +Y down.
SCENE={
    "C_0603":(1.6,.8,.85),"C_0805":(2.,1.25,1.25),"C_1210":(3.2,2.5,2.5),
    "R_0603":(1.6,.8,.5),"R_0805":(2,1.25,.55),"R_1206":(3.2,1.6,.6),"R_2512":(6.3,3.2,.6),
    "Abracon":(3.2,2.5,1.2),"Coilcraft_XFL":(4.3,4.3,2.1),"D_SMA":(4.6,3.,2.4),
    "D_SMC":(7.1,6.2,2.6),"D_SOD":(2.8,1.8,1.1),"E95_R1401":(1.6,.82,.55),
    "ESP32":(18.4,25.5,3.2),"Fenghua":(1.8,1.1,1.),"Hirose_UFL":(2.6,2.6,1.25),
    "HoRS":(6.3,3.2,.75),"LED_0603":(1.6,.8,.8),"Polymer":(7.3,4.3,4.3),
    "SOIC-14":(3.9,8.7,1.75),"SOIC-8":(3.9,4.9,1.75),"SOT-23":(1.75,3.05,1.45),
    "SOT-523":(.85,1.65,.9),"TI_DDF":(1.65,2.95,1.2),"TO-252":(6.1,6.5,2.4,.95,0),
    "TSSOP":(4.4,5.,1.2),"Texas_DRT":(1.,.8,.6),"USON":(1.,2.5,.6),"VSSOP":(2.3,2,1.),
    "Vishay_PHPA":(3.2,1.6,.65),"Wurth":(2.54,5.08,8.6,0,1.27),"microSD":(13.85,15.7,2.),
    "Molex_Micro-Fit_3.0_43045-0400":(10.15,9.9,10.,1.50,-3.965),
    "Molex_Micro-Fit_3.0_43045-0600":(13.15,9.9,10.,3.,-3.965),
    "Molex_Micro-Fit_3.0_43045-0800":(16.15,9.9,10.,4.5,-3.965),
}


def proxy(ref,part):
    lib=part["Footprint"].split(":")[1]
    if lib.startswith("I32_"):
        return SCENE["R_1206" if ref=="R151" else ref[0]+"_0603"]
    size,=[v for k,v in SCENE.items() if lib.startswith(k)]
    return size


def describe(f,ref,rec):
    if ref=="L121":
        s="WE-HCI 1365 7443551600. Two 4.5 x 5.0 mm lands with 6.0 mm gap. Max 14.0 x 13.3 x 6.5 mm."
    elif ref=="U121":
        s="LM5164DDAR. TI SNVSAU4D. DDA0008B 4214849/B. Pitch 1.27, span 5.4, EP 2.95 x 4.90, mask 2.71 x 3.40 mm."
    elif ref=="R153":
        s="WSLP0603 50 mOhm. Vishay 30122. Verify 1.02 x 1.02 mm pads and 0.50 mm gap before production."
    elif ref=="U403":
        s="TPS70933 DBV0005A. Pin 3 waits for 3V3_VIN. Do not connect pin 4."
    elif ref=="R1403":
        s="RNCF0603TKW1K00. Retain the F98 extended copper, mask exposure and original 0603 paste."
    elif ref=="C501":
        s="Murata GRM32ER71A476KE15L. Gap 2.0 and lands 1.0 x 2.2 mm."
    elif ref=="R165":
        s="Bourns CRM2512. Pulse proof required before release."
    elif ref in ("R169","R1131"):
        s="Shared 0603 resistor footprint. 1.90 mm pitch. Use fitted 3.01k at R169 and 360R at R1131."
    elif "I32_PROCUREMENT" in rec["Footprint"]:
        s=rec["MPN"]+" package. Apply current E9.12 pin map and per-position assembly checks."
    else:
        return
    f.SetKeywords(rec["MPN"]+" "+rec["LCSC"])
    f.SetLibDescription(s)


def align(out,b,parts,fitted,property_re):
    # Old project libraries contain hard-coded example parts. Prevent footprint
    # refresh from restoring a superseded supplier field or qualification claim.
    active=defaultdict(list)
    for r in sorted(fitted):
        active[parts[r]["Footprint"]].append(r)
    for path,refs in sorted(active.items()):
        lib,name=path.split(":")
        filename=out/"libraries"/(lib+".pretty")/(name+".kicad_mod")
        s=filename.read_text()
        fields=dict(property_re.findall(s))
        single=len({parts[r]["MPN"] for r in refs})==1
        ref=refs[0]
        anchor=b.FindFootprintByReference(ref)
        a=parts[ref]
        if "MPN" in fields or "LCSC" in fields or any(x in fields for x in ("Qualification","SupplierMPN")):
            values={k:a.get(k,"") if single else "" for k in ("Height","MPN","LCSC","SupplierMPN","Manufacturer",
                                            "ProcurementURL","ProcurementRoute","Description","Qualification","Datasheet","Assembly")}
            values["Reference"]=ref[0]+"**"
            values["Value"]=a["Value"] if len(refs)==1 else a["Value"].split()[0] if single else name
            if not single:
                values["Description"]="Shared footprint. Select the part from the placed instance."
            def edit(m):
                if m[1] not in values:return m[0]
                return m[0][:m.start(2)-m.start()]+values[m[1]]+'"'
            s=property_re.sub(edit,s)
        # Preserve shape, axes and all UUIDs.
        for k,v in (("descr",anchor.GetLibDescription()),("tags",anchor.GetKeywords())):
            if k=="tags" and not single:v="Shared package"
            if k=="descr" and "I32_PROCUREMENT" in path and not single:v="Shared resistor package. Use native symbol fields."
            if '"' not in v:
                s=re.sub(r'\('+k+' "[^"]*"\)',lambda m:'('+k+' "'+v+'")',s)
        files={tuple(m.m_Filename for m in b.FindFootprintByReference(r).Models()) for r in refs}
        if len(files)==1:
            models,=files
            if len(models)>1:
                # Drop complete nested model records only. Keep the library geometry verbatim.
                for _ in range(s.count('(model "')):
                    begin=s.index('(model "')
                    depth=0
                    for end in range(begin,len(s)):
                        depth+=(s[end]=="(")-(s[end]==")")
                        if not depth:break
                    require(depth==0,(name,"unbalanced model"))
                    s=s[:begin]+s[end+1:]
                body="".join(f'\t(model "{m}" (offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n' for m in models)
                s=re.sub(r'\s*\)\s*$',lambda _:"\n"+body+")\n",s)
            elif len(models)==1 and models[0].startswith("$"+"{KIPRJMOD}/models/"):
                s=re.sub(r'\(model "[^"]+"',lambda _: '(model "'+models[0]+'"',s)
        if filename.read_text()!=s:
            filename.write_text(s)
        check=dict(property_re.findall(s))
        for key in ("MPN","LCSC","SupplierMPN"):
            if key in check:
                require(check[key]==(a.get(key,"") if single else ""),(name,key,check[key]))
