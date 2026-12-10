"""Stream the exact discharged-start gate fixture to disk for an uninterrupted 8 ms replay."""
import argparse
import csv
import gzip
import hashlib
import json
import re
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from array import array
from issued_switch import measure
from native import read,verify,value

def raw_records(path):
    with path.open('rb') as f:
        h=[]
        while True:
            line=f.readline()
            if not line:raise ValueError('raw header is incomplete')
            if line==b'Binary:\n':break
            h.append(line.decode())
        head=''.join(h);nv=int(re.search(r'No. Variables:\s*(\d+)',head)[1])
        names=re.findall(r'^\s*\d+\s+([^\s]+)\s+\w+',head.split('Variables:\n')[-1],re.M)
        if len(names)!=nv:raise ValueError('unexpected vector count')
        pending=b''
        while True:
            data=f.read(nv*8*8192)
            if not data:break
            payload=pending+data;n=len(payload)//(nv*8)*nv*8
            vals=array('d');vals.frombytes(payload[:n]);pending=payload[n:]
            for i in range(0,len(vals),nv):yield dict(zip(names,vals[i:i+nv]))

def run(job,a):
    dest=a.out/job;dest.mkdir(parents=True,exist_ok=True);orig=a.source/job
    for name in ('.spiceinit','controller.lib'):shutil.copyfile(orig/name,dest/name)
    s=(orig/'retry.cir').read_text();s=s[:s.index('.control')]+'.control\nset filetype=binary\nrun stream.raw\nquit\n.endc\n.end\n'
    if a.xml:
        parts=read(a.xml);verify(parts,json.loads(a.contract.read_text()))
        assert parts['U121'][2]['7']=='5V_SYNC_OUT'
        # The preserved rows 14 and 130 both use the cold comparator-divider profile.
        old = 'Rtriphi clock level 35820.0'
        if s.count(old) != 1:raise ValueError('unexpected original R138 corner')
        s=s.replace(old, f"Rtriphi clock level {value(parts, 'R138')*.995}")
        for ref,node1,node2 in [('R184','syncout','ripple_ramp'),('C183','ripple_ramp','0'),('C184','ripple_ramp','ripple_ac'),('R185','ripple_ac','fb')]:
            s=s.replace('.options',f'{ref} {node1} {node2} {value(parts,ref)}\n.options')
    (dest/'cold.cir').write_text(s)
    with (dest/'log.txt').open('wb') as f:
        result=subprocess.run([a.spice,'-b','cold.cir'],cwd=dest,stdout=f,stderr=subprocess.STDOUT)
    log=(dest/'log.txt').read_bytes();ok=result.returncode==0 and not re.search(rb'timestep too small|aborted|^Error:',log,re.I|re.M)
    record={'case':job,'spice_rc':result.returncode,'aborted':not ok,'deck_sha256':hashlib.sha256(s.encode()).hexdigest()}
    samples=0;stop=0;vlast=0;peak=0;at6=None;previous=0
    with (dest/'accepted.dat').open('w') as f:
        f.write('time rail vin en fb gate boot pg current hiccup\n')
        for point in raw_records(dest/'stream.raw'):
            t=point['time'];rail=point['v(rail)'];sw=point['v(sw)'];samples+=1
            v=[t,rail,point['v(vin)'],point['v(en)'],point['v(fb)'],point['v(ho)']-sw,point['v(bst)']-sw,point['v(pg)'],point['i(lpower)'],point['v(xmain.hiccuptimeout)']]
            if t<.006:peak=max(peak,rail)
            if previous<.006<=t:at6=rail
            # Keep every settled switching edge and the startup envelope at 2 us intervals.
            if t>=.005999 or int(t/2e-6)!=int(previous/2e-6):f.write(' '.join(map(str,v))+'\n')
            previous=stop=t;vlast=rail
    record.update(samples=samples,last_accepted_s=stop,last_rail_V=vlast,rail_at_6ms=at6,startup_peak_all_samples_V=peak)
    if ok and stop>=.008:
        record.update(measure(dest/'accepted.dat',dest/'regulated.csv.gz'));record['status']='measured'
    else:record['status']='incomplete'
    (dest/'result.json').write_text(json.dumps(record,indent=2)+'\n');return record

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('source','out'):p.add_argument(k,type=Path)
    p.add_argument('--rows',nargs='+',default=['14','130']);p.add_argument('--spice',default='ngspice')
    p.add_argument('--xml',type=Path);p.add_argument('--contract',type=Path)
    a=p.parse_args()
    if bool(a.xml)!=bool(a.contract):p.error('supply the candidate XML and contract together')
    with ThreadPoolExecutor(len(a.rows)) as ex:records=list(ex.map(lambda r:run(r,a),a.rows))
    (a.out/'results.json').write_text(json.dumps(records,indent=2)+'\n')
