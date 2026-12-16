"""Run with python3 filtered.py <repo-root> on 6311d34. All edits use a temporary copy."""
import tempfile,shutil,subprocess,sys,os,json
from pathlib import Path
root=Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory() as tmp:
    shutil.copytree(root/'rev2',Path(tmp)/'rev2')
    dest=Path(tmp)/'rev2/qualification/E9'
    qa=dest/'bench/first-article'
    ino_path=dest/'firmware-source/firmware/rev1/cca_telemetry'
    ino=(ino_path/'cca_telemetry.ino').read_text()
    start=ino.index('      g_oilPsi = g_oilHaveValidSample ?')
    block=ino[start:ino.index('    }',start)]
    assert 'ADC_IIR_ALPHA = 0.5f;' in ino
    assert 'static_cast<uint16_t>(clampFloat(g_oilPsi * 10, 0, 1500) + 0.5f)' in ino
    program=(qa/'pressure_test.py').read_text().split('program=r"""')[1].split('"""')[0]
    program=program.replace('float x,y;','float x,y, g_oilPsi=NAN; bool g_oilHaveValidSample=false; constexpr float ADC_IIR_ALPHA = 0.5f;')
    program=program.replace('auto r=oil::evaluate(x,y,cal);','auto r=oil::evaluate(x,y,cal);auto g_oilReading=r;'+block+'printf("published %.1f ",floor(g_oilPsi*10+.5f)/10.0);')
    exe=Path(tmp)/'model'
    subprocess.run(['c++','-std=c++17','-I',ino_path/'src','-x','c++','-','-o',exe],input=program,text=True,check=True)
    maps=json.loads((dest/'checks/82e/host-station.json').read_text())['parsed']
    ref=16096*.00025
    vals=maps['SIG']+maps['EXC']+[3362*ref/32768,ref,3330*ref/32768,ref]
    out=subprocess.check_output([exe],input=' '.join(map(str,vals)),text=True)
    print('Actual firmware filter applied to test model (published psi, ratio, flags, instantaneous psi)',out,sep='\n',flush=True)
    assert 'published 0.4 ' in out
    template=(qa/'test.py').read_text()
    pre,sep,_=template.partition('    def bad_file(k,transform,why):')
    assert sep
    pr=qa/'filtered_case.py'
    pr.write_text(pre+r"""
    p=folder/'loom'
    # Fixed board at 510.5 mV and remote at 500.5 mV, excitation 5 V,
    # codes SIG 3362 then 3330 with REF 16096 both within 2.5 mV, within station bound of 2.73 mV.
    assert .0025 < sim['bounds']['SIG']
    before=p.read_text().replace(',.508,.498,.1016,0,',',.5105,.5005,.10161026936,0,',1)
    before=before.replace(raw_adc('SIG',.508),'0.40893310546875',1).replace(raw_adc('EXC',5),'4.024',1).replace(',0.3,0.3\n',',0.3,0.3019255\n',1)
    assert p.read_text()!=before
    p.write_text(before)
    run['artifacts']['loom']['sha256']=digest(p)
    run['measured_bounds']['ratio_error']=.000711
    cli(True,'MANUAL REVIEW REQUIRED')
    print('PASS instantaneous 0.3 accepted')
    p.write_text(before.replace(',0.3,0.3019255\n',',0.4,0.3019255\n',1))
    assert p.read_text()!=before
    run['artifacts']['loom']['sha256']=digest(p)
    run['measured_bounds']['installed_error_psi']=.5
    cli(False,'indication or residual')
    print('FAIL actual 0.4 rejected despite 0.5 installed error within 1 psi.')
""")
    subprocess.run([sys.executable,pr],cwd=dest,check=True)
