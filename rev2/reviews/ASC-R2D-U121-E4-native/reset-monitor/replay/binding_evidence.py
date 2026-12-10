"""Regenerate measured powered and cold decks from the fitted XML; verify and challenge the bindings."""
import argparse,csv,hashlib,json,re,tempfile
from pathlib import Path
from types import SimpleNamespace
from xml.etree import ElementTree as ET
from issued import HASHES
from native import read,value,verify
from ripple_trial import fitted_inputs,run
from stream_cold import fitted_deck

def digest(b):return hashlib.sha256(b).hexdigest()
def go(a):
    a.output.mkdir(exist_ok=True,parents=True);parts=read(a.xml);contract=json.loads(a.contract.read_text());verify(parts,contract);cases=[];mutations={}
    if digest(a.timing.read_bytes())!=HASHES['timing']:raise ValueError('unexpected issued timing CSV')
    with a.timing.open() as h:rows=list(csv.DictReader(h))
    for num in (14,130):
        expected=(a.cold/str(num)/'cold.cir').read_bytes()
        generated=fitted_deck(parts,rows[num-1]).encode();assert generated==expected
        cases.append(dict(case='cold row '+str(num),sha256=digest(generated),identical=True))
    def fixture(xml,ct,out):
        opt=SimpleNamespace(input=a.input,output=out,xml=xml,contract=ct,excitation='syncout',prepare_only=True)
        opt.parts,opt.input=fitted_inputs(opt)
        return opt
    with tempfile.TemporaryDirectory(dir=a.output) as tmp:
        tmp=Path(tmp);settings=fixture(a.xml,a.contract,tmp/'fitted')
        groups=[(state,base/state) for base in (a.powered,a.lowline) if base for state in ('locked','lost-low','lost-high')]
        if a.pin_bound:groups.append(('locked',a.pin_bound))
        for state,parent in groups:
            for folder in sorted(parent.glob('*')):
                res=folder/'result.json'
                if not res.is_file():continue
                d=json.loads(res.read_text());assert d['solve']=='measured'
                settings.clock_state=state;settings.direct_loss=d['loss_source']=='direct-PWL';settings.max_ns=float(d['max_step_ns'])
                settings.min_pin_swing=d.get('SYNCOUT_min_pin_swing',False);settings.coupling_scale=d.get('C184_scale',1);settings.damping_scale=d.get('R185_scale',1)
                settings.output=tmp/(parent.parent.name+'-'+parent.name+'-'+state)
                case=[d['line_V'],d['R_kohm'],d['C_nF'],d['source_R_including_R110_ohm'],d['FET_R_ohm'],d['load_A'],d['stop_us']]
                run(case,settings)
                generated=(settings.output/folder.name/'trial.cir').read_bytes();expected=(folder/'trial.cir').read_bytes()
                assert generated==expected,(state,folder)
                cases.append(dict(case=str(folder.relative_to(parent.parent.parent)),sha256=digest(generated),identical=True))
        for ref,adjusted,element in [('R121','14.7k','Rrt'),('R124','2k','Rcomp'),('C125','180n','Ccomp'),('C126','120p','Chf'),('L121','47u','Lcoil')]:
            doc=ET.parse(a.xml);doc.find(f'components/comp[@ref="{ref}"]/value').text=adjusted
            mx=tmp/(ref+'.xml');doc.write(mx,encoding='utf-8')
            ct={**contract,ref:{**contract[ref],'value':adjusted}};mc=tmp/(ref+'.json');mc.write_text(json.dumps(ct))
            try:altered=fixture(mx,mc,tmp/ref)
            except ValueError as ex:
                if ref!='L121' or 'DCR' not in str(ex):raise
                mutations[ref]={'value':adjusted,'explicit_rejection':str(ex)};continue
            orig=(settings.input/'8/closed.cir').read_text();new=(altered.input/'8/closed.cir').read_text();pat='(?m)^'+element+' .*$';before=re.search(pat,orig)[0];after=re.search(pat,new)[0];assert before!=after
            mutations[ref]={'value':adjusted,'before':before,'after':after}
    (a.output/'native-bindings.json').write_text(json.dumps({'candidate_xml_sha256':digest(a.xml.read_bytes()),'contract_sha256':digest(a.contract.read_bytes()),'issued_timing_sha256':HASHES['timing'],'identical_decks':cases,'changed_input_checks':mutations},indent=2)+'\n')
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    for k in ('xml','contract','timing','input','powered','cold','output'):ap.add_argument(k,type=Path)
    ap.add_argument('--lowline',type=Path);ap.add_argument('--pin-bound',type=Path);go(ap.parse_args())
