"""Connect the engineering regulator directly to the issued protected MAIN fixture."""
import argparse,csv,itertools,json,re,subprocess,hashlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from native import read,value,verify
from averaged import deck

def trial(case,p,base,args):
    start,load,profile,uv,vf=case;d=args.work/('-'.join(map(str,case)));d.mkdir(parents=True,exist_ok=True)
    c=deck(p,start,0,load,.15,0,profile)
    # Use the actual R110 and local capacitance once. Keep the upstream MOSFET, blocker,
    # TVS and timing network. Rename the independent logic supply and its delay capacitor.
    front=base.split('Bload5 VIN5')[0].replace('Vlogic one','Vfrontlogic one').replace('Cdelay allow','Cfrontdelay allow')
    # The protection controller and U130 have separate open-drain status nodes.
    front=re.sub(r'\buv_ok\b','front_uv_ok',front,flags=re.I)
    front=re.sub(r'(?m)^VBAT BAT .*',f'VBAT BAT 0 PWL(0 0 1m 0 2m {start} 68m {start} 68.00001m 0 83m 0 84m {start} 145m {start})',front)
    front=re.sub(r'(?m)^VIGN IG .*','VIGN IG 0 12',front).replace('Rcable BAT cable_r {CABLE_R}','Rcable BAT cable_r .001')
    for r,n,val in [('R102','549k',value(p,'R102')*(1+.004125*uv)),('R103','24.3k',value(p,'R103')*(1-.004125*uv)),('R104','14.7k',value(p,'R104')*(1-.004125*uv))]:front=re.sub(r'(?m)^('+r+r' [^\n]+ )'+re.escape(n)+r'$',lambda m:m[1]+str(val),front)
    front=front.replace('UVREF=.5 HYS=.025','UVREF='+('.5075 HYS=.032' if uv==1 else '.4925 HYS=.020'))
    front=front.replace('VD101 FUSED_12V diode101 0',f'VD101 FUSED_12V diode101 {vf}')
    front=front[:front.index('R110 BUCK_FEED')]+front[front.index('VD105 REV_'):]
    c=c[c.index('Rfeed src '):].replace('Rfeed src sensed','Rfeed BUCK_FEED sensed')
    c=c.replace('6m 0.15 6.001m','55m 0.15 55.001m').replace('8m '+str(load)+' 8.001m','60m '+str(load)+' 60.001m').replace('9m 0.15 9.001m','65m 0.15 65.001m')
    c=c.replace('.tran .25u 42m 0 .75u','.tran .5u 145m 0 1u')
    c=c.replace('v(duty) v(act) v(rail,za)','v(duty) v(act) v(rail,za) v(bat) v(protected_12v) v(allow_d)')
    (d/'board.cir').write_text(front+c)
    r=subprocess.run([args.spice,'-b','board.cir'],cwd=d,capture_output=True,timeout=150)
    txt=(r.stdout+r.stderr).decode(errors='replace');(d/'run.log').write_text(txt)
    if r.returncode or 'Data Rows' not in txt or re.search(r'aborted|timestep too small|^Error:',txt,re.I|re.M):
        return [*case,'incomplete',*(['']*10)]
    awk='''BEGIN{vmin=99;rmin=99;imin=99;vsrc=99} NR>1{t=$1;v=$2;if(v>pk)pk=v;if($8<imin)imin=$8;if($8>imax)imax=$8;
        if(t>=.050&&t<.068){if(v<vmin)vmin=v;if(v>vmax)vmax=v;if($3<vsrc)vsrc=$3}
        if(t>=.136){if(v<rmin)rmin=v;if(v>rmax)rmax=v}
        if($4>.5&&$9-$10>.001){if(!since)since=t;if(t-since>longest)longest=t-since}else since=0;
        if($4>.5&&!en)starts++;en=($4>.5)}
        END{if(t<.144999)exit 2; print pk,vmin,vmax,rmin,rmax,imin,imax,longest*847500,starts,vsrc}'''
    m=subprocess.check_output(['awk',awk,'wave.dat'],cwd=d,text=True).split()
    return [*case,'completed',*m]
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    for k in ['xml','contract','upstream','work']:ap.add_argument(k,type=Path)
    ap.add_argument('--jobs',type=int,default=4);ap.add_argument('--spice',default='ngspice');a=ap.parse_args()
    parts=read(a.xml);verify(parts,json.loads(a.contract.read_text()));raw=a.upstream.read_bytes()
    if hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()!='6152bde63d45bb76eb8c64a859c5c8ec4d1210bb':raise ValueError('upstream model differs')
    cases=itertools.product([9.5,16],[.85,.99],['cold','hot'],[-1,1],[0,.14])
    with ThreadPoolExecutor(a.jobs) as ex:out=list(ex.map(lambda c:trial(c,parts,raw.decode(),a),cases))
    with (a.work/'main.csv').open('w') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow('MAIN_V test_A profile UV_corner additional_D101_V solve rail_peak_V cold_window_min_V cold_window_max_V restored_min_V restored_max_V winding_min_A winding_max_A limited_cycle_equivalent starts min_regulated_local_input_V'.split());w.writerows(out)
