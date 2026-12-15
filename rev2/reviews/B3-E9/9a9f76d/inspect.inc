    # Exercise the real CLI in its disposable simulated fixture. Do not touch physical runs.
    def probe(case):
        (folder/'run.json').write_text(json.dumps(run))
        p=subprocess.run([sys.executable,str(Path(__file__).with_name('inspect_run.py')),str(folder)],capture_output=True,text=True)
        doc=json.loads(p.stdout)
        print(case,doc['status'],'automatic_release',doc['automatic_release'],'visible changes',doc.get('results',{}).get('display',{}).get('changes'))
        assert doc['status']=='MANUAL REVIEW REQUIRED' and not doc['automatic_release']
    def replace_file(k,text):
        path=folder/k
        path.write_text(text)
        run['artifacts'][k]['sha256']=digest(path)
    bulk=(folder/'reset_and_bulk').read_text()
    for sd,wr in [(115,191),(200,230)]:
        replace_file('reset_and_bulk',bulk.splitlines()[0]+'\n'+''.join(
            f'{i*1000},{int(i>=sd)},{int(i==wr)},3.3,.15,.2,.1,3.65\n' for i in range(851)))
        probe(f'SD enable {sd} ms / write {wr} ms')
    replace_file('reset_and_bulk',bulk)
    raw={k:(folder/k).read_text() for k in ('display_wire','presentation')}
    for k,offset in [('display_wire',10000),('presentation',30000)]:
        replace_file(k,'t_us,id,pressure,source_us\n'+''.join(f'{i*50000+offset},{i},{275790+i%2},{i*50000}\n' for i in range(1200)))
    assert {format(v/6894.757,'.1f') for v in (275790,275791)}=={'40.0'}
    probe('Two pressure codes in Pa, both render 40.0 psi')
    for k,txt in raw.items():replace_file(k,txt)
    replace_file('display_wire','t_us,id,pressure,source_us\n'+''.join(f'{i*50000+10000},{i},{i%100},{i//2*100000}\n' for i in range(1200)))
    run['measured_bounds']['presentation_latency_ms']=80
    probe('Only 600 unique source timestamps')
    run['measured_bounds']['presentation_latency_ms']=30
    replace_file('display_wire',raw['display_wire'])
    assert not (folder/'record.csv').exists()
    probe('Missing traveler')
    (folder/'record.csv').write_text(Path(__file__).with_name('record.csv').read_text().replace('BLOCKED','FAIL'))
    probe('Failed traveler')
    run['parent_run']=run['run_id']
    run['serial']='different'
    run['lot']='different'
    probe('Inconsistent identity and self-referencing retest')
    print('Example harness pressure bias in psi',((.9*4.822+.030)/4.911-.9)*150/.8)
