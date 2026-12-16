"""Synthetic GR1 pressure groups through the compiled oil model and production CLI."""
import csv,io,subprocess,json,hashlib,struct,zlib,itertools
from pathlib import Path

def encode(rows):
    f=io.StringIO()
    w=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return f.getvalue()

def observation(station,code,reference):
    def correct(k,v):
        a,b,c,d,_=station['parsed'][k]
        return c+(v-a)*(d-c)/(b-a)
    exc=16096/4000
    sig=code*exc/32768
    ratio=correct('SIG',sig)/correct('EXC',exc)
    return dict(signal_adc_V=sig,exc_adc_V=exc,logger_ratio=round(ratio,10),
                unclamped_residual_psi=round((ratio-.1)*187.5-reference,7))

def grid(station,run):
    rows=[]
    for n,(temp,load,ref) in enumerate(itertools.product([0,60],[15,73],[0,150])):
        stamp=1000000+n*50000
        row=dict(t_us=stamp,board_V=5,remote_V=4.98,supply_mV=10,return_mV=10,error_mV=1,
                 load_mA=load,load_error_mA=1,board_sig_V=4.492 if ref else .508,
                 remote_sig_V=4.482 if ref else .498,reference_psi=ref,reference_error_psi=.1,
                 temp_C=temp,temp_error_C=.5,step_id=f'L{n//2%2}T{n//4}P{n%2}',
                 calibration_sha256=run['calibration_sha256'],acquisition_us=stamp-1000,
                 validity=1,quality=0,oil_flags=0,indicated_psi=149.7 if ref else .3)
        row.update(observation(station,29438 if ref else 3330,ref))
        rows.append(row)
    return rows

def recording(station,rows,*,wrong_boot=False,wrong_crc=False,raw_offset=0,reset=False,
              wrong_code=False,wrong_age=False,wrong_revision=False,wrong_flags=False):
    """Use the logger's actual GH2, GB1, GK1/GQ1 and GJ1/GW1/GO1 layouts."""
    from pressure import firmware
    payload=bytearray()
    seed=zlib.crc32(struct.pack('<IQ',4,900000))
    seq=0
    def append(tag,flags,n,t,data,prior=None):
        body=struct.pack('<3sBIQ12s',tag.encode(),flags,n,t,data)
        crc=zlib.crc32(body if prior is None else struct.pack('<I',prior)+body)
        payload.extend(body+struct.pack('<I',crc))
        return crc
    def add(tag,flags,t,data):
        nonlocal seed,seq
        seed=append(tag,flags,seq,t,data,seed)
        seq+=1
    source=int(json.loads((firmware/'SOURCE_MANIFEST.json').read_text())['input_sha256'][:16],16)
    mac=int.from_bytes(bytes.fromhex(station['unit'].replace(':','')),'little')
    boot=int(station['installed_boot'],16)
    append('GH2',1,seed,900000,struct.pack('<QHH',source,7,2))
    append('GB1',1,4,boot+wrong_boot,struct.pack('<QHBB',mac,0,1,0))
    crc=int(station['crc'],16)
    add('GK1',3,950000,struct.pack('<II4B',crc,5,3,3,0,4))
    fields=struct.pack('<12f',*station['parsed']['SIG'],*station['parsed']['EXC'],.1,.9)
    for i in range(4):
        add('GQ1',i,950000,fields[i*12:i*12+12])
    for n,row in enumerate(rows):
        stamp=int(row['t_us'])
        sig=round(float(row['signal_adc_V'])/float(row['exc_adc_V'])*32768)
        ref=round(float(row['exc_adc_V'])*4000)
        psi=(float(row['logger_ratio'])-.1)*187.5
        raw=round(max(0,min(150,psi))*1000)
        add('GJ1',int(reset and n==0),stamp-200,
            struct.pack('<III',800,25001 if wrong_age else 900,1+int(wrong_revision and n==1)))
        add('GW1',1,stamp-200,struct.pack('<hhiI',sig+wrong_code,ref,raw+raw_offset,500000))
        add('GO1',int(wrong_flags),stamp,struct.pack('<III',65535 if wrong_flags else
            round(float(row['indicated_psi'])*10),1000,crc+wrong_crc))
    return bytes(payload)

