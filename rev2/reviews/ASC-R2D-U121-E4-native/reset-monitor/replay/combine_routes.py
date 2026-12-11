"""Combine checked copper alternatives on identical footprints. Refill and run native DRC for each choice."""
import argparse,collections,hashlib,heapq,itertools,json,re,shutil,subprocess
from pathlib import Path
COPPER=re.compile(r'^\t\((via|segment)\n.*?^\t\)\n',re.M|re.S)
NET=re.compile(r'^\s*\(net (\d+) "([^"]*)"\)',re.M)
UID=re.compile(r'\(uuid "[^"]+"\)')
NUM=re.compile(r'\(net (\d+)\)')
NAME=re.compile(r'\[([^\]]+)\]')
def counters(report):
    return collections.Counter(NAME.search(v['items'][0]['description'])[1] for v in report['unconnected_items'])
def catalog(text):
    nets={int(n):v for n,v in NET.findall(text)};per=collections.defaultdict(list)
    for m in COPPER.finditer(text):
        block=m[0];name=nets[int(NUM.search(block)[1])];per[name].append(block)
    # A copper option is transferable only if every pad on its net has the
    # same geometry, side and placement. Other nets are checked by native DRC.
    endpoints=collections.defaultdict(list)
    for blob in re.findall(r'^\t\(footprint .*?^\t\)\n',text,re.S|re.M):
        ref=re.search(r'\(property "Reference" "([^"]+)"',blob)[1]
        position=re.search(r'^\t\t\(at [^)]+',blob,re.M)[0]
        side=re.search(r'^\t\t\(layer "[^"]+"',blob,re.M)[0]
        for pad in re.findall(r'^\t\t\(pad .*?^\t\t\)\n',blob,re.M|re.S):
            net=NET.search(pad)
            if net:
                geometry=NET.sub('',UID.sub('',pad))
                endpoints[net[2]].append((ref,position,side,geometry))
    return per,{n:k for k,n in nets.items()},{n:tuple(sorted(p)) for n,p in endpoints.items()}
def source_reports(pool,base,out):
    yield base/'drc.json'
    patterns=('recovery-*','ground-restore-*','control-moves','compact-*','return-*-options','restored-esp','all-ground')
    for folder in sorted({f for pat in patterns for f in pool.glob(pat)}-{out,base}):
        for d in [folder,*sorted(f.parent for f in folder.glob('*/cad'))]:
            if not (d/'cad/GR86_Rev1.kicad_pcb').is_file():continue
            for name in ('restored-drc.json','drc.json'):
                if (d/name).is_file():
                    yield d/name
                    break
