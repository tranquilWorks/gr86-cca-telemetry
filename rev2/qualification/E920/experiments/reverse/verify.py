"""Verify the signed reverse-current study without modifying the candidate."""
import os,sys
sys.dont_write_bytecode=True
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','SD_JOBS'):
    os.environ[key]='1'
import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import panel,inlet_tail,variants,monitor,passive,intervention,reduce,timing,map_cases
from simulate_reverse import HERE,read,write,sha,require,tap

PROGRAMS=['logic.hpp','probe.hpp','panel.py','simulate_reverse.py','reduce.py','variants.py','monitor.py',
          'inlet_tail.py','map_cases.py','passive.py','intervention.py','timing.py','verify.py','README.md']
SUPPORT=['../paired-rearm/'+k for k in ('overlay.py','tap.py','tap.hpp','bridge.hpp','ports.py','roll.py',
            'starts.py','cut.py','restores-HOLD.csv')]+['../rearm/'+k+'.py' for k in (
            'matrix','study','series','sites','focus','precision','bounds','resistor')]
INPUTS=['../../checks/native.xml']+SUPPORT+['../'+n+'-'+k+'-HOLD.csv' for n in ('mixed','paired')for k in ('paths','enable')]+[
            '../../buck/watch-time-HOLD.csv','../../buck/watch-ingress-HOLD.csv','../../buck/input_recovery.py','../../buck/sensor_port.py',
            '../rebound/inputs-outputs.sha256']
TABLES=['traces','signed','ideal','tap','witness','markers','divider','post','exchange','alert','gate',
        'summary','slow','clamp','upstream','upstream-limit','upstream-RL']+[p+k for p in ('','monitor-')for k in ('prebias','choices','prebias-tap','alternate')]
OUTPUTS=[k+'-HOLD.csv'for k in TABLES]+[reduce.ARCHIVE]
SEAL=INPUTS+PROGRAMS+OUTPUTS

def check(path,expected=None):
    found=set()
    for line in path.read_text().splitlines():
        digest,name=line.split('  ')
        require(name not in found and sha(path.parent/name)==digest,'changed '+name)
        found.add(name)
    if expected is not None: require(found==set(expected),'receipt scope')
def issued():
    import recorder
    import xml.etree.ElementTree as xml
    recorder.timing()
    root=xml.parse(HERE/'../../checks/native.xml')
    parts={r.attrib['ref']:r.find("fields/field[@name='MPN']").text
           for r in root.findall('.//components/comp') if r.find("fields/field[@name='MPN']") is not None}
    for ref,part in {
        'U152':'TPS22953DQCR','U154':'MAX811MEUS+T','U121':'LM76002QRNPRQ1',
        'R128':'WSL1206R0390FEA','R151':'WSL1206R1500FEA','R160':'RN73C2A6K34BTDF',
        'R161':'RT0603BRD07931RL','R162':'RNCF0603TKY4K99','R163':'PTFR0603Q1K00N9',
        'R164':'TNPW06034K42BEEA','C168':'CL10B225KP8NNNC','C152':'GCM188R71H224KA64D',
        'R512':'RNCF0603TKW499R','R809':'TNPW06031K05BEEA','C802':'C0603X472F5GACAUTO',
    }.items(): require(parts.get(ref)==part,'part '+ref)
    tags={r.get('ref')+'.'+r.get('pin'):net.get('name')
          for net in root.findall('.//nets/net') for r in net.findall('node')}
    for net,pins in {
        '+5V':'R128.2 R151.1 R162.1',
        '3V3_ISO_IN':'R151.2 U152.1 U152.2 U152.3 U154.4',
        '3V3_ISO_ENABLE':'U152.4 R162.2 R163.1 C168.1',
        '3V3_ISO_SNS':'U152.8 R160.2 R161.1',
        '3V3_VIN':'U152.9 U152.10 R160.1 R164.1 U151.1 U151.2 U151.16',
        '/Power_3V3/ISO_PG':'U152.7 U154.3',
        'GND':'R163.2 R161.2 C168.2 U152.5 U154.1 U151.17'
    }.items():
        require(all(tags.get(k)==net for k in pins.split()),'net '+net)

def pins():
    issued()
    check(HERE/'inputs-outputs.sha256',SEAL)
    check(HERE/'../rebound/inputs-outputs.sha256')
    require(sha(HERE/'../../cad/GR86_Rev1.kicad_pcb')==
        '6336da91507fb06dad61b83387dd0f436b414441b2adaa2e6e4bb6bb765d7328','reference PCB')

def worker(spec):
    home,slot,n=spec
    for name,script in [('primary',panel),('retry',variants),('clamp',monitor)]:
        script.worker((home/name,slot,n))

def full(root,n):
    if n==1:worker((root,0,1))
    else:
        with ProcessPoolExecutor(max_workers=n)as pool:
            list(pool.map(worker,[(root,slot,n)for slot in range(n)]))

