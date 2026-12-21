"""Demand corners superimposed on the 12.2–15.8 V upstream cycle."""
from pathlib import Path
import tempfile
from stand import read,write,require
import sys


def schedule(profile,a,i,cap):
    # Preserve the first arrival ramp of the 'wide' reference. Use a
    # final complete cycle to reject the initial stored-charge bias.
    dt=1.
    u=5000. if cap<470. else 16000.
    if profile=='fine':dt=.25
    t=4020.
    h=2.*u+4000.
    reps=4 if cap<470. else 3
    battery=[(0.,12.6),(20.,12.6),(2020.,12.20),(4020.,12.20)]
    monitor=[(0.,i)]
    rise=20. if profile=='abrupt'else 200.
    on_at={'sync':0.,'abrupt':0.,'early':1000.,'late':2000.+u,'high':u,
        'warm':.25*h,'fine':0.,'fixed':0.}[profile]
    duty={'warm':.70,'high':1500./h,'early':.75,'fixed':0.}.get(profile,.45)
    require(on_at+h*duty<h and h*duty>=2.*rise or not duty,'clock')
    for j in range(reps):
        edge=t+j*h
        battery.extend(((edge+u,a),(edge+u+2000.,a),(edge+2.*u+2000.,12.2),(edge+h,12.2)))
        start=edge+on_at
        if duty:
            monitor.extend(((start,i),(start+rise,.75),(start+h*duty-rise,.75),(start+h*duty,i)))
    last=t+reps*h
    def spec(tuples):return 'PWL('+' '.join(f'{x:.10g}u {v}'for x,v in tuples)+')'
    return dict(cycles=reps,rise_us=u,high_offset_us=on_at,high_outer_share=duty,
        current_slew_us=rise if duty else 0.,initial_A=i,top_A=.75 if duty else i,
        dt_us=dt), (spec(battery),last,last-h,spec(monitor)if duty else '')


def cases():
    for body in ('fixed','sync','abrupt','early','late','high','warm','fine'):
        for a in (.50,.70,.75):
            if a==.75 and body!='fixed':continue
            yield body,a,120.
    for body in ('fixed','sync','warm'):yield body,.70,470.


def evaluate(source,dest):
    import score
    rows=read(source/'repeat-HOLD.csv')
    summary=list(score.checks(rows))
    write(dest,'cycles',summary)
    for row,q in zip(rows,summary,strict=True):
        q['family']+='/'+row['shape']
    write(dest,'repeat-summary',score.common(rows,summary))


def run(output):
    import source
    source.inputs()
    lead,=[t for t in read(source.B/'watch-tvslead-HOLD.csv')if t['candidate']=='candidate' and t['width']=='0.8']
    initial=source.protected.solve
    rows=[]
    for body,a,c in cases():
        config,repeated=schedule(body,15.8,a,c)
        for profile,corner in source.MODELS:
            spec=(body,'periodic',profile,corner,15.8,config['rise_us'],a,c,config['dt_us'])
            with tempfile.TemporaryDirectory()as temp:
                result=source.test(initial,Path(temp),lead,spec,repeated)
            result.update(config)
            rows.append(result)
            print(len(rows),body,profile,a,c,*(float(result[z])for z in
                 ('peak_F101','F1101','F1101_cycle_A','cycle_box_delta_mV','cycle_VIN_delta_mV')),flush=True)
    write(output,'repeat',rows)
    evaluate(output,output)


if __name__=='__main__':run(Path(sys.argv[1]))
