"""Check visible E9.12 schematic notes and the physical probe directory against native exports."""
from pathlib import Path
import re
import sys
from results import HOME, read, require, table, output, sha

DIRECTORY=HOME/"cad"
WITNESSES={
    "GR86_Rev1":["366 factory placements.","Fit U401 only. See BOM."],
    "Power_5V":["Never bridge R128","33 mΩ returns","Verify R122 and R123 before power."],
    "Power_3V3":["U154 times the release after PG.","PG ties to GND.","C168 delays EN"],
    "Sensor_Supply":["C1401 precedes R128. C1402 and C1408 follow it.","5.350 / 1.0143"],
    "Analog_Acquisition":["0.8029 V/V."],
    "Oil_Pressure":["0.8029 V/V.","104.35 mA.","4.015 V."],
    "GPS":["No reflow.","U403 waits for 3V3_VIN."],
}
OBSOLETE=("315 factory","0.805 V/V","1.33k /","15.8k /","Nominal limit is 100 mA",
          "R128 isolation link","NRESET stays open. U401 internally charges","E9.11")


def verify(notes):
    pins=read(HOME/"checks/pin-map.csv")
    lookup={(r["ref"],r["pad"]):r for r in pins}
    require(len(notes)==21,"native coverage")
    pages={}
    for name,text in sorted(notes.items()):
        require(any("ASC-R2D" in s and "B3-E9.12" in s and "HOLD" in s for s in text),name)
        require(not any(any(t in p for p in text)for t in OBSOLETE),name)
        for s in WITNESSES.get(name,[]):
            require(sum(s in t for t in text)==1,(name,s))
        require(text[0].isdigit() and text[0] not in pages,name)
        pages[text[0]]=name
    require(set(pages)=={f"{i:02}" for i in range(1,22)},"sheet IDs")
    hz=notes["Test_Points"]
    points={}
    for i,key in enumerate(hz):
        if not re.fullmatch(r"TP[0-9]+",key):continue
        ref,sheet,net,face,x,y,pin,info=hz[i:i+8]
        require(ref not in points and sheet in pages,ref)
        p=lookup[(ref,"1")]
        other=lookup[tuple(pin.split("."))]
        require(p["net"]==other["net"] and net==p["net"].split("/")[-1],(ref,net))
        require(face==p["side"] and abs(float(x)-float(p["x_mm"]))<=.005 and
                abs(float(y)-float(p["y_mm"]))<=.005,(ref,x,y))
        points[ref]=dict(reference=ref,sheet=sheet,name=pages[sheet],side=face,net=p["net"],
                         X_native_mm=x,Y_native_mm=y,connection=pin,function=info)
    require(set(points)=={p["ref"]for p in pins if p["ref"].startswith("TP")}and len(points)==40,"probe coverage")
    return points,pages


def drawings():
    notes={p.stem:re.findall(r'^\(text "(.*?)" \(at',p.read_text(),flags=re.M)for p in DIRECTORY.glob("*.kicad_sch")}
    points,pages=verify(notes)
    table("checks/probes.csv",points.values())
    refused=[]
    for page,a,b in [("Test_Points","39.05","39.50"),("Test_Points","U101.6","U101.7"),
                      ("Oil_Pressure","104.35 mA.","100 mA."),("Analog_Acquisition","0.8029 V/V.","0.805 V/V."),
                      ("GR86_Rev1","366 factory","315 factory"),("Power_5V","Never bridge","Bridge")]:
        altered=dict(notes)
        altered[page]=[x.replace(a,b)for x in notes[page]]
        try:verify(altered)
        except (KeyError,ValueError):refused.append([page,a,b])
        else:raise ValueError((page,a,b))
    output("checks/drawings.json",dict(sheets=pages,probes=len(points),rejected=refused))
    print("PASS sheets",len(pages),"probes",len(points),"stale controls",len(refused))
    return pages


