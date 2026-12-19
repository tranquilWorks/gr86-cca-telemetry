"""Replay the released stimuli against native E9.12 connectivity, with explicit new component limits."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from selection import HOME, require, select

SOURCE = HOME.parents[1] / "reviews/ASC-R2D-B3-E6-engineering"
OPTIONS = "23700,8450,10000,22000,261000,2,100,66,6"
EXPECTED = {
    "R114": "KTR03EZPF6203", "R102": "TNPW12062M00BEEA", "R103": "RT0603BRD07105KL",
    "R121": "RT0603BRD0723K7L", "R124": "RT0603BRD078K45L", "R132": "RT0603BRD0710KL",
    "R134": "RT0603BRD0711KL", "R122": "TNPW080522K0BEEA", "R123": "TNPW0603261KBEEA",
    "C125": "C0603C153G4GACTU", "C126": "C0603C103F3GACTU", "C102":"C1608C0G2A682J080AC",
    "C129":"C3225X7R2A225K230AB", "R129":"RT0603BRD075K11L", "L121":"7443551600",
    "C131":"16SVT100M", "C136":"16SVT100M",
    "C124": "CL10B222KB8NNNC", "C1401": "CL32B226KAJNNNE", "C401":"CL32B106KBJNNNE", "C1402": "CL32B106KBJNNNE",
    "R133": "RT0603BRB07180KL", "U121": "LM5164DDAR", "U152": "TPS22953DQCR", "R137":"RT0603BRD07390RL",
}
VALUES={
    "C1401":("10u","22u"),"C401":("22u","10u"),
    "R102":("3.3M","2M"),"R103":("169k","105k"),"R114":("576k","620k"),
    "R121":("34.8k","23.7k"),"R122":("1.33k","22k"),"R123":("15.8k","261k"),
    "R124":("43.2k","8.45k"),"R129":("22k","5.11k"),"R132":("2.2k","10k"),
    "R134":("10k","11k"),"R137":("120R","390R"),"C102":("4.7n","6.8n"),
    "C125":("2.2n","15n"),"C126":("560p","10n"),"C129":("10u","2.2u"),
    "C131":("220u","100u"),"C136":("220u","100u"),"L121":("15u","6u"),
    "U121":("LM5164QDDARQ1","LM5164DDAR"),"U152":("TPS22953-Q1","TPS22953"),
}
DIGESTS = {
    "power/passives.cpp": "0710ac942efb54cec6e02d78056279c73cf26ad23cc8dc5c9726f76797925506",
    "power/model.py": "2b62e2c8b265fc6f37715e964c8ead46f6e0c4bc7f49be55c8f41d98f8ec094b",
    "power/model-contract.json": "9691690596b8b0fabe9a3494c0d0f6b055f9c0ffec4c02f6aeff3c8a1ca2ca55",
    "power/limits.py": "699d201d2edd7f2cd47174d13c346f141b76d536b602035dd8e1684dc9f9a659",
    "power/design.py": "c885c18faadbaca724fd4a586d2694b2b300773cad1409c40a4e9500c26cddd5",
    "power/regulated.py": "ecdd07b0492bc74ae05aabdcb93ca91493741022f4bc474c4dd83089a2d19bac",
    "power/issued/main.csv": "d36b84aecce3cf542226d480ce74bf924da38eff6e58e064ed32ba40920bf9e7",
    "power/issued/uvlo.csv": "8e8b2f4d81341ea1f5d06e2c1a21803cca17509e157e6ac7a6a2f37e80aa5c71",
    "power/issued/timing.csv": "8423ca1b07047907bb653e4ef5ed9786f132ae7582f714172313dec89991e299"
}
def retrofit(path, old, new, count=1):
    s = path.read_text()
    require(s.count(old)==count, (path,old))
    path.write_text(s.replace(old,new))


def prepare(work):
    require(sys.flags.optimize==0, "Python assertions must be enabled")
    parts, _, _ = select()
    for relative, digest in DIGESTS.items():
        require(hashlib.sha256((SOURCE / relative).read_bytes()).hexdigest()==digest,relative)
    work.mkdir(parents=True,exist_ok=True)
    for name in ("results", "evidence"):
        (work/name).mkdir()
    power = work/"power"
    for name in ("power","reference"):
        shutil.copytree(SOURCE/name,work/name)
    for src in ("checks/native.xml","assembly/BOM.csv"):
        shutil.copyfile(HOME/src,work/"evidence"/Path(src).name)
    contract = power/"model-contract.json"
    spec = json.loads(contract.read_text())
    require({r:parts[r]["MPN"] for r,x in spec.items() if parts[r]["MPN"] not in x["parts"]}==EXPECTED,
            "model migration must be explicit")
    for ref,mpn in EXPECTED.items():
        value = parts[ref]["Value"].split()[0]
        old,expected=VALUES.get(ref,(value,value))
        require(list(spec[ref]["parts"].values())==[old] and expected==value,ref)
        spec[ref]["parts"]={mpn:value}
    require(spec["L121"]["winding"]==dict(MPN="SRP1265A-150M",tolerance=.2,DCR_max_25C_ohm=.028,
            Irms_A=9,Isat_A=12.5),"control winding")
    spec["L121"]["winding"]=dict(MPN="7443551600",tolerance=.2,DCR_max_25C_ohm=.00943,Irms_A=12,Isat_A=14)
    # The front end drives the regulator through a separate pre-sense capacitor.
    require("C103" not in spec and parts["C103"]["MPN"]==EXPECTED["C129"],"C103")
    spec["C103"]=dict(parts={EXPECTED["C129"]:"2.2u"},pins={"1":"PROTECTED_12V","2":"GND"})
    require(spec["C1401"]["pins"]=={"1":"+5V","2":"GND"},"original remote branch")
    spec["C1401"]["pins"]["1"]="5V_SOURCE"
    from supervisor import NETS
    require(spec["U152"]["pins"]["7"]=="3V3_ENABLE","control PG")
    spec["U152"]["pins"]["7"]=NETS["3"]
    for ref,mpn,val,pins in (
        ("U153","TPS22953DQCR","TPS22953",{"1":"+3V3","2":"+3V3","3":"+3V3","4":"3V3_BULK_ENABLE",
            "5":"GND","6":"3V3_BULK_CT","7":"GND","8":"+3V3","9":"3V3_BULK_SWITCHED","10":"3V3_BULK_SWITCHED","11":"GND"}),
        ("U154","MAX811MEUS+T","MAX811M",NETS),
        ("R159","CRCW06031K00FKEA","1k",{"1":NETS["2"],"2":"3V3_ENABLE"}),
        ("R164","CRCW06036K80FKEA","6.8k",{"1":"3V3_VIN","2":"3V3_DISCHARGE_GATE"}),
        ("R166","CRCW06032K20FKEA","2.2k",{"1":"3V3_ENABLE","2":"3V3_BUCK_ENABLE"}),
        ("R167","CRCW06034K70FKEA","4.7k",{"1":"3V3_BUCK_ENABLE","2":"GND"}),
        ("C168","CL10B225KP8NNNC","2.2u",{"1":"3V3_ISO_ENABLE","2":"GND"})):
        require(ref not in spec,ref)
        spec[ref]=dict(parts={mpn:val},pins=pins)
    contract.write_text(json.dumps(spec,indent=2)+"\n")
    # Keep issued pass criteria unchanged. Use the new full tolerance boxes.
    model = power/"model.py"
    # C127/C128 retain their own five challenge points. Only the independent
    # C1401 gets the ordinary ceramic factor here. In separate.py its charge
    # is handled explicitly using the routed four-port network.
    retrofit(model,"(v['C127']+v['C128'])*out_cf,L,",
        "(v['C127']+v['C128'])*out_cf+(0. if v.get('legacy') or v.get('distributed') else v['C1401']*cf),L,")
    retrofit(model,"sum(v['C'+str(i)] for i in (1401,1402,1408))*cf,",
        "sum(v['C'+str(i)] for i in ((1401,1402,1408) if v.get('legacy') else (1402,1408)))*cf,")
    retrofit(model, "sign*.000725", "sign*.005200", 2)
    retrofit(model, "*(.001+125*25e-6)", "*.009200")
    retrofit(model, "*.005625", "*.009200")
    retrofit(model, "n('CA_sign')*.013)", "n('CA_sign')*.024)")
    retrofit(model, "n('CB_sign')*.013)", "n('CB_sign')*.014)")
    # A-grade box excursion and initial error + additional 1.435 mV.
    retrofit(model, "4.096+sign*.016,v['R129'],.275", "4.096+sign*.017,v['R129']*(1+sign*.0092),(.390 if sign>0 else .0001)")
    retrofit(model, "v['R137']]", "v['R137']*(1-sign*.010)]")
    retrofit(power/"design.py","v['R137']==120","v['R137']==390 and v['R129']==5110")
    retrofit(power/"design.py","*1e12)==2200", "*1e12)==15000")
    retrofit(power/"design.py","round(v['L121']*1e6)==L","round(v['L121']*1e9)==round(L*1000)")
    retrofit(power/"design.py","o==(34800,43200,560,1330,15800,2,220,66,15)", "o==("+OPTIONS+")")
    retrofit(power/"design.py","tuple(map(int,s.split(',')))", "tuple(float(i) if '.' in i else int(i) for i in s.split(','))")
    retrofit(power/"design.py","tuple(int(row[k])","tuple(float(row[k])")
    # Force step challenge on every line. Use a distinct result name for each run.
    retrofit(power/"design.py","if dt:c['dt_ns']=dt", """if dt:c['dt_ns']=dt
 if mode=='fullHalf':c['dt_ns']=float(c['dt_ns'])/2.
 if mode=='fullCap':c['output_fraction']=.20 if float(c['C_fraction'])<=.35 else 1.56 if float(c['C_fraction'])>=1.1 else .60""")
    subprocess.run(["g++","-O3","-std=c++17","power/passives.cpp","-o","power/passives"],cwd=work,check=True)


def clean_env():
    return {k:v for k,v in os.environ.items() if k in ("TMPDIR","PATH","JOBS","HOME","LANG","PYTHONDONTWRITEBYTECODE")}


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("work",type=Path)
    parser.add_argument("modes",nargs="+",choices=("prepare","fullIssued","fullHalf","fullCap"))
    args=parser.parse_args()
    work=args.work.resolve()
    for mode in args.modes:
        print("U121",mode,flush=True)
        if mode=="prepare":
            prepare(work)
        else:
            subprocess.run([sys.executable,"power/design.py",mode,OPTIONS],cwd=work,env=clean_env(),check=True)