def vectors(folder,run,station,evidence,cli):
    source=evidence.parents[1]/'firmware-source/firmware/rev1/cca_telemetry/src'
    ino=(source.parent/'cca_telemetry.ino').read_text()
    start=ino.index('      g_oilPsi = g_oilHaveValidSample ?')
    block=ino[start:ino.index('    }',start)]
    assert 'ADC_IIR_ALPHA = 0.5f;' in ino
    assert 'static_cast<uint16_t>(clampFloat(g_oilPsi * 10, 0, 1500) + 0.5f)' in ino
    program=r"""
#include "oil_model.h"
#include <cstdio>
#include <initializer_list>
int main(){
    oil::Calibration cal;
    for(auto k:{&cal.signal,&cal.excitation}){
        k->points=3;
        if(scanf("%f%f%f%f%f",&k->raw[0],&k->raw[1],&k->volts[0],&k->volts[1],&k->maxError)!=5)return 1;
    }
    float x,y,g_oilPsi=NAN;
    bool g_oilHaveValidSample=false;
    constexpr float ADC_IIR_ALPHA=.5f;
    while(scanf("%f%f",&x,&y)==2){
        auto g_oilReading=oil::evaluate(x,y,cal);
        if (g_oilReading.flags) g_oilHaveValidSample=false;
        else {
            FILTER
        }
        printf("%.9f %d %.8f %.1f\n",g_oilReading.ratio,g_oilReading.flags,g_oilReading.psi,
               floor(g_oilPsi*10+.5f)/10.);
    }
}"""
    exe=folder/'model'
    subprocess.run(['c++','-std=c++17','-I',source,'-x','c++','-','-o',exe],
                   input=program.replace('FILTER',block),text=True,check=True)
    maps=station['parsed']
    def compiled(pairs):
        inp=' '.join(map(str,maps['SIG']+maps['EXC']+pairs))
        return [line.split() for line in subprocess.check_output([exe],input=inp,text=True).splitlines()]
    def inverse(k,v):
        a,b,c,d,_=maps[k]
        return a+(v-c)*(b-a)/(d-c)
    def write(k,data):
        p=folder/k
        if isinstance(data,bytes):p.write_bytes(data)
        else:p.write_text(data)
        run['artifacts'][k]['sha256']=hashlib.sha256(p.read_bytes()).hexdigest()
    plan,loom=[(folder/k).read_text() for k in ('pressure_plan','loom')]
    original=(folder/'pressure').read_bytes()
    rows=list(csv.DictReader(io.StringIO(loom)))
    bound=run['measured_bounds']
    write('pressure_plan',json.dumps(dict(json.loads(plan),limit_psi=4)))
    bound.update(installed_limit_psi=4)
    results=[]
    for ratio,code in [(.0799,2619),(.096,3146),(.1016,3330),(.8984,29438),(.904,29622)]:
        # Preserve exact analog controls and test nearest realizable digital samples.
        value,flags,out,_=compiled([inverse('SIG',5*ratio),inverse('EXC',5)])[0]
        assert abs(float(value)-ratio)<2e-6
        invalid=ratio==.0799
        assert (flags=='4' and out=='nan') if invalid else (flags=='0' and abs(float(out)-max(0,min(150,(ratio-.1)*187.5)))<.001)
        ref=150 if ratio>.5 else 0
        i=int(ref>0)
        row=dict(rows[i],board_sig_V=round(5*ratio,6),remote_sig_V=round(5*ratio-.01,6),
                 **observation(station,code,ref))
        value,flags,out,published=compiled([row['signal_adc_V'],row['exc_adc_V']])[0]
        assert abs(float(value)-row['logger_ratio'])<2e-6 and flags==('4' if invalid else '0')
        row.update(validity=4 if invalid else 1,oil_flags=flags,indicated_psi=0 if invalid else published)
        results.append(dict(row,compiled_ratio=value,compiled_psi=out,accepted=not invalid))
        sample=rows[:i]+[row]+rows[i+1:]
        write('loom',encode(sample))
        write('pressure',recording(station,sample))
        cli(not invalid,'invalid logger pressure' if invalid else 'MANUAL REVIEW')
        if invalid:
            # An operator cannot restore validity by clearing flags. Retain
            # the exact analog 0.0799 test alongside its quantized equivalent.
            forged=dict(row,validity=1,oil_flags=0,indicated_psi=0)
            write('loom',encode([forged]+rows[1:]))
            cli(False,'invalid logger pressure')
            forged.update(logger_ratio=ratio,signal_adc_V=inverse('SIG',ratio*5),
                          exc_adc_V=inverse('EXC',5),unclamped_residual_psi=-3.76875)
            write('loom',encode([forged]+rows[1:]))
            cli(False,'invalid logger pressure')
    write('pressure',original)
    for k,v,why in [('indicated_psi','NaN','nonfinite'),('quality',1,'invalid logger pressure'),
                    ('acquisition_us',-20000,'stale pressure'),('indicated_psi',1,'indication or residual'),
                    ('signal_adc_V',1,'fitted ADC'),('acquisition_us',999001,'pressure acquisition'),
                    ('t_us',1000001,'missing pressure publication'),('unclamped_residual_psi',0,'indication or residual')]:
        write('loom',encode([dict(rows[0],**{k:v})]+rows[1:]))
        cli(False,why)
    write('pressure_plan',plan)
    bound.update(installed_limit_psi=1)
    # Same steady pressure, quantized SIG 3362 then 3330 at REF 16096.
    # Only the second calculation is published in the normal 20 ms mode.
    prior=observation(station,3362,0)
    final=observation(station,3330,0)
    assert max(abs(v['logger_ratio']*5-.5105) for v in (prior,final)) < station['bounds']['SIG']
    first,second=compiled([prior['signal_adc_V'],4.024,final['signal_adc_V'],4.024])
    assert first[1]=='0' and second[1]=='0' and second[3]=='0.4' and round(float(second[2]),1)==.3
    row=dict(rows[0],board_sig_V=.5105,remote_sig_V=.5005,indicated_psi=second[3])
    sample=[row]+rows[1:]
    results.append(dict(row,compiled_ratio=second[0],compiled_psi=second[2],accepted=True))
    bound.update(installed_error_psi=.5,ratio_error=.000711)
    write('loom',encode(sample))
    write('pressure',recording(station,sample))
    cli(True,'MANUAL REVIEW')
    write('loom',encode([dict(row,indicated_psi=.3)]+rows[1:]))
    bound.update(installed_error_psi=.4)
    cli(False,'indication or residual')
    bound.update(installed_error_psi=.5)
    write('loom',encode(sample))
    for opts,why in [({'wrong_boot':True},'boot mismatch'),({'wrong_crc':True},'calibration mismatch'),
                     ({'wrong_revision':True},'changed pressure revision'),({'wrong_age':True},'invalid pressure inputs'),
                     ({'wrong_code':True},'pressure acquisition'),({'raw_offset':-100},'instantaneous pressure'),
                     ({'reset':True},'pressure initialization'),({'wrong_flags':True},'logger fault')]:
        write('pressure',recording(station,sample,**opts))
        cli(False,why)
    impossible=[dict(sample[0],indicated_psi=80)]+sample[1:]
    write('pressure',recording(station,impossible))
    write('loom',encode(impossible))
    cli(False,'unreachable pressure filter')
    write('loom',encode(sample))
    write('pressure',original[:-1])
    cli(False,'invalid pressure recording')
    target=evidence.parent/'631'
    target.mkdir(exist_ok=True)
    (target/'pressure.csv').write_text(encode(results))
    write('pressure',original)
    write('loom',loom)
    bound.update(installed_error_psi=.4,ratio_error=.000394)
    print('PASS compiled oil model through CLI, 0.0799 invalid at 4 psi allowance, both clamps, stale, quality, ADC mismatch and NaN')
    print('PASS paired GR1 filter: W 0.302 psi, O 0.4 psi accepted, substituted 0.3 and mismatched record groups rejected')
