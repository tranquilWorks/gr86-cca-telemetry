"""Cross-check the release inputs in their actual directories."""
import csv,hashlib,json,zipfile,re
from pathlib import Path
home=Path(__file__).resolve().parents[1]
def rows(p):
    with (home/p).open() as f:return list(csv.DictReader(f))
def sha(p):
    return hashlib.sha256((home/p).read_bytes()).hexdigest()
def obj(p):
    return json.loads((home/p).read_text())
with zipfile.ZipFile(home/'checks/plots-HOLD.zip') as z:
    paste=set()
    for side,ext in [('F','gtp'),('B','gbp')]:
        gerber=z.read('HOLD/GR86_Rev1-'+side+'_Paste.'+ext).decode()
        names=re.findall(r'%TO.C,([^*]+)\*%',gerber)
        expected={r['Designator'] for r in rows('assembly/SMT.csv') if r['Layer']==('Top' if side=='F' else 'Bottom')}
        assert len(names)==len(expected) and set(names)==expected and not paste.intersection(names)
        paste.update(names)
    assert len(paste)==356
print('PASS both stencil faces, all 356 SMT references once, manual and owner absent')
template=obj('bench/first-article/run-template.json')
for key,filename in [('display_sha','dash'),('logger_sha','cca_telemetry')]:
    assert template[key]==sha('checks/images/'+filename+'.ino.bin')
sim=obj('station/simulated.json')
assert template['board_sha']==sha('cad/GR86_Rev1.kicad_pcb')
rfq=(home/'bench/procurement/RFQ.md').read_text()
assert template['board_sha'] in rfq and sha('checks/plots-HOLD.zip') in rfq
assert sim['version']==5 and all('ratio_upper' in r for r in sim['readings'] if r['raw_V'][0] is not None)
assert sim['mode']=='simulated' and sim['equipment']['firmware_sha256']==template['logger_sha']
assert sim['before_boot']!=sim['after_boot'] and sim['outputs_off']
print('PASS current traveler image pins and separate simulated station report')
for path in ['checks/paths.csv','checks/routing/catalog-paths.csv','bench/outer160/paths.csv']:
    data=rows(path)
    assert len(data)==25 and sum(x['load']=='U202.5' for x in data)==1
for path in ['checks/concurrent.csv','checks/routing/catalog-concurrent.csv']:
    data=rows(path)
    assert len(data)==384 and 'required_feed_V' not in data[0]
assert len(rows('checks/46c/coupons.csv'))==100
assert len(rows('checks/46c/sense.csv'))==56
assert len(rows('checks/bulk-timing.csv'))==180
print('PASS all 25 path destinations, 768 local power rows, 180 bulk, 100 USB and 56 sense screens')

timing=rows('checks/bulk-timing.csv')
phases=rows('checks/46c/phases.csv')
sense=rows('checks/46c/sense.csv')
assert len(phases)==132
assert all(r['within_conditional_limits']=='False' for r in phases
           if r['phase'] in ('renewed charging','display stress'))
from bulk import caps,branch
assert {float(r['cap_uF']) for r in timing}==set(caps)
for cap in caps:
    chosen=[r for r in sense if r['phase']==f'pre-release-{cap}uF']
    assert len(chosen)==4 and all(abs(float(r['total_A'])-.190-branch(cap)/1000)<1e-8 and
                                 float(r['feedback_rise_margin_mV'])>0 for r in chosen)
assert len(rows('checks/882/recovery.csv'))==324
access=rows('checks/882/contacts.csv')
assert len(access)==64 and all(r['disposition']=='reject screen' for r in access if r['surface']=='top')
assert len([r for r in access if r['disposition']=='trial only' and r['profile']=='fine'])==16
assert len([r for r in access if r['disposition']=='trial only' and r['profile']=='standard'])==16
assert len([r for r in sense if r['phase'].startswith('E95') and float(r['feedback_fall_margin_mV'])>0])==24
print('PASS common C206 corners, 132 load cases, 324 return profiles and 64 probe screens')

