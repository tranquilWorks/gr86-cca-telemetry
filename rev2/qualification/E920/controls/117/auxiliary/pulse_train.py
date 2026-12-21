"""Export PFM burst intervals and conserved charge for the independent Y model."""
import csv,io
from argparse import ArgumentParser
from itertools import product
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
from collections import defaultdict
from report import require,table
from packet import source,stimulus_packet


def text():
    s=source()
    def patch(a,b):
        nonlocal s
        require(s.count(a)==1,a)
        s=s.replace(a,b)
    patch('while(t<80.){','''double output=0,enter=0,begin=0,charge=0,exit=0,end=0;
    auto line=[&](){
        cerr<<setprecision(13)<<name<<','<<enter<<','<<exit<<','<<begin<<','<<end<<','<<charge<<'\\n';
        charge=0;
    };
    while(t<80.){''')
    patch('if(hs){used+=vin*h*.5*(x.i[0]+next.i[0]);on+=h;}', '''
        double q=h*.5*(x.i[0]+next.i[0]);output+=q;
        if(hs){
            if(charge==0){enter=t;begin=x.i[0];}
            exit=t+h;end=next.i[0];charge+=q;
            used+=vin*q;on+=h;
        }else if(charge>0)line();''')
    patch("<<top_time<<','<<maximum", "<<top_time<<','<<output<<','<<maximum")
    patch("local_time_us,remote_peak_V","local_time_us,output_uC,remote_peak_V")
    return s


def solve(exe,write):
    items=[]
    for idx,(peak,load,y,L,f) in enumerate(product((.373,.65,.7,1.),(.004,.020,.068,.253),
                                     (4.55,4.75,4.85,5.1),(4.352,8.16),(490.,775.))):
        items.append(stimulus_packet(idx,125,y,f,L,.010,.002,peak,load,dt=.0025))
    stream="\n".join(line for _,line in items)+"\n"
    proc=run([exe],input=stream,capture_output=True,text=True)
    require(proc.returncode==0,proc.stderr[-400:])
    trains=defaultdict(list)
    for token in proc.stderr.splitlines():
        ident,*values=token.split(",")
        trains[ident].append(tuple(map(float,values)))
    data=[]
    for (meta,_),summary in zip(items,csv.DictReader(io.StringIO(proc.stdout)),strict=True):
        k=meta["id"]
        require(summary["id"]==k and k in trains,"pulse identity")
        packet=float(summary["input_uJ"])/meta["Vin"]
        output=float(summary["output_uC"])
        zero=float(summary["zero_us"])
        repeat=output/meta["load_A"]
        require(abs(packet-sum(s[-1] for s in trains[k]))<1.e-8,"charge integral")
        for i,(a,b,low,high,q) in enumerate(trains[k]):
            require(0<=a<b<zero and 0<=low<high,"pulse edge")
            require(i==0 or a-trains[k][i-1][1]>=.099999,"minimum off")
            data.append(dict(case=k,peak_A=meta["minimum_peak_A"],load_A=meta["load_A"],
                 Y_V=meta["Vin"],L_uH=meta["L"],kHz=meta["kHz"],interval=i,
                 on_start_us=a,on_end_us=b,IL_begin_A=low,IL_end_A=high,high_uC=q,
                 packet_uC=packet,output_uC=output,zero_us=zero,repeat_us=repeat,
                 idle_us=repeat-zero,ccm=repeat<zero))
    require(len(trains)==256 and any(d["ccm"] for d in data),"packet coverage")
    table("sync-train",data,write)
    print("HS intervals",len(data),"CCM",sum(d["ccm"] and d["interval"]==0 for d in data))


if __name__=="__main__":
    a=ArgumentParser(description=__doc__)
    a.add_argument("--write",action="store_true")
    opts=a.parse_args()
    with TemporaryDirectory() as d:
        exe=Path(d)/"train"
        src=exe.with_suffix(".cpp");src.write_text(text())
        run(["g++","-O3","-std=c++17","-ffp-contract=off",src,"-o",exe],check=True)
        solve(exe,opts.write)
