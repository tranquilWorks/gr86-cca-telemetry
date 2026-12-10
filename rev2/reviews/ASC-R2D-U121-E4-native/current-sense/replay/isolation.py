"""Compare the fitted schematic with proposed reverse blocking and qualified restart."""
import argparse,csv,subprocess,re
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor


def modify(deck,variant):
    if variant=='as_drawn':return deck
    upstream='BUCK_FEED' if 'Rfeed BUCK_FEED vin' in deck else 'src'
    deck=deck.replace(f'Rfeed {upstream} vin',f'Rfeed {upstream} sensed')
    deck=deck.replace('Cin vin 0', '''Dblock sensed vin candidate_block
.model candidate_block D(Is=2u N=1.2 Rs=.08 Cjo=120p)
Cin vin 0''').replace('Rtop vin en','Rtop sensed en')
    if variant=='series_diode':return deck
    if variant.startswith('diode_and_fb_'):
        ohms=int(variant.split('_')[-1])
        return deck.replace('Ccer rail',f'''* Study: a push-pull comparator supplies a small FB bias while SS is below 125 mV.
Vstartref vstart 0 .125
Sstart clock startbias vstart ss csw
Rstart0 startbias 0 1Meg
Dbias startbias startinj dsignal
Rstart startinj fb {ohms}
Ccer rail''')
    # The qualifier senses the pre-blocking rail. Its state retains the original
    # rising and falling thresholds; any invalid interval restarts the delay.
    deck=deck.replace('Slogic logic enabled','Slogic logic qualified').replace('Rdlogic enabled','Rdlogic qualified').replace('Bhy 0 en I={v(enabled)','Bhy 0 en I={v(qualified)')
    return deck.replace('Bhy 0 en','''Cqual qualtime 0 1u
Bqual 0 qualtime I={v(qualified)*.001-(1-v(qualified))*v(qualtime)/2-max(0,v(qualtime)-1.05)}
Bqualout enabled 0 V={v(qualified)*(.5+.5*tanh((v(qualtime)-1)/.002))}
Bhy 0 en''')

def trial(item,args):
    fixture,case,variant=item
    base=args.matrix if fixture=='local' else args.main
    out=args.work/(fixture+'_'+case+'_'+variant);out.mkdir(parents=True,exist_ok=True)
    src=modify((base/case/'board.cir').read_text(),variant)
    (out/'board.cir').write_text(src)
    r=subprocess.run([args.spice,'-b','board.cir'],cwd=out,capture_output=True,timeout=180)
    log=r.stderr+r.stdout
    (out/'sim.log').write_bytes(log)
    if r.returncode or b'Data Rows' not in log or re.search(rb'aborted|timestep too small|^Error:',log,re.M|re.I):
        return [*item,'incomplete',*(['']*6)]
    metrics="""BEGIN {rec=99;lo=99} NR>1 {t=$1; if($8<lo)lo=$8;if($8>hi)hi=$8;
    if($2>pk)pk=$2;if($4>.5&&!en)starts++;en=($4>.5);
    if(t>=window && $2<rec)rec=$2;
    if(NR>2&&en&&$9-$10>.001){len+=t-prev;if(len>mx)mx=len}else len=0; prev=t}
    END{if(t<stop-.000001)exit 2;print lo,hi,pk,starts,rec,mx*847500}"""
    window,stop=(.038,.042) if fixture=='local' else (.136,.145)
    vals=subprocess.check_output(['awk','-v',f'window={window}','-v',f'stop={stop}',metrics,'wave.dat'],cwd=out,text=True).split()
    return [*item,'complete',*vals]

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ['matrix','main','work']:p.add_argument(arg,type=Path)
    p.add_argument('--spice',default='ngspice');p.add_argument('--jobs',default=4,type=int);a=p.parse_args()
    local=['16-0-0.15-0.99-'+str(b)+'-'+c for b in [0,1] for c in ['cold','hot']]+['8-6-0.15-0.99-1-'+c for c in ['cold','hot']]
    front=['9.5-0.99-'+c+'-1-0.14' for c in ['cold','hot']]+['16-0.99-hot--1-0']
    cases=[(fixture,case,variant) for fixture,source in [('local',local),('main',front)] for case in source for variant in ['as_drawn','series_diode','diode_and_1ms_qualification','diode_and_fb_27000','diode_and_fb_47000','diode_and_fb_68000']]
    with ThreadPoolExecutor(a.jobs) as pool:rows=list(pool.map(lambda item:trial(item,a),cases))
    with (a.work/'isolation.csv').open('w') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow('fixture case variant solve winding_min_A winding_max_A peak_V starts recovered_min_V limited_clock_equivalents'.split());w.writerows(rows)