def searchable(raw):
    """KiCad 9 writes stroked artwork, plus invisible Tj words in Helvetica.

    UTF-16 strings in that simple font would copy as pairs of WinAnsi bytes.
    Attach PDF ActualText to just those words. Keep the printed vectors, all
    destinations, annotation objects, fonts and the original trailer. Refuse
    an unfamiliar export format. visual.sh also compares every rendered page.
    """
    import zlib
    pos=int(re.search(rb"startxref\n([0-9]+)\n%%EOF\s*\Z",raw)[1])
    tab=raw[pos:].split(b"trailer\n",1)[0].splitlines()
    require(tab[0]==b"xref" and tab[1].startswith(b"0 ") and
            tab[2]==b"0000000000 65535 f " and len(tab)==int(tab[1][2:])+2,"single PDF reference table")
    refs={}
    for i,row in enumerate(tab[3:],1):
        require(re.fullmatch(rb"[0-9]{10} 00000 n ",row),"live object")
        refs[i]=int(row[:10])
    order=sorted(refs,key=refs.get)
    starts=[refs[k] for k in order]+[pos]
    objects={k:raw[a:b] for k,a,b in zip(order,starts,starts[1:])}
    pattern=rb"(?P<lead>[0-9]+ 0 obj\n<< /Length (?P<size>[0-9]+) 0 R /Filter /FlateDecode >>\nstream\n)"
    texts=[]
    def mark(match):
        code=match[1]
        value=bytes.fromhex(code.decode()).decode("utf-16-be")
        texts.append(value)
        # Leave a usable fallback for consumers that ignore marked content.
        word=value.replace("Ω","Ohm").replace("−","-").encode("cp1252").hex().upper().encode()
        scale=35 if value=="Ω" else 54 if "Ω" in value else 100
        return b"3 Tr %d Tz /Span << /ActualText <FEFF"%scale+code+b"> >> BDC <"+word+b"> Tj EMC ET"
    streams=0
    for k in order:
        block=objects[k]
        require(block.startswith(("%d 0 obj\n"%k).encode()) and block.endswith(b"endobj\n"),"object framing")
        m=re.match(pattern,block)
        if not m:continue
        link=int(m["size"])
        tail=b"\nendstream\nendobj\n"
        require(block.endswith(tail),"PDF stream end")
        enc=block[m.end():-len(tail)]
        size=("%d 0 obj\n%%d\nendobj\n"%link).encode()
        require(objects[link]==size%len(enc),"indirect length")
        body=zlib.decompress(enc)
        corrected,n=re.subn(rb"3 Tr 100 Tz <FEFF([A-F0-9]+)> Tj ET",mark,body)
        require(n==body.count(b"<FEFF") and n>=3,"search overlay")
        new=zlib.compress(corrected,9)
        objects[k]=m["lead"]+new+tail
        objects[link]=size%len(new)
        streams+=1
    require(streams==21 and len(texts)==89 and {"140–560","mΩ","I²C","µs"}<=set(texts),"Unicode coverage")
    output=bytearray(raw[:starts[0]])
    for key in order:
        refs[key]=len(output)
        output.extend(objects[key])
    offset=len(output)
    output.extend(b"\n".join(tab[:3])+b"\n")
    for k in sorted(refs):
        output.extend(b"%010d 00000 n \n"%refs[k])
    trailer=raw[raw.index(b"trailer\n",pos):]
    output.extend(trailer.replace(b"startxref\n%d\n"%pos,b"startxref\n%d\n"%offset))
    return bytes(output)


def normalize(src):
    # Keep the PDF cross-reference byte offsets. The fixed document date is the
    # design date, not the workstation clock or an inspector's signature.
    raw=src.read_bytes()
    raw,n=re.subn(rb"(/CreationDate \(D:)\d{14}\)",rb"\g<1>20261218000000)",raw)
    require(n==1 and len(raw)==src.stat().st_size,"PDF timestamp")
    require(raw.count(b"/Type /Page\n")==21 or b"/Count 21" in raw,"schematic pages")
    (HOME/"E912-schematics.pdf").write_bytes(searchable(raw))


if __name__=="__main__":
    drawings()
    if len(sys.argv)>1:normalize(Path(sys.argv[1]))
