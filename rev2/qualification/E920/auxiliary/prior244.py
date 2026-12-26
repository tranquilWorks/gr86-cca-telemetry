"""Verify pre-filter, first-filter and 244 routing evidence as data only."""
import csv
from hashlib import sha256
import io
import tarfile
from report import HERE,require

BUNDLE='175e7095de5fea2b39d8168f8c987441a5dfc74308213131e38f1ae08a0b9cc0'
INDEX='b0ff82ee675560a7939604f36207a2d65f35c27b3d28de8bd85e243db29ac564'
BOARDS={
 '244':'e8e744f9237f4aa33a5a1b9e3cc3da2feee6395c65a9e1b15fe5468da28c9031',
 '248':'ee9e04888d91e23705311e40bf9bc87fa79ad35059d2770ac87c46db1c9bcc25',
 '247':'3791dac31d1d4420c8cfcca80146e8789f9f4c1de8707be12b1d671eccfec50f'}


def read_csv(body):
    return list(csv.DictReader(io.StringIO(body.decode())))


def verify():
    signed=(HERE/'prior244-HOLD.csv').read_bytes()
    bundle=(HERE/'prior244.tar.xz').read_bytes()
    require(sha256(signed).hexdigest()==INDEX and sha256(bundle).hexdigest()==BUNDLE,
            '244-248 archived witness')
    items=read_csv(signed)
    manifest={r["item"]:r for r in items}
    names={r["path"] for r in items}
    require(len(manifest)==len(items) and all(n in manifest for n in names),
            'control coverage')
    data={}
    with tarfile.open(fileobj=io.BytesIO(bundle),mode="r:xz") as source:
        for entry in source:
            path=entry.name
            bits=path.split('/')
            require(entry.isreg() and path in names and path not in data and len(bits)==3 and
                bits[0] in ('244','247','247-study','248') and bits[1] in ('auxiliary','interlock') and
                bits[2].endswith('-HOLD.csv') and entry.mode==0o644 and
                entry.mtime==entry.uid==entry.gid==0,'244 data entry')
            data[path]=source.extractfile(entry).read()
    require(set(data)==names,'archived trial payload')
    for r in items:
        text=data[r['path']]
        require((len(text),sha256(text).hexdigest())==(int(r['bytes']),r['sha256']),r['item'])
    def item(name):
        return read_csv(data[manifest[name]['path']])
    for rev,board in BOARDS.items():
        checks=['extracted']
        if rev=='244':
            checks+=['stage-'+k for k in ('step','launch','extended','tracking','tracking-extended')]
        for name in checks:
            trials=item(rev+'/auxiliary/'+name+'-HOLD.csv')
            require(trials[0]['sha256']==board,'historical board reference')
            for r in trials:
                if r['kind']=='result':
                    key=rev+'/'+r['item'].split('E920/',1)[1]
                    require(manifest[key]['sha256']==r['sha256'],'checkpoint '+key)
    count=sum(int(q['count']) for q in item('244/auxiliary/RUN-buffer-HOLD.csv'))
    require(count==13312 and '247-study/auxiliary/RUN-filter-HOLD.csv' in manifest and
            '247/auxiliary/RUN-filter-returns-HOLD.csv' in manifest and
            '248/auxiliary/RUN-filter-returns-HOLD.csv' in manifest and
            sum(int(q['count']) for q in item('248/auxiliary/RUN-filter-HOLD.csv'))==12288,'RUN controls')
    print('Archived 244, 247 and 248 model results checked',len(items),'entries',len(names),'distinct')


if __name__=='__main__':
    verify()
