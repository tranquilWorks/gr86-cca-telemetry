import sys,json,collections
from pathlib import Path
sys.argv=['test_withdraw.py','.']
exec(Path('desktop/test_withdraw.py').read_text().split('with tempfile.TemporaryDirectory() as tmp:')[0])
from trip import coverage
code=code.split('int main() {')[0]+r'''
int main(int argc,char** argv) {
  char body[120]; unsigned start=atoi(argv[1]);
  for (int i=0; i<atoi(argv[2]); ++i) {
    snprintf(body,sizeof(body),"GPRMC,0000%02u.%d0,A,3345.0,N,11200.0,W,10,0,141226,,,A",start+i/10,i%10);
    sentence(body,1110000ULL+i*100000ULL);
  }
}
'''
p=Path.cwd()
subprocess.run(['c++','-std=c++17','-I',str(src),str(src/'gps_nmea.cpp'),str(src/'protocol/live.cpp'),'-x','c++','-','-o',str(p/'probe')],input=code,text=True,check=True)
for count in range(101,112):
 with tempfile.TemporaryDirectory() as d:
    p=Path(d)
    paths=[]
    for session in [1,2]:
        output=subprocess.check_output(['./probe',str(10+20*(session-1)),str(count)])
        if count==101: print(collections.Counter(output[i:i+3] for i in range(0,len(output),32)))
        w=Writer(p,session,120+session)
        events=[]
        for i in range((count-1)//10+1):
            t=1000000+i*1000000
            events.append((t,'GP1',1,(1000000,1,1+i),'III'))
        for i in range(0,len(output),32):
            raw=output[i:i+32]
            events.append((int.from_bytes(raw[8:16],'little'),raw[:3].decode(),raw[3],(raw[16:28],),'12s'))
        for t,typ,flag,payload,fmt in sorted(events,key=lambda e:e[0]):w.add(typ,t,flag,*payload,fmt=fmt)
        paths.append(w.path)
    out=p/'data'
    idx=run(paths,out,100)
    for row in idx:
        folder=out/row['folder']
        with (folder/'channels.csv').open() as f: rows=list(csv.DictReader(f))
        meta=json.loads((folder/'manifest.json').read_text())
        if count==101: print(row['review'],meta.get('fix_conflicts'),len(rows),sum(bool(r['value']) for r in rows),meta['gaps'],meta['segments'][0]['tail_bytes'],meta['last_verified'])
        assert len(rows)==count*3 and not meta['gaps'] and not meta['segments'][0]['tail_bytes']
        if count==101: assert sum(bool(r['value']) for r in rows)==273
    plan=json.loads((out/'trip-template.json').read_text())
    plan.update(trip='drive',unit='0000000000000005')
    for item in plan['sessions']:item['trip']='drive'
    try: print(coverage(out,plan))
    except ValueError as e:
        print('RMC count',count,'coverage rejected',str(e),'timed',sum(bool(r['value']) for r in rows),'of',len(rows))
        assert str(e)=='disputed session or damaged source' and all(r['review'] for r in idx)
    else:raise AssertionError('expected rejected join on E9.3')
