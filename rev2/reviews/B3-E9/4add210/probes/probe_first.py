import sys,io,contextlib,csv,tempfile,json,copy,subprocess,runpy
from pathlib import Path
unit=Path(sys.argv[1]).resolve()
sys.path.insert(0,str(unit))
with contextlib.redirect_stdout(io.StringIO()):
    ff=runpy.run_path(str(unit/'test.py'))
m=ff['m']
raw=ff['artificial']
sha=ff['digest']
def case(label,adjust=None,params=None):
    with tempfile.TemporaryDirectory() as d:
        out=Path(d)
        data=json.loads((unit/'run-template.json').read_text())
        for k in data:
            if data[k]=='':data[k]='test-only'
        data.update(utc_date='2026-01-01',uncertainty_V=.01,measured_bounds=dict(m,**(params or {})))
        for k,desc in data['artifacts'].items():
            f=out/k
            if k in ['first','retained']:
                rows=list(raw(k))
                if adjust and k=='retained':rows=adjust(rows)
                with f.open('w',newline='') as fp:
                    w=csv.DictWriter(fp,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
            else:f.write_text('simulated evidence '+k)
            desc.update(file=k,sha256=sha(f))
        (out/'run.json').write_text(json.dumps(data))
        run=subprocess.run([sys.executable,str(unit/'inspect_run.py'),str(out)],capture_output=True,text=True)
        resp=json.loads(run.stdout)
        print(label,run.returncode,resp['status'],resp.get('reason',resp['results'] if 'results' in resp else None))
def coarsen(rows):
    out=[]
    for a in rows:
        if a['end_s']==-1:
            assert a['start_s']==-1.99
            a['end_s']=-1.1
            out.append(a)
            out.append(dict(a,start_s=-1.1,end_s=-.10))
        elif -1<=a['start_s']<-.10:continue
        else:out.append(a)
    return out
def gap(rows):
    # Equivalent 100 ns discontinuity between the last powered and first unpowered frame.
    for r in rows:
        if r['end_s']==0:r['end_s']=-1e-7
    return rows
case('baseline')
case('coarse, 1 s window covering -1.10 s to -0.10 s',coarsen)
case('100 ns time gap at 0',gap)
case('sum is exact 0.71+0.90=1.61',params=dict(main_fuse_A=.71,screen_peak_A=.90,F1_combined_peak_A=1.61))
case('actual settles before earliest measured reset',params=dict(c206_settle_ms=195,reset_delay_min_ms=300,reset_delay_max_ms=400))
case('overlap',params=dict(c206_settle_ms=180,reset_delay_min_ms=180))
case('nominal 3.3 V bleed + 0.15 mA',params=dict(bulk_at_write_mA=3.45))
case('contradictory display trace',params=dict(visible_Hz=30,rs485_wire_Hz=20))
case('contradictory oil voltages',params=dict(oil_board_min_V=5.1,oil_board_max_V=5.1,remote_min_V=4.75,remote_max_V=4.75,harness_drop_mV=95))