targets=rows('checks/82e/targets.csv')
assert len(targets)==4 and all(float(r['mask_etch_margin_mm'])>.025 and float(r['shank_margin_mm'])>.075 for r in targets)
assert {r['net'] for r in targets}=={'SENSOR_REG','EXC_DIV_TOP','EXC_FB','EXC_DIV_BOT'}
print('PASS historical F96 fixture targets, RFQ, board, logger and display identity')

assert template['decoder']=='E9.9' and template['inspection']=='E9.11' and not template['qualification_lead']
assert {'receiver','bus_turns','ble_events'}<=template['channels'].keys()<=template['artifacts'].keys()
approved=rows('checks/07b/targets.csv')
assert len(approved)==4 and all(r['scenario']=='F98' for r in approved)
for r in approved:
    assert float(r['mask_etch_margin_mm'])>.025 and float(r['shank_margin_mm'])>.075 and float(r['paste_margin_mm'])>0
    assert ('('+format(float(r['x_mm']),'.3f')+','+format(float(r['y_mm']),'.3f')+')') in (home/'station/README.md').read_text()
for pad in ('1','2'):
    samples={s['total_registration_um']:s for s in rows('checks/07b/fixture.csv')
             if s['ref']=='R1403' and s['pad']==pad}
    assert samples['30']['previous_pass']=='False' and samples['39.539']['revised_pass']=='True'
    assert samples['39.54']['revised_pass']=='False'
print('PASS F98 coordinates, paste, mask and registration sensitivity')
assert all(json.loads(path.read_text())['decoder']==template['decoder'] for path in
    (home/'desktop/example/expected').glob('*/manifest.json'))
for model in (sim,obj('checks/019/host-station.json')):
    assert model['version']==5 and model['parsed']['crc']==model['crc']
    assert model['equipment']['firmware_sha256']==template['logger_sha']
    dates=[model['started_utc'],*(r['captured_utc'] for r in model['readings']),model['finished_utc']]
    assert dates==sorted(dates) and all(t[:10]==model['date'] and t.endswith('Z') for t in dates)
    for key,digest in [('pre_cycle','pre_sha256'),('post_cycle','readback_sha256')]:
        assert hashlib.sha256(model[key].encode()).hexdigest()==model[digest]
assert {r['scenario'] for r in targets}=={'F96'}
assert all(float(r['paste_margin_mm'])>0 for r in targets)
for r in rows('bench/first-article/record.csv'):
    plan='ITP' if r['test_id'].startswith('I') else 'ATP'
    step,=[x for x in (home/f'bench/first-article/{plan}.md').read_text().splitlines()
           if x.startswith('| '+r['test_id']+' |')]
    assert [x.strip() for x in step.split('|')[2:4]]==[r['step'],r['acceptance']]
grid=rows('checks/240/display.csv')
supported=[r for r in grid if r['result']=='pass' and r['render_us']=='30000']
assert len(supported)==322 and all(min(int(r[k]) for k in ('visible_min','wire_min'))>=20 and
    int(r['max_latency_us'])<=250000 and int(r['max_gap_us'])<=250000 and
    int(r['oil_gap_us'])<=5000 and not int(r['rejected']) and not int(r['suppressed_draws']) and
    int(r['min_spacing_us'])>=28000 and int(r['span20_us'])+26000+8<=1000000 and
    int(r['peak_draw_age_us'])==int(r['peak_request_age_us']) and
    0<int(r['peak_draw_age_us'])<=int(r['draw_limit_us'])==106000 for r in supported)
loaded=[r for r in supported if r['loaded']=='1']
assert len(loaded)==170 and all(int(r['guard_lower_us'])>=200 for r in loaded)
faults=rows('checks/240/oil_stalls.csv')
assert len(faults)==7 and all((r['result']=='pass')==(int(r['oil_gap_us'])<=5000 and
    not int(r['stale'])) for r in faults)
rejoin=rows('checks/240/rejoin.csv')
assert len(rejoin)==21 and all(r['result']=='recovery' and r['lost']==r['rejected'] and
    int(r['reset_to_draw_upper_us'])>=int(r['reset_to_valid_us'])>0 for r in rejoin)
