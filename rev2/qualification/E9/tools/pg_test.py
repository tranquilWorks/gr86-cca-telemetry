"""Supply checks/native.xml from the reviewed 4add210 as argv[1]."""
import contextlib,io,json,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[3]/'reviews/B3-E9/4add210/validation'))
from check_pg import check
base=Path(sys.argv[1])
xml,ipc,report=[Path('checks')/n for n in ('native.xml','test.d356','ipc.json')]
check(base,xml,ipc,report)
with tempfile.TemporaryDirectory() as d:
    tmp=Path(d)/'control'
    for label in ('unchanged','U152','stale IPC','nets','unprobed_conductive_groups','opens','test_sha256'):
        a,b,c=xml,ipc,report
        if label=='unchanged': a=base
        elif label=='U152':
            from xml.etree import ElementTree as et
            t=et.parse(xml)
            node=t.find("./nets/net/node[@ref='U152'][@pin='7']")
            t.find("./nets/net[@name='3V3_ENABLE']").remove(node)
            t.find("./nets/net[@name='GND']").append(node)
            t.write(tmp)
            a=tmp
        elif label=='stale IPC':
            import hashlib
            tmp.write_text(''.join(r.replace('GND','BAD') if 'U153  -7' in r else r for r in ipc.read_text().splitlines(True)))
            assert tmp.read_bytes()!=ipc.read_bytes()
            b=tmp
        else:
            obj=json.loads(report.read_text())
            obj[label]={'nets':279,'opens':{'GND':1},'test_sha256':'invalid'}.get(label,1)
            tmp.write_text(json.dumps(obj))
            c=tmp
        try: check(base,a,b,c)
        except ValueError as e: print('PASS rejected',label,str(e)[:110])
        else: raise AssertionError(label)
