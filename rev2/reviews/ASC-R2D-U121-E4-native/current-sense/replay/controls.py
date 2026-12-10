"""Measure the restart failures when the winding-current feedback path is disconnected."""
import argparse,csv,json,re,subprocess
from pathlib import Path
from averaged import deck
from native import read,verify

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    for k in ['xml','contract','work']:ap.add_argument(k,type=Path)
    ap.add_argument('--spice',default='ngspice');a=ap.parse_args()
    parts=read(a.xml);verify(parts,json.loads(a.contract.read_text()))
    a.work.mkdir(exist_ok=True,parents=True)
    results=[]
    for src in (8,9.5,16):
        for fitted in (False,True):
            d=a.work/(str(src)+'-'+str(fitted));d.mkdir(exist_ok=True)
            text=deck(parts,src,6,.99,.15,1,'cold')
            if not fitted:text=re.sub(r'(?m)^Dfeedback .*\n','',text)
            (d/'board.cir').write_text(text)
            result=subprocess.run([a.spice,'-b','board.cir'],cwd=d,capture_output=True,timeout=120)
            if result.returncode or b'Data Rows' not in result.stdout or b'aborted' in result.stderr+result.stdout:raise ValueError(d)
            metrics=subprocess.check_output(['awk','-v','vz=2.49','-f',str(Path(__file__).with_name('metrics.awk').resolve()),'wave.dat'],cwd=d,text=True).strip().split(',')
            results.append([src,int(fitted),metrics[0],metrics[3],metrics[4],metrics[9],metrics[10],metrics[-1]])
    with (a.work/'controls.csv').open('w') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow('source_V winding_feedback_connected startup_peak_V whole_peak_V peak_ms recovered_min_V recovered_max_V limited_cycle_equivalent'.split());w.writerows(results)
