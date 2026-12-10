"""Preserve actual accepted samples and failure locations without extrapolating a truncated cold start."""
import argparse,csv,gzip,hashlib,json,re,struct
from pathlib import Path
from cold_cycles import measure

def capture(src,dest):
    dest.mkdir(exist_ok=True,parents=True);raw=src/'stream.raw';solver=src/'solve.json';record=src/'result.json'
    status=json.loads((solver if solver.exists() else record).read_text())
    log=(src/('solver.log' if solver.exists() else 'log.txt')).read_bytes()
    problems=[m.decode(errors='replace') for m in re.findall(rb'Timestep too small;[^\n\r]+',log,re.I)]
    with raw.open('rb') as f:
        header=[]
        while True:
            line=f.readline()
            if not line:raise ValueError('no binary header')
            if line==b'Binary:\n':break
            header.append(line.decode())
        fields=re.findall(r'^\s*\d+\s+(\S+)\s+\w+',''.join(header).split('Variables:\n')[-1],re.M)
        rd=struct.Struct(str(len(fields))+'d');offset=f.tell();size=f.seek(0,2);n=(size-offset)//rd.size
        def sample(i):
            f.seek(offset+i*rd.size);return rd.unpack(f.read(rd.size))
        last=sample(n-1);end=last[0];ids=[fields.index(k) for k in ('time','v(rail)','v(vin)','v(en)','v(fb)','v(ho)','v(sw)','v(bst)','i(lpower)')]
        with (dest/'accepted-overview.csv.gz').open('wb') as file,gzip.GzipFile(filename='',fileobj=file,mode='wb',mtime=0) as z:
            z.write(b'time_s,TP122_V,VIN_V,EN_V,FB_V,HO_minus_SW_V,BST_minus_SW_V,winding_A\n')
            def save(v):
                t,rail,vin,en,fb,ho,sw,bst,current=[v[i] for i in ids];z.write((','.join(f'{x:.12g}' for x in (t,rail,vin,en,fb,ho-sw,bst-sw,current))+'\n').encode())
            for j in range(int(end/5e-6)+1):
                t=j*5e-6;lo=0;hi=n-1
                while lo<hi:
                    mid=(lo+hi)//2
                    if sample(mid)[0]<t:lo=mid+1
                    else:hi=mid
                save(sample(lo))
            save(last)
    ok=end>=.008 and not problems and not status.get('errors') and not status.get('aborted')
    report={'accepted_steps':n,'last_accepted_s':end,'last_rail_V':last[fields.index('v(rail)')],'full_7_to_8_ms_window':ok,'diagnostics':problems,'input_sha256':hashlib.sha256((src/'cold.cir').read_bytes()).hexdigest(),'macro_sha256':hashlib.sha256((src/'controller.lib').read_bytes()).hexdigest()}
    if ok:
        measure(raw,dest);report.update(json.loads((dest/'cycle-summary.json').read_text()))
    (dest/'accepted-summary.json').write_text(json.dumps(report,indent=2)+'\n');return report
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('source',type=Path);ap.add_argument('dest',type=Path)
    a=ap.parse_args();capture(a.source,a.dest)
