"""Exercise E9.5's host A06 harness with the GR86 RPM decoder running at 100 Hz."""
import sys,tempfile,subprocess,bisect
from pathlib import Path
e=Path(sys.argv[1]).resolve()
sys.path.insert(0,str(e/'bench/first-article'))
from inspect_run import display_acceptance
if '--trial' in sys.argv:
    print('Scratch inspector trial, count fresh unchanged repeats once.')
    s=(e/"bench/first-article"/"inspect_run.py").read_text()
    s=s.replace('    last_src=previous_glyph=None','    last_src=previous_glyph=previous_raw=None')
    s=s.replace('or src>last_src+2*uncertainty)', 'or src>last_src+2*uncertainty or (src==last_src and pa==previous_raw and t-src+2*uncertainty<=250000))')
    s=s.replace('        last_src=src\n        glyph=', '        repeat=last_src==src\n        last_src,previous_raw=src,pa\n        glyph=')
    s=s.replace('check(glyph not in recent or src-recent[glyph]>250000+2*uncertainty,','check(repeat or glyph not in recent or src-recent[glyph]>250000+2*uncertainty,')
    scope={'__file__':str(e/'bench/first-article/inspect_run.py'),'__name__':'trial_module'}
    exec(s,scope)
    display_acceptance=scope['display_acceptance']
s=(e/'display/rate.py').read_text().split('    import sys,csv,bisect')[0]
s=s.replace('#include "endpoint.h"','#include "endpoint.h"\n#include "../../pidmaps/gr86_2022.h"')
s=s.replace('const uint64_t src=T/20000;', '''const uint64_t src=T/20000;
   if(T>=10000 && std::getenv("ADD_RPM")){
     const uint16_t rpm=2500+(T/10000)%500;
     const uint8_t can[8]={0,0,uint8_t(rpm),uint8_t(rpm>>8)};
     pidmaps::observeVehicleFrame(&pidmaps::GR86_2022,true,0x040,false,false,can,8,T/10000*10000);
   }
''')
exec(s)
import os
with tempfile.TemporaryDirectory() as tmp:
    folder=Path(tmp)
    run(e,folder)
    for changing in (False,True):
        env=dict(os.environ)
        env.pop('ADD_RPM',None)
        if changing:env['ADD_RPM']='1'
        out=subprocess.check_output([folder/'rate','4970','0','32'],env=env,text=True)
        wire=[dict(zip(('t_us','id','pressure_Pa','source_us'),row.split()[1:])) for row in out.splitlines() if row.startswith('WIRE ')]
        timeline=[int(r['t_us']) for r in wire]
        frames=[]
        for t in range(960050,61040000,40000):
            r=wire[bisect.bisect_right(timeline,t-8)-1]
            frames.append(dict(frame=len(frames),id=r['id'],glyph_psi=format(int(r['pressure_Pa'])/6894.757,'.1f'),t_us=t))
        inputs=dict(window_us=[1000000,61000000],concurrent_load=True,time_error_us=4)
        summary={}
        repeats=[(x,y) for x,y in zip(wire,wire[1:]) if x['source_us']==y['source_us'] and 1000000<=int(y['t_us'])<61000000]
        print('RPM changing',changing,'60 s repeated oil times',len(repeats),'first',repeats[:1])
        print(next(row for row in out.splitlines() if row.startswith('TEST ')))
        try:
            display_acceptance(wire,frames,summary,inputs,derive=True)
            print(display_acceptance(wire,frames,summary,inputs))
            if repeats:
                # Reused timestamp with different Pa must not pass even for a matching glyph.
                r=repeats[0][1]
                r['pressure_Pa']=str(int(r['pressure_Pa'])+1)
                try: display_acceptance(wire,frames,summary,inputs)
                except ValueError as exc: print('contradiction rejected',exc)
                else: raise AssertionError()
        except ValueError as err:
            print('Rejected by A06',err)