stall,reset=rows('checks/240/display_controls.csv')
assert stall['result']=='reject' and stall['invalid']==stall['rejected']=='754'
assert reset['lost']==reset['rejected']=='32' and reset['result']=='recovery'
print('PASS station v5, E9.9 decoder, E9.11 inspection, procedure and traveler, 322 display schedules and separate reset and stall controls')

cases=obj('checks/631/chronology.json')
assert len(cases)==7 and sum(c['decision']=='retain' for c in cases)==2
for c in cases:
    elapsed=c['tail_us']+c['head_us']
    possible=elapsed*4000<=(c['proposed_us']+c['uncertainty_us'])*4001
    assert c['lower_counter_us']==elapsed and (c['duration_us'] is not None)==possible
assert any(c['first_us']==27000000 and c['decision']=='reject' for c in cases)
screens=rows('checks/631/restart.csv')
assert len(screens)==288 and sum(r['result']=='NO_START' for r in screens)==48
nominal=[r for r in screens if r['start_drop_V']=='0.75' and r['load_edge']=='sense']
assert len(nominal)==72 and all(r['result']=='WITHIN_MODEL' for r in nominal)
print('PASS seven cross-boot timelines and 288 restart screens including unsupported cases')

actions=rows('checks/631/ACTIONS.csv')
assert [item['id'] for item in actions]==list('12345678')
for item in actions:
    for column in ('implementation','local_control','evidence'):
        assert (home/item[column]).is_file(),item
fixture=rows('checks/631/fixture.csv')
for pad in ('1','2'):
    samples={r['total_registration_um']:r['within_model'] for r in fixture
             if r['ref']=='R1403' and r['pad']==pad}
    assert samples['20.0']==samples['27']=='True' and samples['27.54']==samples['75']=='False'
print('PASS eight review items mapped to controls and evidence, F96 sensitivity limits retained')

latest=rows('checks/07b/ACTIONS.csv')
assert [r['id'] for r in latest]==[str(i) for i in range(1,11)]
for item in latest:
    assert item['local_result']=='PASS' and item['external_result']=='OPEN'
    for key in ('implementation','local_control','evidence'):
        assert (home/item[key]).is_file(),item

def challenges(name,status):
    lines=(home/'checks/07b'/(name+'.txt')).read_text().splitlines()
    results=[s.split(' | ') for s in lines]
    assert all(len(r)==4 and r[0]=='PROBE' and r[2]==status and r[3] for r in results)
    labels={r[1] for r in results}
    assert len(results)==len(labels)==18
    return labels
assert challenges('before','ADMITTED')==challenges('after','BLOCKED')
print('PASS E9.8 controls, 18 paired negative cases, ten review areas and open external gates')

# Test the current procedure against the same accepted document and
# schema the operator receives. The historical records stay pinned.
import sys
sys.path[:0]=[str(home/'bench'),str(home/'bench/first-article')]
from acquisitions import SOURCES,TOPICS
forms=rows('bench/first-article/record.csv')
assert set(SOURCES)=={r['test_id'] for r in forms if r['test_id']!='A09'}
assert all(not r[k] for k in ('acquisition_id','captured_utc','recorder','installed_boot') for r in forms)
assert template['installed_boot']=='' and template['bus_edge_error_us'] is template['display_epoch_us'] is None
assert {'phase','analyzer','probe_zero','sd_activity'}<=template['artifacts'].keys()
assert {k for k,v in template['artifacts'].items() if 'acquisition_id' in v}=={v[0] for v in SOURCES.values()}|{'presentation'}
guide=(home/'bench/first-article/CAPTURES.md').read_text()
for key,keys in SOURCES.items():
    assert set(keys)<=template['artifacts'].keys()
    topics='`'+TOPICS[key]+'`' if key in TOPICS else '—'
    assert '| '+key+' | `'+' '.join(keys)+'` | '+topics+' |' in guide
for key in ('probe_zero','sd_activity','power_peaks'):
    headings=','.join(rows('checks/f45/synthetic-'+key+'.csv')[0])
    assert '| '+key+' | '+headings+' |' in guide
for entry in obj('desktop/example/expected/index.json'):
    assert entry['manifest_sha256']==sha('desktop/example/expected/'+entry['folder']+'/manifest.json')
    assert isinstance(obj('desktop/example/expected/'+entry['folder']+'/manifest.json')['clock_points'],list)
