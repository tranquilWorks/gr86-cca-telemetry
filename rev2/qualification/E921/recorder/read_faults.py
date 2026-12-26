"""USB on a live system, pinned regression from review 1eaaa67. No physical access."""
import csv
import errno
import io
import subprocess
import sys
import tempfile
from pathlib import Path

import recovery as r

def trial(where):
    src = r.adapter.split("void observe(){")[0]
    key = ' return __real_fopen(path+8,mode);'
    assert src.count(key)==1
    src=src.replace(key, ' extern bool attempt(const char*);\n if(attempt("fopen"))return nullptr;\n'+key)
    key='bool openNow(){'
    assert src.count(key)==1
    src=src.replace(key,'static std::string operation, mode;\n'+key+'\n  if(mode=="reseat")return now()>=2650 && now()<3070;')
    src += Path(__file__).with_name("read_cases.cpp").read_text().replace('static std::string operation, mode;', '')
    ops="fopen fseek fread fclose opendir readdir closedir".split()
    r.build(where,src,extra_wrap=ops[1:]+['ferror'])
    out=io.StringIO()
    writer=csv.writer(out,lineterminator='\n')
    writer.writerow("operation mode reply bytes state_before state_after_pg state_after_removal media_errors errno retries session socket".split())
    cases=[(op,mode) for op in ops for mode in ('ok','cut','eio','reseat','timeout','again')]
    cases+= [('fopen','missing'),('fopen','refuse'),('fread','eof'),('readdir','empty'),
             ('fread','upgrade'),('readdir','upgrade')]
    for op,mode in cases:
        wd=where/(op+'-'+mode)
        wd.mkdir()
        prior=wd/'AABBCCDD.GR1'
        prior.write_bytes(b'previous session')
        rows=subprocess.check_output([where/'worker',op,mode],cwd=wd,text=True,timeout=8)
        assert prior.read_bytes()==b'previous session'
        reply,=[list(map(int,v[1:])) for v in csv.reader(rows.splitlines()) if v[0]=='USB']
        before,after,last=[list(map(int,v[1:])) for v in csv.reader(rows.splitlines()) if v[0]=='STATUS']
        val=(op,mode,reply,before,after,last)
        assert reply[2]==int(mode!='refuse'), val
        code=2 if mode in ('eof','empty') or (op=='closedir' and mode=='ok') else 0 if mode=='ok' else 1
        assert reply[:2]==[code,40 if code==0 and 'dir' not in op else 24],val
        hard=mode in ('eio','reseat','upgrade')
        transient=mode in ('timeout','again')
        if hard:
            assert before[1:]==after[1:]==[7,3,1,errno.EIO,0,0,0],val
            if mode=='reseat':
                assert last[1:]==[2,1,1,errno.EIO,2,1,0],val
            else:
                assert last[1:]==after[1:],val
        elif transient:
            error=errno.EAGAIN if mode=='again' else errno.ETIMEDOUT
            assert before[3:]==[1,error,0,0,1] and last[1:]==[2,1,1,error,2,1,1],val
        else:
            if mode!='cut':
                assert before[1:]==[2,1,0,0,1,1,0],val
            assert last[1:]==[2,1,0,0,2,1,0],val
        writer.writerow([op,mode,*reply[:2],before[1],after[1],last[1],*last[3:5],last[7],*last[5:7]])
    return out.getvalue()

if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in ([],['--write'])
    path=Path(__file__).with_name('read-faults-HOLD.csv')
    with tempfile.TemporaryDirectory() as tmp:
        result=trial(Path(tmp))
    if sys.argv[1:]:
        path.write_text(result)
    assert path.read_text()==result
    print('USB read-side media and removal controls',len(result.splitlines())-1)
