"""Non-mutating quick receipt and optional solver replay for issue 256."""
import argparse,csv,hashlib,lzma,os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='1'
sys.dont_write_bytecode=True

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]

BUCK=('collapse comparison extracted inlet input_board input_check input_coupled input_edges '
      'input_ft input_gpsrc input_iso input_launch input_lineage input_network input_oil '
      'input_pair input_samples input_socket input_stroke input_sync input_tps input_watch '
      'installed loop physical probe protection rebuild recorder run_filter sensor_line '
      'terminal_ac vin_route y_route gps_loop').split()
ISSUED=('cad/GR86_Rev1.kicad_pcb checks/native.xml parts.json thermal/geometry-HOLD.csv '
        'thermal/artwork.py thermal/common.py design/foil.py buck/input_response.hpp '
        'buck/switched.cpp buck/stimuli.csv buck/sensor-line-matrix-HOLD.csv '
        'thermal/capacitor-HOLD.csv thermal/derating-HOLD.csv '
        'auxiliary/run-retention-HOLD.csv auxiliary/R415-split-HOLD.csv '
        'auxiliary/residual-demand-HOLD.csv interlock/trips-HOLD.csv '
        'interlock/logic-demand-HOLD.csv experiments/bias-HOLD.csv '
        'buck/pwm80-network-HOLD.csv').split()
ISSUED+=['firmware-source/firmware/rev1/cca_telemetry/src/recording/'+k
         for k in ('recorder.cpp','media_gate.h')]
ISSUED+=['buck/pwm'+w+'-'+key+'-HOLD.csv' for w in ('','80')
         for key in ('native','returns','terminals')]
ISSUED+=['buck/'+k+'.py' for k in BUCK]
OUT=[p+'-HOLD.csv' for p in ('witness','corners','slices','resistive','heating','AC','reserve',
                              'curve','profiles','ceramics')]+['events-HOLD.csv.xz']
LOCAL={'verify.py','simulate.py','branch.hpp','compare.py','assess.py','matrix.py',
       'caps.py','retention.py','debits.py','responses.py','README.md'}
FILES=LOCAL|set(OUT)|{'../../'+k for k in ISSUED}


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def require(ok,msg):
    if not ok:raise ValueError(msg)


def pins():
    lines=(HERE/'inputs-outputs.sha256').read_text().splitlines()
    table={}
    for line in lines:
        key,file=line.split('  ')
        require(len(key)==64 and file not in table,'malformed manifest')
        table[file]=key
    require(set(table)==FILES,'receipt list')
    for file,key in table.items():
        require(digest(HERE/file)==key,'changed input or result '+file)


def rows(name):
    with (HERE/(name+'-HOLD.csv')).open() as f:
        return list(csv.DictReader(f))


def linked():
    def source(path):
        with (ROOT/path).open() as f:return list(csv.DictReader(f))
    native,=source('thermal/geometry-HOLD.csv')
    require(native['pcb_sha256']==digest(ROOT/'cad/GR86_Rev1.kicad_pcb')==
            '6336da91507fb06dad61b83387dd0f436b414441b2adaa2e6e4bb6bb765d7328','issue')
    for w in ('','80'):
        record,=source('buck/pwm'+w+'-native-HOLD.csv')
        require(record['geometry']==native['filled_K9_copper_sha256'],'geometry')
    threshold,=[r for r in source('interlock/trips-HOLD.csv') if r['network']=='fitted'
           and r['age_ppm']==r['RNCF_ppm']=='2000' and r['logic_V']=='3.46' and r['opposed_mV']=='5']
    require(float(threshold['card_low_V'])==3.243570672,'card threshold')
    budget,=[r for r in source('interlock/logic-demand-HOLD.csv')
        if r['tag']=='125C' and r['model']=='coherent' and r['running']=='True'
        and r['tol']=='0.025' and r['SD_MHz']=='20.1' and r['CAN_MHz']=='4.02'
        and r['parasitic_pF']=='2' and r['GPS_EN_pF']=='50']
    require(22.<float(budget['enabled_spare_uA'])<23. and
            21.<float(budget['static_spare_uA'])<22. and
            float(budget['overlap_3mA_spare_uA'])<0.,'interlock loads')