print('PASS E9.11 blank inputs, 15 step receipts plus observer, observation keys and desktop manifest pins')

current=rows('checks/f45/ACTIONS.csv')
assert [r['id'] for r in current]==list(map(str,range(1,13)))
assert [r['prior'] for r in current[:7]]==['A07','P3 SD','P3 BLE','T1','S3','D1','Q2']
for item in current:
    assert item['local_result']=='PASS' and item['external_result']=='OPEN'
    assert all((home/item[key]).is_file() for key in ('implementation','local_control','evidence'))
print('PASS E9.9 seven host issues and five follow-up areas, external evidence pending')

# E9.11 keeps the desktop reader independent of the traveler revision.
import subprocess,tempfile
base=home/'bench/first-article'
observer=base/'trace'
profile=obj('bench/first-article/trace/profile.json')
assert profile['role']=='characterization only'
import importlib.util
spec=importlib.util.spec_from_file_location('display_build',home/'display/check_build.py')
display_build=importlib.util.module_from_spec(spec)
spec.loader.exec_module(display_build)
issued=obj('checks/240/issued.json')
assert issued['role']=='issued' and issued['sources']==display_build.sources()
screen=home/'checks/images/dash.ino.bin'
assert issued['files']['bin']==sha(screen)==template['display_sha']
assert screen.read_bytes()[176:208].hex()==issued['files']['elf']
assert issued['files']['partitions.bin']==sha(home/'checks/images/dash.ino.partitions.bin')==profile['partition_sha256']
bench_app=observer/'GR86RX10-bench-only.bin'
assert sha(bench_app)==profile['application_sha256']!=template['display_sha']
assert bench_app.read_bytes()[176:208].hex()==profile['elf_sha256']
with tempfile.TemporaryDirectory() as tmp:
    directory=Path(tmp)/'observe'
    subprocess.run([sys.executable,observer/'stage.py',directory],check=True)
    assert {p.name:sha(p) for p in directory.iterdir()}==profile['sources']
for filename in ('examples','routine-example'):
    example=obj('checks/240/'+filename+'.json')
    assert example['kind']=='synthetic' and example['automatic_release'] is False
assert {'startup_uart','display_runs','issued_presentation','issued_outages','issued_recovery','trace_binary'}<=template['artifacts'].keys()
illustration=obj('checks/240/examples.json')
runs=illustration['display_runs']
assert runs['schema']=='GR86-BOX-2'
assert runs['issued']['image_sha256']==template['display_sha']
assert runs['characterization']['image_sha256']==profile['application_sha256']
assert runs['identity']['logger_sha']==template['logger_sha']
assert runs['issued']['capture_id']!=runs['characterization']['capture_id']
assert 'issued_outages' in runs['issued']['sha256']
import outages
cycles=illustration['issued_recovery']['cycles']
assert [(r['mode'],r['case']) for r in cycles]==[(m,p) for m in outages.MODES for p in outages.PHASES]
assert all(len(r['originals'])==4 and r['expiry_upper_us']<=250000 for r in cycles)
assert len({r['cycle_id'] for r in cycles})==6
for step in ('I05','I06','I07','A01','A06','A07','A08'):
    assert next(r['acceptance'] for r in forms if r['test_id']==step)
register=rows('checks/019/ACTIONS.csv')
assert [r['prior'] for r in register]==['P3 SD','D1','S3','UTC']
for item in register:
    assert item['local_result']=='PASS' and item['external_result']=='OPEN'
    assert all((home/item[key]).is_file() for key in ('implementation','local_control','evidence'))
register=rows('checks/240/ACTIONS.csv')
assert [r['prior'] for r in register]==['D1 expiry','A06','P3 SD','Host report']
assert [r['external_result'] for r in register]==['OPEN','OPEN','OPEN','N/A']
for item in register:
    assert item['local_result']=='PASS'
    assert all((home/item[key]).is_file() for key in ('implementation','local_control','evidence'))
print('PASS E9.11 four local controls and open measurements, staged observer source, ELF descriptor and application')
