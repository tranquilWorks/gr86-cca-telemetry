"""Exercise either harness earth and simultaneous BOX peaks, with noncoincident oil samples."""
import csv,io,sys,tempfile
from pathlib import Path
P=Path(__file__).resolve().parent
E=P.parent
H=E.with_name('E920')/'oil_study'
sys.path[:0]=[str(H),str(E.with_name('E920')/'auxiliary')]
def pairs(work,write=False):
    import ground
    from four_site import FOUR,TINY,noise,result,bisect
    m=FOUR[2]/FOUR[3]*1.002/.998
    rms=noise(FOUR,TINY,1000.)['white_output_RMS_uV']*1e-6
    extrema={}
    for f in sorted(work.glob('oil-ground-0.*.csv')):
        with f.open() as fh:rows=list(csv.reader(fh))
        for leg in (1,2):
            with tempfile.TemporaryDirectory() as scratch:
                trial=Path(scratch)/f.name
                with trial.open('w',newline='') as fh:
                    csv.writer(fh).writerows([['F1.1' if leg==2 and line[0]=='F1.2' else
                                            'F1.2' if leg==2 and line[0]=='F1.1' else line[0],*line[1:]] for line in rows])
                data=list(ground.responses(trial))
            assert len(data)==5*3*3*7*4
            for r in data:
                grade=0 if r['primary'] else 1 if r['phase']!='over' and r['logic']!='U201.40' else 2
                for k in range(grade,3):
                    for i,(a,b) in enumerate([('signed_uV','signal_B_uV'),('exc_uV','exc_B_uV')]):
                        value=m*abs(r[a])+.21*abs(r[b])
                        key=(f.stem,k,i)
                        if key not in extrema or value>extrema[key][0]:
                            extrema[key]=(value,f"F1.{leg} {r['phase']} {r['model']} {r['cpu']} {r['logic']} {r['return_pad']} {r['source']}V")
    assert len(extrema)==24
    dest=P/"dual-HOLD.csv"
    buf=io.StringIO()
    w=csv.writer(buf,lineterminator='\n')
    w.writerow('envelope signal_uV signal_case reference_uV reference_case debit_ppm temp_K sigma margin_ppm limit_K'.split())
    for k,label in enumerate(('primary','with_BOX_peak','all_stress')):
        (s,cs),(v,cv)=[max((val,f+' '+case) for (f,c,j),(val,case) in extrema.items() if c==k and j==i) for i in (0,1)]
        debit=(s+.9457*v)/(.8*4.89-v*1.e-6)
        for sigma in (3,6):
            def spare(t):
                return result(FOUR,TINY,t,aging=0.,fnoise=sigma*rms,extra=0.,quick=True)['spare_ppm']-debit
            limit=bisect(spare,0.,125.)
            for delta in (60,65,85,125):
                trial=spare(delta)
                if delta==60:print(label,'sigma',sigma,'debit',debit,'spare ppm',trial,'limit',limit)
                w.writerow([label,round(s,7),cs,round(v,7),cv,round(debit,7),delta,sigma,round(trial,7),round(limit,7)])
    if write:dest.write_text(buf.getvalue())
    assert buf.getvalue()==dest.read_text()