def spot_checks():
    ac=rows('AC')
    require(len(ac)==324 and all(r['within']=='True' and float(r['PM_deg'])>=45.
            and int(r['closed_RHP'])==int(r['RHP_at_plus6dB'])==0
            and (not r['clockwise_dB'] or float(r['clockwise_dB'])>=6.)
            and float(r['fc_over_fsw'])<=.10 for r in ac),'frequency response')
    charts=rows('profiles')
    pre,=[r for r in charts if (r['R413_ohm'],r['prior_V'],r['gap_and_lag_us'])==('163.8','3.42','25')]
    require(len(charts)==150 and 3.08<float(pre['floor_at_1p5_V'])<3.081 and
        2.24<float(pre['nonlinear_uC'])<2.25<float(pre['debit_5p148_uC'])<
        float(pre['debit_7p332_uC'])<3.231,'recharge histories')
    hold=rows('reserve')
    require(len(hold)==5400 and all(float(r['max_delta_nV'])<1000. and
            float(r['Y_50_V'])>=float(r['Y_100_V'])>=float(r['Y_500_V'])>=float(r['Y4200_V'])
            for r in hold),'remaining voltage')
    require(any(r['within']=='False' for r in hold) and any(r['within']=='True' for r in hold),
            'unsupported or missing control')
    heat=rows('heating')
    require(len(heat)==1260 and any(float(r['room_105_K'])<0 for r in heat) and
            any(float(r['room_125_K'])>0 for r in heat),'thermal challenge')


def signatures():
    from compare import all_cases
    from simulate import build,seed
    checks=rows('witness')
    with TemporaryDirectory() as tmp:
        for (_,_,s),witness in zip(all_cases(),checks,strict=True):
            cpp,d,_=build(s,Path(tmp),False)
            require(dict(sweep=s.name,**seed(cpp,d))==witness,'input paths '+s.name)


def exercise():
    import assess
    from compare import all_cases
    from simulate import trials
    _,_,s=next(all_cases())
    with lzma.open(HERE/'events-HOLD.csv.xz','rt') as f:
        row=next(csv.DictReader(f))
    v=next(trials(s))
    first=assess.check_row(row,v,s)
    require(first['preselect'] and first['phase']<0.,'active overlap')
    for field in ('SD_uC','actual_hold_us','delivered_uC','idx','error_A','pre_ldo_V','old_A',
                  'peak_us','raw_A','span_us','lag_us'):
        changed=dict(row,**{field:'nan' if field=='peak_us' else '500000'})
        try:assess.check_row(changed,v,s)
        except ValueError:continue
        raise ValueError('missed alteration '+field)


def quick():
    from compare import readback
    from inlet import write
    import debits
    linked()
    spot_checks()
    exercise()
    moments=[]
    grouped=[]
    for result,roll in readback():
        moments.append(result)
        grouped+=roll
    with TemporaryDirectory() as tmp:
        for key,table in (('corners',moments),('slices',grouped),
                         ('resistive',list(debits.resistors(moments))),
                         ('heating',list(debits.hot(moments)))):
            k=key+'-HOLD.csv'
            write(Path(tmp)/k,table)
            require((Path(tmp)/k).read_bytes()==(HERE/k).read_bytes(),key+' reconstruction')
    signatures()
    print(len(moments),'directed inputs',sum(r['samples'] for r in moments),'branches',
          sum(r['current_miss'] for r in moments),'current failures retained. HOLD.',flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--deep',action='store_true',help='cold build and full replay in private temporary storage')
    p.add_argument('--jobs',type=int,choices=(1,2),default=1)
    args=p.parse_args()
    pins()
    quick()
    if args.deep:
        from compare import replay
        with TemporaryDirectory() as tmp:
            dest=Path(tmp)
            replay(dest,args.jobs)
            for name in OUT:
                require(digest(HERE/name)==digest(dest/name),'replay difference '+name)
        print('Independent switched, charge, loop and thermal reproduction matched. HOLD.')
    pins()


if __name__=='__main__':
    main()
