"""Non-mutating issue-256 U152 detector comparison, optional switched replay."""
import sys,os
sys.dont_write_bytecode=True
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','SD_JOBS'):
    os.environ[key]='1'
import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from importlib.util import spec_from_file_location,module_from_spec
import xml.etree.ElementTree as ET
import run,split,por_trial as refine,veto,balance,edges,map_cases
from run import HERE,PREV,require,read,sha,write
ref=spec_from_file_location('prior_reverse',PREV/'verify.py')
reverse=module_from_spec(ref)
ref.loader.exec_module(reverse)

# Reduce with the same explicit leg KCL and meter guards as the parent study.
ARMS=[('direct',run),('split',split),('short',refine),('mr',veto),('budget',balance)]
INDEX=['prebias','choices','alternate','prebias-tap']
PRIVATE=['near','loads','threshold','time','diff','residual','lag','por','overview']
FILES=['balance.py','veto.py','run.py','split.py','por_trial.py','edges.py','circuit.py','README.md','verify.py',
       '../reverse/inputs-outputs.sha256','../../checks/native.xml']
TABLES=[s+'-HOLD.csv' for s in PRIVATE]+[a+'-'+s+'-HOLD.csv' for a,_ in ARMS for s in INDEX]
SEAL='inputs-outputs.sha256'

def issued():
    reverse.pins()
    root=ET.parse(HERE/'../../checks/native.xml')
    parts={row.attrib['ref']:row.find("fields/field[@name='MPN']").text
        for row in root.findall('.//components/comp') if row.find("fields/field[@name='MPN']")is not None}
    for p,x in {
      'R185':'RNCF0603TKW10K0','R156':'RNCF0603TKW2K00','R1111':'CRCW0805120RFKEA',
      'R822':'CRCW0603150RFKEAHP','R808':'TNPW060353K6BEEA','R811':'TNPW06034K53BEEA',
      'R830':'TNPW060319K6BEEA','R523':'RNCF0805TKW16K0','R155':'RNCF0805TKY12K7',
      'R134':'TNPU06032K87AZEN00','R125':'TNPU120619K1BZEN00','R814':'RN73H1JTTD3322A05',
      'R515':'CRCW0603100RFKEA','R1206':'TNPW0603100KBEEA','R826':'TNPW060333K2BEEA',
      'C132':'C0603C152F5GACAUTO','C135':'GCM1885C2A151FA16D',
      'C1414':'GCM188R71H104KA57D','C810':'GCM1885C2A471FA16D'}.items():
        require(parts.get(p)==x,'reference component '+p)
    old=read(PREV/'monitor-prebias-HOLD.csv')[81]
    require(abs(float(old['rejoin_initial_delta_V'])-.199288275)<1e-8
            and float(old['assert_us'])>float(old['first_rejoin'])
            and float(old['all128_A'])>2.9,'baseline rejoin')

def arm_table(dest,key,arm,root,n):
    tmp=dest/(key+'-tmp')
    tmp.mkdir()
    # In the quick mode use only our own first-party solver output rows.
    # All deck bytes and summary rows are regenerated in either mode.
    orig=map_cases.HERE
    try:
        if root is None:
            (tmp/'monitor-prebias-HOLD.csv').write_bytes((HERE/(key+'-prebias-HOLD.csv')).read_bytes())
            map_cases.HERE=tmp
        raw,signed,pads=map_cases.stagecheck(tmp,n,root,arm=arm)
    finally:
        map_cases.HERE=orig
    for t in INDEX:
        (tmp/('monitor-'+t+'-HOLD.csv')).replace(dest/(key+'-'+t+'-HOLD.csv'))
    require(len(raw)==len(signed)==len(list(arm.jobs())) and len(pads)==12*len(raw),key+' reconciliation')
    return raw,signed

def group(key,raw,signed):
    summary=[]
    for name,pick in (
        ('all',lambda r:True),('standing',lambda r:r['ref']==72 and r['od']<.09999),
        ('primary',lambda r:r['ref']==72 and r['label'] in ('fast','slow','split','tight')),
        ('upper',lambda r:r['ref']==35),('solo',lambda r:r['ref']==83),
        ('tenth',lambda r:r['od']>=.09999)):
        rows=[r for r in signed if pick(r)]
        if not rows:continue
        def bound(select,k):return select(rows,key=lambda r:r[k])
        worst=lambda k:bound(max,k)[k]
        least=lambda k:bound(min,k)[k]
        d=dict(arm=key,subset=name,rows=len(rows),
            positive_prebias=sum(r['restart_during_prebias']for r in rows),
            miss930=sum(r['current_miss']for r in rows),miss2738=sum(r['low_side']for r in rows),
            prebias_mV=worst('prebias_V')*1e3,prebias_row=bound(max,'prebias_V')['index'],
            min_R128_spare_mA=least('shunt_spare_mA'),min_R128_row=bound(min,'shunt_spare_mA')['index'],
            min_Y_V=least('Y_min_V'),max_rev_uC=worst('total_reverse_uC'),
            rev_row=bound(max,'total_reverse_uC')['index'],max_first42_reverse_A=max(float(raw[r['index']]['max_rev_A']) for r in rows),
            peak_reverse128_A=worst('negative_shunt_A'),
            max_shutdown3V3_mV=worst('logic_4ms_mV'),shortest_PWM_RUN_us=least('PWM_to_RUN_us'),
            max_EN_off_after_RUN_us=max((r['first_EN_us']for r in rows if r['first_EN_us']!=''),default=''),
            min_1V7_to_BIAS_us=min((float(raw[r['index']][k])for r in rows for k in ('cold_BIAS_us','warm_BIAS_us')
                    if k in raw[r['index']] and float(raw[r['index']][k])>=0),default=''))
        summary.append(d)
    return summary

def reduce(dest,roots):
    counts=edges.screen(dest)
    require(counts==(360,198,504,3600,720,384,288),'endpoint matrix')
    counts=counts+(len(veto.static(dest)),)
    panel=[]
    for key,arm in ARMS:
        raw,signed=arm_table(dest,key,arm,*roots[key])
        panel.extend(group(key,raw,signed))
    write(dest/'overview-HOLD.csv',panel)
    require(panel[0]['positive_prebias'] and panel[0]['miss930'],'direct control lost')
    require(any(r['subset']=='primary' and not r['positive_prebias']for r in panel),'primary chronology')
    return counts

def replay(folder,n):
    roots={}
    for key,arm in ARMS:
        dest=folder/key
        jobs=[(dest,i,n)for i in range(n)]
        if n==1:arm.worker(jobs[0])
        else:
            with ProcessPoolExecutor(max_workers=n) as pool:list(pool.map(arm.worker,jobs))
        roots[key]=(dest,n)
    return roots

def main():
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('--deep',action='store_true')
    args.add_argument('--jobs',type=int,choices=(1,2),default=1)
    opt=args.parse_args()
    issued()
    reverse.check(HERE/SEAL,set(FILES+TABLES))
    with TemporaryDirectory(prefix='rejoin-') as new:
        work=Path(new)
        roots=(replay(work,opt.jobs)if opt.deep else {k:(None,1)for k,m in ARMS})
        counts=reduce(work,roots)
        for k in TABLES: require(sha(work/k)==sha(HERE/k),k)
    issued()
    reverse.check(HERE/SEAL,set(FILES+TABLES))
    print('U152 unissued detector replay', 'switched'if opt.deep else 'quick',
          len(TABLES),'tables',sum(counts),'static rows',sum(len(list(m.jobs()))for k,m in ARMS),
          'coupled cases, adverse controls retained, engineering HOLD')

if __name__=='__main__':main()

