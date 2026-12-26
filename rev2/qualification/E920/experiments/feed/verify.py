"""Read-only R415 life, pulse and mounted board sensitivity checks."""
import argparse, csv, datetime, hashlib, math, sqlite3, sys
from pathlib import Path
from tempfile import TemporaryDirectory
sys.dont_write_bytecode=True
from borders import HERE,TRACE,TABLES,collect,require,write,run,read
import life
import heat

PRODUCTS={'terminals':life.footprints,'drift':life.limits,
          'parallel':life.pair,'average':heat.envelopes,'temperatures':heat.heat_table,
          'periods':heat.direct,'trains':heat.repeated,'finite':heat.finite,'proof':heat.energy_check}
PRE=['../rearm/inputs-outputs.sha256','../rebound/inputs-outputs.sha256',
     '../../parts.json','../../thermal/branch-HOLD.csv','../../thermal/branch-pulses-HOLD.csv',
     '../../thermal/spread-HOLD.csv','../../thermal/branch-ramp-HOLD.csv',
     '../rebound/resistive-HOLD.csv','../reservoir/resistors-HOLD.csv']
OUTPUTS=TABLES+[k+'-HOLD.csv' for k in PRODUCTS]+['pulses-HOLD.csv']
SEAL=PRE+['README.md','catalog.csv','verify.py','borders.py','heat.py','life.py',TRACE]+OUTPUTS

def sha(file):
    with file.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()

def check(receipt,expected=None):
    names=set()
    for line in receipt.read_text().splitlines():
        digest,f=line.split('  ')
        require(f not in names and sha(receipt.parent/f)==digest,'receipt '+str(receipt.parent/f))
        names.add(f)
    if expected:require(names==set(expected),'missing member')

def catalog(db=None):
    data=read(HERE/'catalog.csv')
    if db:
        require(db.is_file(),'snapshot missing')
        con=sqlite3.connect(db.resolve().as_uri()+'?immutable=1&mode=ro',uri=True)
    for (code,name),row in zip(life.anchored(),data,strict=True):
        require(row['mpn']==name and row['code']==f'C{code}' and row['listed']=='1' and
                row['url']=='https://jlcpcb.com/partdetail/C'+str(code),'unresolved catalog lead')
        if db:
            point=int(datetime.datetime.fromisoformat(row['snapshot_UTC']).timestamp())
            entry=con.execute('SELECT mfr,manufacturer,fetched_at,present,stock,price,library_type,package FROM jlc_components WHERE lcsc=?',
                              (code,)).fetchone()
            require(entry==(name,row['manufacturer_database'],point,1,int(row['stock_snapshot']),row['tiers'],
                          row['kind'],row['package']),'original inventory mismatch '+name)
    if db:con.close()

def identity():
    check(HERE/'inputs-outputs.sha256',SEAL)
    for name in PRE[:2]:check(HERE/name)

def build(dest,archive=None,workers=1):
    edge=collect(dest,archive,workers)
    data={key:list(fn()) for key,fn in PRODUCTS.items()}
    data['pulses']=list(heat.charts(edge))
    for key,records in data.items():
        write(dest/(key+'-HOLD.csv'),records)
    return edge,data

def case(rows,**kw):
    x,=(r for r in rows if all(r[k]==v for k,v in kw.items()))
    return x

def stress(edge,d):
    require(len(edge)==63 and sum(r['samples'] for r in edge)==7056,'coverage')
    def m(k,n,c=4.1745):
        return case(edge,name=f'edge_{k}_{n}',C409_uF=c)['margin_mA']
    require(sum(r['current_miss'] for r in edge)==1487 and all(r['rail_miss']==r['controller_miss']==0 for r in edge)
            and m('aged',362)<0.,'controller and aged checks')
    require(m('critical',316)>0. and m('critical',309)<0. and
            m('life',309)>4.5 and m('life',316,5.148)>3.1 and m('critical',362,5.148)<0.,
            'loss of overlap stress')
    e=case(d['drift'],kind='thin0805',K=125.,history='heat eight pulse',track_max_mOhm=36.,joints_max_mOhm=80.)
    require(math.isclose(e['path_min'],3.1694275) and 3.548<e['path_max']<3.549,'stack')
    require(case(d['drift'],kind='HP0805',K=125.,history='heat one',track_max_mOhm=36.,
            joints_max_mOhm=80.)['path_max']>3.70,'HP limitation')
    require(len(d['parallel'])==1944 and all(r['worst_if_open_ohm']>3.7 and
            r['path_if_one_short_max_ohm']<3. for r in d['parallel']),'parallel faults')
    q=d['pulses']
    require(all(r['thin_peak_screen'] and r['HP_peak_screen'] for r in q if r['source']!='initial')
           and sum(not r['thin_peak_screen'] for r in q if r['source']=='initial')>0,
           'keep abrupt controls')
    require(len(d['average'])==3750 and len(d['proof'])==192 and len(d['trains'])==6912,
            'duty studies')
    for kw in (dict(classification='power',direction=-1),dict(classification='HP',direction=1)):
        require(min(r['avg_room_mW'] for r in d['average'] if r['classification']==kw['classification']
              and r['mode']=='added stress' and r['R']==3.70 and r['T_ambient_C']==105.
              and float(r['recurrence_ms'])==12.)*kw['direction']>0.,'life duty pressure')
    require(any(r['Z_for_125_KW']<0 for r in d['temperatures']),'keep hot failures')
    t=case(d['temperatures'],profile='fitted',stack='7628B',model='strip',
           grid_mm='0.5',h='20',event='upper525')
    require(123.<t['e3_typical_film_C']<124 and t['e3_if_joint10_C']>125.,'solder pressure')
    require(any(r['power_margin_125_mW']<0 for r in d['trains']) and
            all(r['power_margin_125_mW']>0 for r in d['trains'] if r['period_us']>=1000.),
            'thermal duty pressure')
    print('21 profiles, 7056 switched events,',sum(r['current_miss']for r in edge),
          'current and',sum(r['rail_miss']for r in edge),
          'rail misses. Duty, life, temperature and sourcing comparisons on HOLD.',flush=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--deep',action='store_true')
    p.add_argument('--jobs',type=int,choices=(1,2),default=1)
    p.add_argument('--catalog',type=Path,help='optional existing dated list.db (read-only)')
    a=p.parse_args()
    identity()
    catalog(a.catalog)
    with TemporaryDirectory() as scratch:
        d=Path(scratch)
        base=d/'raw' if a.deep else None
        if a.deep:run(base,a.jobs)
        edge,data=build(d,base,a.jobs)
        stress(edge,data)
        for name in OUTPUTS+([TRACE] if a.deep else []):
            require(sha(d/name)==sha(HERE/name),'changed replay '+name)
    identity()

if __name__=='__main__':main()