def summarize(dest,runs,gates):
    # Save worst rows and signed minima per family. Identical ISO and
    # timing models can have different cards or pulse controls.
    table=[]
    by={(r['study'],int(r['index'])):r for r in gates if r['type']=='motion'}
    for title,raw,params in runs:
        require(len(raw)==len(params),'paired rows')
        key='name' if title=='drop' else 'label'
        labels=sorted({s[key]for s in params})
        for label in labels:
            ids=[i for i,x in enumerate(params)if x[key]==label]
            worst=lambda values:min((v,i)for v,i in zip(values,ids,strict=True))
            margin=lambda i:930.-1e3*max(float(raw[i]['all128_A']),float(raw[i]['corrected_A']))
            rail=lambda i:float(by[title,i]['local_Y_mV'])
            gate=lambda i:float(by[title,i]['combined_mV'])
            q=lambda i:float(raw[i]['reverse_uC'])
            sh,shi=worst(map(margin,ids));ym,yi=worst(map(rail,ids));gm,gi=worst(map(gate,ids))
            counts=lambda fn:sum(fn(i)<0 for i in ids)
            peak= lambda k:max(float(raw[i][k])for i in ids)
            table.append(dict(panel=title,test=label,cases=len(ids),first=ids[0],max_return_uC=peak('reverse_uC'),
                max_return_case=max(ids,key=q),maximum_ON_uC=peak('joined_uC'),maximum_OFF_uC=peak('blocked_uC'),
                peak_A=peak('max_rev_A'),min_current_mA=sh,current_case=shi,current_misses=counts(margin),
                Y_mV=ym,Y_case=yi,Y_misses=counts(rail),gate_mV=gm,gate_case=gi,gate_misses=counts(gate),
                max_V3_at_4200_mV=1.e3*peak('max_shutdown3V3_V'),at_return_mV=1.e3*peak('Three_at_RUN_return_V'),
                sum_KCL_uC=max(peak('errX'),peak('errY'))))
    write(dest/'summary-HOLD.csv',table)
    return table

def build(dest,n=1,primary=None,retry=None,clamp=None):
    rows,history,ideal,taps=reduce.witness(dest,n,primary)
    alt,events,probes=map_cases.stagecheck(dest,n,retry)
    sims,fit,tests=map_cases.stagecheck(dest,n,clamp,arm=monitor)
    door=intervention.check(dest)
    intervention.incomplete_fall(dest,door)
    inlet_tail.check(dest,rows,history)
    passive.static(dest);passive.exchange(dest);passive.terminal(dest)
    flags=timing.gates(dest,[('drop',rows,taps),('prebias',alt,probes),('monitor',sims,tests)])
    leads=timing.markers(dest,history)
    alerts=timing.alert_test(dest,sims)
    stats=summarize(dest,[('drop',rows,history),('prebias',alt,events),('monitor',sims,fit)],flags)
    require(len(rows)==152 and len(alt)==213 and len(sims)==120 and len(ideal)==436,'trajectory scope')
    require(len(flags)==485*3 and len(leads)==152*8 and len(alerts)==36 and len(door)==768,'sensitivity scope')
    require(abs(float(rows[3]['reverse_uC'])-190.7054109)<1.e-6,'reference witness')
    require(abs(float(rows[39]['reverse_uC'])-float(alt[0]['reverse_uC']))<1.e-7,'trigger chronology')
    for k in tap.COLS:
        require(abs(float(alt[0][k])-float(rows[39][k]))<1.e-6,'CT comparator '+k)
    require(3.22<events[0]['negative_shunt_A']<3.24 and events[1]['negative_shunt_A']<.01
            and events[2]['shunt_spare_mA']>10. and events[3]['negative_shunt_A']>2.,'prebias controls')
    joined=[x for x in ideal if abs(x['path_ohm']-.211245768)<1.e-9]
    require(len(joined)==109 and max(abs(x['delta_uC'])for x in joined)<1.51,'time average comparator')
    require(min(r['reserve_PWM_us']for r in leads)>20. and min(r['reserve_after_tail_us']for r in leads)<0.,
            'keep late residual')
    require(any(x['clamp_spare_mV']<0. or x['EN_spare_mV']<0. for x in door),'pressure retained')
    require(fit[81]['retries']==2 and fit[81]['trigger_relative_us']>fit[81]['resume_us'] and
            .199<fit[81]['prebias_V']<.200 and fit[81]['positive_shunt_A']>2.9,
            'late isolation and failed slew control')
    require(.58<fit[80]['negative_shunt_A']<.59 and fit[80]['shunt_spare_mA']>0.
            and fit[72]['prebias_V']<0. and fit[72]['max_reverse_join_A']==0.,
            'distinguish the prebiased recovery controls')
    for prior,stop,low in zip(alerts[::3],alerts[1::3],alerts[2::3],strict=True):
        require(float(prior['marker_us'])<0 and float(stop['marker_us'])<float(low['marker_us']) and
                all(t['PWM_lead_us']>0 and t['commanded_card_us']>=25.-1.e-5 for t in (stop,low)),
                'coupled alert and remaining card load')
    require(abs(alerts[8]['request_to_PWM_us'])<1.e-5 and alerts[4]['difference_uC']>1.,
            'coincident loss and reverse variation')
    require(min(t['gate_mV']for t in stats)<-200. and max(t['max_V3_at_4200_mV']for t in stats)>120.,
            'do not erase adverse limits')
    print(len(rows),'discharges,',len(alt),'CT and prebias controls,',len(sims),'unissued monitor comparisons.')
    print(len(ideal),'RC comparisons,',len(flags),'ground cases,',sum(t['current_misses']for t in stats),
          'current misses and',sum(t['gate_misses']for t in stats),'gate misses. Engineering HOLD.')

def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--deep',action='store_true')
    a.add_argument('--jobs',type=int,choices=range(1,9),default=1)
    opts=a.parse_args()
    pins()
    with TemporaryDirectory()as directory:
        root=Path(directory)
        work=root/'sessions'
        args={}
        if opts.deep:
            full(work,opts.jobs)
            args=dict(n=opts.jobs,primary=work/'primary',retry=work/'retry',clamp=work/'clamp')
        build(root,**args)
        for name in OUTPUTS:
            if name!=reduce.ARCHIVE or opts.deep:
                require(sha(root/name)==sha(HERE/name),'replay changed '+name)
    pins()

if __name__=='__main__':main()
