"""Compare modeled final-ramp inputs to the actual first-article CLI."""
import csv
import io
from pathlib import Path
from input_path import illustrative_return

def check_startup(raw,replace_file,cli):
    old=list(csv.DictReader(io.StringIO(raw)))
    by_time={int(r['t_us'])//1000:r for r in old if r['cycle']=='A'}
    profile_file=Path(__file__).resolve().parents[2]/'checks/82e/ramps.csv'
    with profile_file.open() as stream:
        cases={(r['return_V'],r['rise_ms'],r['start_drop_V']):r for r in csv.DictReader(stream)
               if r['temp_C']=='-20' and r['repeated']=='False' and r['claimed']=='True'}

    def trace(target,rise,start,load_edge):
        samples=list(illustrative_return(cases[target,rise,start],load_edge))
        anchor=next(t for t,_,_,sense,_ in samples if sense)
        # Anchor the synthetic SENSE edge at t=0 to keep all worker stamps.
        rows=[dict(old[0],t_us=(samples[0][0]-anchor-1)*1000)]
        for t,f1,gate,sense,drop in samples:
            ms=t-anchor
            rows.append(dict(by_time[max(ms,-1)],t_us=ms*1000,ignition=1,gate=int(gate),
                input_good=int(f1>=12),F1_lower_V=f1,D101_upper_V=drop))
            assert int(rows[-1]['sense'])==sense
        rows.extend(dict(r,F1_lower_V=target,D101_upper_V='1.15') for ms,r in by_time.items() if ms>samples[-1][0]-anchor)
        rows.extend(r for r in old if r['cycle']=='B')
        return rows

    def trial(rows,reason='',at=None,**changes):
        out=io.StringIO()
        writer=csv.DictWriter(out,fieldnames=list(old[0]),lineterminator='\n')
        writer.writeheader()
        for r in rows:
            writer.writerow(dict(r,**changes) if int(r['t_us'])==at else r)
        replace_file('reset_and_bulk',out.getvalue())
        cli(not reason,reason or 'MANUAL REVIEW REQUIRED')

    drop='unsupported cold path drop'
    ramp=trace('12','1000','0.75','sense')
    early=trace('12','1000','0.75','after_gate')
    assert [r['t_us'] for r,s in zip(ramp,early,strict=True) if r!=s]==[-2000,-1000]
    assert next(r['t_us'] for r in ramp if int(r['input_good']))==-39000
    trial(ramp)
    trial(early,drop)
    trial(ramp,drop,-3000,D101_upper_V='0.750001')
    trial(ramp,drop,0,D101_upper_V='1.150001')
    trial(ramp,at=0,U121_lower_V=8)
    trial(ramp,'local input floor',0,U121_lower_V='7.999999')
    step=trace('12.5','1','1.15','sense')
    trial(step)
    # Immediately after the fast rise, 44 ms before gate and 47 before SENSE.
    assert next(r['t_us'] for r in step if int(r['input_good']))==-47000
    trial(step,drop,-47000,F1_lower_V='12.499999')
    trial(trace('14','1000','0.75','sense'))
    trial(trace('14','1000','1.15','sense'),drop)
    replace_file('reset_and_bulk',raw)
    print('PASS D101 CLI, 12 V delayed SENSE, gate-only rejection, 12.5 V boundary, 14 V ramp and local input')
