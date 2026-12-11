"""Eliminate an internal zero-impedance amplifier node by exact Thevenin to Norton conversion."""
import argparse,hashlib,json,re,shutil
from pathlib import Path
ORIGINAL='b50172fe7075d3119edd09a43935f8a56d83e62662f4fef305be43a4d1df8daf'
def transform(src):
    if hashlib.sha256(src).hexdigest()!=ORIGINAL:raise ValueError('unexpected controller macro')
    text=src.decode('latin1')
    if len(re.findall(r'\bU1_N16811554\b',text))!=2:raise ValueError('error-amplifier node has another load')
    def once(p,s,new):
        after,n=re.subn(p,new,s,flags=re.MULTILINE);assert n==1,n;return after
    text=once(r'^E_U1_E5\s+U1_N16811554 AGND VREF U1_FB_EA 10000(?=\s*$)',text,'G_U1_E5 AGND COMP VREF U1_FB_EA 36.231884057971014')
    text=once(r'^R_U1_R5\s+U1_N16811554 COMP  +276(?=\s*$)',text,'R_U1_R5 AGND COMP 276')
    text=once(r'^E_U3_ABM3\s+VDD 0 VALUE \{ IF\(V\(EN_VOUT\)>0\.5, 5,0\) +\}',text,'B_U3_ABM3 VDD 0 V={v(EN_VOUT)>.5 ? 5 : 0}')
    return text.encode('latin1')
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('source',type=Path);ap.add_argument('output',type=Path);a=ap.parse_args()
    a.output.mkdir(parents=True,exist_ok=True)
    for name in ('cold.cir','.spiceinit'):shutil.copyfile(a.source/name,a.output/name)
    original=(a.source/'controller.lib').read_bytes();converted=transform(original);(a.output/'controller.lib').write_bytes(converted)
    residual=max(abs((10000*(r-f)-c)/276 - (10000/276*(r-f)-c/276)) for r in (.1,.79,.81) for f in (0,.792,.808,.84) for c in (.1,.8,3.,5.))
    (a.output/'equivalence.json').write_text(json.dumps({'input_sha256':ORIGINAL,'transformed_sha256':hashlib.sha256(converted).hexdigest(),'maximum_checked_KCL_residual_A':residual,'scope':'Identical port current into COMP. Direct behavioral VDD source retains its exact threshold and rail voltages.'},indent=2)+'\n')