def run(a):
    a.out.mkdir(parents=True,exist_ok=True);boardfile='GR86_Rev1.kicad_pcb';basefile=a.base/'cad'/boardfile
    base_text=basefile.read_text();src,codes,identity=catalog(base_text);base=json.load((a.base/'drc.json').open());baseline=counters(base)
    assert not base['violations'] and not base['schematic_parity']
    names=sorted(n for n in codes if n);variants={n:{} for n in names};zero={};skipped=0
    reports=list(source_reports(a.pool,a.base,a.out))
    for i,file in enumerate(reports):
        board=file.parent/'cad'/boardfile
        if not board.is_file():continue
        j=json.loads(file.read_text())
        if j['schematic_parity']:continue
        if i:
            per,keys,fp=catalog(board.read_text())
        else:per,keys,fp=src,codes,identity
        open_n=counters(j);bad=set()
        for issue in j['violations']:
            if issue['type'] not in ('track_dangling','via_dangling'):continue
            for t in issue['items']:
                m=NAME.search(t['description'])
                if m:bad.add(m[1])
        for n in names:
            if i and (n=='GND' or n in bad or n not in keys or n not in fp or fp[n]!=identity.get(n) or open_n[n]>baseline[n]):continue
            copper=[NUM.sub('(net '+str(codes[n])+')',q) for q in per.get(n,())]
            key=hashlib.sha256(''.join(sorted(UID.sub('',s) for s in copper)).encode()).hexdigest()
            if not i:zero[n]=key
            if key in variants[n]:continue
            count=open_n[n]
            variants[n][key]=(count,file.parent,copper)
    mutable={n:v for n,v in variants.items() if len(v)>1}
    order={n:sorted(v,key=lambda k:(v[k][0],k!=zero[n],len(v[k][2]),k)) for n,v in mutable.items()}
    print('sources',len(reports),'mutable nets',[(n,len(v),v[order[n][0]][0],baseline[n]) for n,v in mutable.items()],flush=True)
    prohibited=set();incompatible=set();seq=itertools.count();best_count=sum(baseline.values());best_folder=a.base
    def weight(n,k):
        return 10000*mutable[n][k][0]+(0 if k==zero[n] else 10)+min(len(mutable[n][k][2]),1000)*.001
    bases=[n for n in order];blank=COPPER.sub('',base_text);at=blank.index('\n\t(zone')+1
    fixed=''.join(q for n in names if n not in mutable for q in src.get(n,()))
    seen_reports=[]
    from routes_solver import select
    for loop in range(a.attempts):
        selected=select(order,prohibited,incompatible,weight)
        if selected is None:break
        folder=a.out/f'trial-{loop:03}';cad=folder/'cad';shutil.copytree(a.base/'cad',cad,dirs_exist_ok=True)
        var=''.join(q for n,k in selected.items() for q in mutable[n][k][2]);board=cad/boardfile;board.write_text(blank[:at]+fixed+var+blank[at:])
        native=a.py;refill='import pcbnew as p,sys;f=sys.argv[1];b=p.LoadBoard(f);p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(f,b)'
        subprocess.run([native,'-c',refill,str(board)],check=True)
        subprocess.run(['sh','kicad9','pcb','drc','--schematic-parity','--format','json','-o',str(folder/'drc.json'),str(board)],check=True,stdout=subprocess.DEVNULL)
        report=json.load((folder/'drc.json').open());actual=counters(report);assert not report['schematic_parity']
        selected_sources={n:str(mutable[n][k][1]) for n,k in selected.items() if k!=zero[n]}
        (folder/'selection.json').write_text(json.dumps(selected_sources,indent=2)+'\n')
        count=sum(actual.values());old_rules=(len(prohibited),len(incompatible))
        issues=collections.Counter(v['type'] for v in report['violations'])
        for v in report['violations']:
            if v['type']=='copper_sliver':continue
            choices=set()
            for item in v['items']:
                name=NAME.search(item['description'])
                if name and name[1] in mutable and item['description'].startswith(('Track','Via')):choices.add((name[1],selected[name[1]]))
            if len(choices)==1:
                n,k=next(iter(choices))
                if k!=zero[n]:prohibited.add((n,k))
            elif len(choices)>=2:incompatible.add(tuple(sorted(choices)))
        if count<best_count and not issues and not any(actual[n]>baseline[n] for n in names):
            best_count=count;best_folder=folder
        seen_reports.append(dict(trial=str(folder),open=count,issues=dict(issues),selection=selected_sources))
        (a.out/'accepted.json').write_text(json.dumps(dict(best=str(best_folder),best_open=best_count,trials=seen_reports),indent=2)+'\n')
        print(loop,count,dict(issues),'best',best_count,flush=True)
        if old_rules==(len(prohibited),len(incompatible)):
            if not selected_sources or (not issues and count==sum(mutable[n][k][0] for n,k in selected.items())+sum(baseline[n] for n in names if n not in mutable)):break
            # Plane connectivity may depend on several individually clean routes.
            # Exclude this exact assignment without discarding its individual nets.
            incompatible.add(tuple(sorted(selected.items())))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('base','pool','out'):p.add_argument(k,type=Path)
    p.add_argument('--py',default='/home/kbianco/.cache/gr86-kicad/9.0.9/AppDir/bin/python3.11');p.add_argument('--attempts',type=int,default=120);run(p.parse_args())
