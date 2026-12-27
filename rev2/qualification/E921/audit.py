"""E9.21 replay for the review kit. No station, account or hardware access."""
import csv
from io import StringIO
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

if not __debug__:
    raise SystemExit('Run with assertions enabled')
E = Path(__file__).resolve().parent
ROOT = E.parents[2]
KIT = ROOT/'rev2/reviews/B3-E9/1eaaa67'
B = E.parent/'E920'
WORK = Path(os.environ['GR86_WORK']).resolve()
THREADS = int(os.environ['GR86_THREADS'])
gate = os.environ['GR86_GATE']
py = sys.executable
cam = os.environ['CAM']
assert E == Path.cwd() and THREADS > 0 and WORK.is_dir() and not WORK.is_relative_to(ROOT)
os.environ.update(TMPDIR=str(WORK), PYTHONDONTWRITEBYTECODE='1', OPENBLAS_NUM_THREADS='1',
                  MKL_NUM_THREADS='1', OMP_NUM_THREADS='1', NUMEXPR_NUM_THREADS='1')


def run(*args, cwd=E, **env):
    print('>', *args, flush=True)
    log = subprocess.run(args, cwd=cwd, env={**os.environ, **env}, text=True,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    print(log.stdout, end='', flush=True)
    log.check_returncode()
    return log.stdout


def check(script, *args, engine=py, **options):
    return run(engine, '-B', script, *args, **options)


def table(path):
    with open(path, newline='') as f:
        return list(csv.DictReader(f))


def data(key):
    return table(key+'-HOLD.csv')


def low(rows, column):
    return min(float(r[column]) for r in rows if r[column])


def single(rows, **kw):
    row, = [r for r in rows if all(r[k] == v for k, v in kw.items())]
    return row


def report(status, finding, action, cases, adverse, challenge, margin, unit, *paths):
    evidence = {p: sha256(Path(p).read_bytes()).hexdigest() for p in paths}
    doc = dict(gate=gate, head=os.environ['GR86_HEAD'], status=status, finding=finding, next=action,
               cases=cases, adverse=adverse, challenge=challenge, margin=margin, unit=unit, evidence=evidence)
    with open(os.environ['GR86_RECEIPT'], 'x') as f:
        json.dump(doc, f, indent=2, allow_nan=False)
        f.write('\n')


def extract():
    tool = ROOT/'rev2/reviews/ASC-R2D-B3-E6-engineering/tools/extract.py'
    text = tool.read_text().replace('k.In2_Cu,k.B_Cu','k.In2_Cu,k.In3_Cu,k.In4_Cu,k.B_Cu')
    shutil.copytree('cad', WORK/'cad')
    (WORK/'evidence').mkdir()
    (WORK/'extract.py').write_text(text)
    check('extract.py', engine=os.environ['PY'], cwd=WORK)
    result = WORK/'evidence/board.json'
    assert sha256(result.read_bytes()).hexdigest() == json.loads(
        Path('checks/plated-HOLD.json').read_text())['native_extract_sha256']
    return result


if gate == 'requirements':
    check('audit/sheets.py', PYTHONPATH=os.environ.get('GR86_PDF',os.getenv('PYTHONPATH','')))
    r = data('audit/sheets')
    pending = table('bench/first-article/record.csv')
    assert len(pending) == 16 and not any(x['result'] == 'PASS' for x in pending)
    report('BLOCKED', f'{sum(int(x["ref_count"]) for x in r)} symbols indexed, {len(pending)} physical dispositions unproved',
           'Resolve the sheet-specific holds and perform authorized first article checks',
           len(r), sum(int(x['printed_sheet']) != int(x['pdf_page']) for x in r),
           'Read references by printed number, including nested sheets', -len(pending), 'unproved dispositions',
           'audit/sheets-HOLD.csv','checks/E921-HOLD.pdf','checks/placement-HOLD.pdf','interfaces/H2-HOLD.pdf',
           'bench/first-article/record.csv')

elif gate == 'market':
    for p in ['ledger','intake','rfq']:
        check(f'factory/{p}.py')
    check('factory/catalogue.py', *(['--pages',os.environ['JLC_PAGES']] if 'JLC_PAGES' in os.environ else []))
    prior = table('factory/public-20261226-HOLD.csv')
    latest = Path('sourcing/recheck-HOLD.csv')
    refresh = table(latest)
    assert len(refresh) == len(prior) == len({r['code'] for r in prior})
    for a, b in zip(prior,refresh):
        assert a.keys() == b.keys() and all(a[k] == b[k] for k in a if k not in ('page_sha256','canPresaleNumber'))
    if 'JLC_REFRESH' in os.environ:
        sys.path.insert(0, str(E/'factory'))
        import catalogue
        assert catalogue.capture(table('factory/lots-HOLD.csv'), Path(os.environ['JLC_REFRESH'])) == latest.read_bytes()
    # Only balances moved on the second read. The kit adds HISTORICAL
    # to every older capture at the UTC day boundary. Require exactly the
    # expected count as well as every original issue, for both rereads.
    def same_public(observed, fixed, path):
        assert observed['input_sha256']['public']==sha256(path.read_bytes()).hexdigest()
        for k in ('lines','unquoted','net_each','public_zero_hint','public_dates','public_estimates'):
            assert observed[k]==fixed[k], k
        flags=fixed['public_issues'].copy()
        assert fixed['as_of_UTC']<=observed['as_of_UTC'] and 'HISTORICAL' not in flags
        n=sum(x['observed_UTC']<observed['as_of_UTC'] for x in table(path))
        if n:
            flags['HISTORICAL']=n
        assert observed['public_issues']==flags
    check(KIT/'tools/sourcing.py','--factory',E/'factory','--intake',E/'factory/intake-20261226-HOLD.csv',
          '--public', latest.resolve(),'--out',WORK/'quote',cwd=ROOT)
    m = json.loads((WORK/'quote/results/summary.json').read_bytes())
    baseline = json.loads(Path('sourcing/public-HOLD.json').read_bytes())
    same_public(m,baseline,latest)
    check('order/pilot.py')
    check('order/shortage.py')
    check('order/history.py')
    check('order/inquiry.py')
    check('order/test_pilot.py')
    recent=Path('order/public-20261227-0410.csv')
    if 'JLC_ORDER_PAGES' in os.environ:
        sys.path.insert(0, str(E/'factory'))
        import catalogue
        pages=Path(os.environ['JLC_ORDER_PAGES'])
        # The original catalogue reader stamps its December 26 baseline on
        # every row. Re-extract the new pages with the kit's dated reader.
        # Bind the day to the original live receipts, never to replay time.
        receipt=table(pages/'coverage.csv')
        assert len(receipt)==217 and {r['observed'] for r in receipt}=={'2026-12-27'}
        assert all(r['state']=='PUBLIC_ONLY' and not r['reason'] for r in receipt)
        check(KIT/'tools/jlc_refresh.py','--pages',pages,'--observed','2026-12-27',
              '--intake',E/'factory/intake-20261226-HOLD.csv','--out',WORK/'recapture',cwd=ROOT)
        assert (WORK/'recapture/coverage.csv').read_bytes()==(pages/'coverage.csv').read_bytes()
        assert (WORK/'recapture/public.csv').read_bytes()==(pages/'public.csv').read_bytes()==recent.read_bytes()
        raw=catalogue.capture(table('factory/lots-HOLD.csv'),pages)
        for old,new in zip(csv.DictReader(StringIO(raw.decode())),table(recent),strict=True):
            assert old.pop('observed_UTC')==catalogue.OBSERVED=='2026-12-26'
            assert new.pop('observed_UTC')=='2026-12-27'
            assert old==new
    current=json.loads(Path('order/estimate-HOLD.json').read_bytes())
    check(KIT/'tools/sourcing.py','--factory',E/'factory','--intake',E/'factory/intake-20261226-HOLD.csv',
          '--public', recent.resolve(),'--out',WORK/'single-start',cwd=ROOT)
    dated=json.loads((WORK/'single-start/results/summary.json').read_bytes())
    same_public(dated,current,recent)
    assert current['input_sha256']['public']==sha256(recent.read_bytes()).hexdigest()
    assert current['lines']==m['lines'] and current['net_each']==m['net_each']
    assert not any(r['actual_quote'] for r in data('order/exceptions'))
    n=current['unquoted']
    short=current['public_issues']['HINT_SHORT_POOL']
    report('BLOCKED', f'{n} unquoted MPNs, {current["public_zero_hint"]} zero counters, {short} below pooled quantities on {current["as_of_UTC"]}',
           'Obtain matched order, inventory, Global and machine eligibility exports with receipt files',
           m['lines'], n, 'Rejoin public identities against both 25-board starts and check duplicate allocations',
           -n, 'unquoted MPNs', 'factory/public-20261226-HOLD.csv','factory/routes-HOLD.csv','factory/lots-HOLD.csv',
           'sourcing/public-HOLD.json','sourcing/priorities-HOLD.csv','sourcing/recheck-HOLD.csv',
           'order/balances-20261227-HOLD.csv','order/history-HOLD.csv',
           str(recent),'order/inquiry-HOLD.csv','order/keys-HOLD.csv','order/exceptions-HOLD.csv','order/coverage-HOLD.csv',
           'order/triage-HOLD.csv','order/estimate-HOLD.json')

elif gate == 'cost':
    check('experiments/cost/study.py', cwd=B, engine=cam)
    check('sourcing/selection.py')
    check('sourcing/economics.py')
    check('sourcing/options.py')
    r = data('sourcing/scenarios')
    p = single(r,scenario='pooled')
    assert not any(x['actual_each'] for x in r)
    check('order/proof.py')
    check('order/budget.py')
    check('order/break_even.py')
    scenarios=data('order/cost')
    pooled=single(scenarios,plan='pooled',component_basis='preorder',fee_basis='leadless')
    pilot=single(scenarios,plan='pilot2',component_basis='trial',fee_basis='leadless')
    trial=single(scenarios,plan='mix',component_basis='trial',fee_basis='leadless')
    assert not any(x['landed_USD'] for x in scenarios)
    report('BLOCKED', f'Pooled USD {float(pooled["subtotal_each_USD"]):.2f} each, direct-stock trial USD {float(trial["subtotal_each_USD"]):.2f} each or USD {float(pilot["subtotal_USD"]):.2f} for two, before exclusions',
           'Price two setups with loss, storage, test and freight before deciding the premium',
           len(r)+len(scenarios), sum(float(x['over_150']) > 0 for x in r)+sum(float(x['above150_each_USD'])>0 for x in scenarios),
           'Check all integer quantities through each final tier, both fitted resistor functions and pilot versus repeat costs',
           -float(trial['above150_each_USD']), 'conditional USD/board to 150',
           'sourcing/scenarios-HOLD.csv','sourcing/quantities-HOLD.csv','sourcing/delta-HOLD.csv','sourcing/limits-HOLD.csv',
           'sourcing/mix-HOLD.csv','sourcing/sensitivity-HOLD.csv','order/cost-HOLD.csv',
           'order/mix-HOLD.csv','order/pilot2-HOLD.csv','order/pilot5-HOLD.csv','order/lot25-HOLD.csv',
           'order/pooled-HOLD.csv','order/stored-HOLD.csv',
           'order/ESTIMATOR-20261227-HOLD.csv','order/cash-HOLD.csv',
           'order/indices-20261227.csv','order/break-even-HOLD.csv','sourcing/ten-sites-20261227.csv')

elif gate == 'sd_feed':
    check('power/card_current.py',engine=cam)
    check('power/bank.py')
    check('power/sense.py',engine=cam)
    check('power/ports.py',engine=cam)
    check('power/branch.py')
    experiments=('ac','release','cut','ports','window','tap','current','banks','delta')
    ac,release,cut,ports,window,tap,current,banks,delta=[data('power/branch-'+key) for key in experiments]
    assert len(ac)==60 and len(ports)==145 and len(window)==24 and len(cut)==40
    assert sum(int(x['samples'])for x in release)==2160
    assert sum(int(x['samples'])for x in cut)==311040
    assert all(float(x['window'])<0 for x in window)
    assert all(float(x['nominal_min_pF'])>float(x['nominal_max_pF']) for x in tap)
    assert not any(all(float(x[k])>0 for k in ('guard_uA','held_ns','race_ns'))
                   for x in current if x['event']=='divider')
    assert float(single(banks,corner='ratedTCC-0.85')['fractional_min_Q_equiv_uF'])>235
    assert single(ports,bank='control')['rejected']=='1'
    assert any(int(x['rejected']) for x in cut) and any(int(x['failstep'])for x in ac)
    assert sum(int(x['short'])>0 for x in delta)==2
    r = data('power/socket')
    fitted = [x for x in r if x['model']=='fitted']
    assert len(fitted) == 24
    miss = sum(float(x['headroom_mA']) < 0 for x in fitted)
    report('FAIL' if miss or low(fitted,'delivery_mV') < 0 else 'CONDITIONAL',
           f'{miss}/{len(fitted)} fitted release cases exceed 244 mA. Delivery spare {low(fitted,"delivery_mV"):.3f} mV',
           'Capture synchronized host unloads, socket current, differential and effective socket storage',
           len(r), miss, 'Separate processor releases and integrate charge. Challenge split feed, cutoff, warning timing and pricing',
           low(fitted,'headroom_mA'), 'mA', 'power/socket-HOLD.csv',
           *('power/branch-'+key+'-HOLD.csv' for key in experiments),'power/candidates-20261227.csv')

elif gate == 'sensor':
    pulses = WORK/'pulses'
    pulses.mkdir()
    for p in ('launch','shunt'):
        check(f'power/{p}.py',engine=cam,GR86_PULSES=str(pulses))
    check('power/prebias.py',engine=cam)
    check('oil_study/check.py','--full',cwd=B)
    r = data('power/launch')
    options = data('power/prebias')
    rejected = [x for x in options if x['status']=='HOLD' and
                (float(x['cycle_spare_mA'])<0 or float(x['sliding_spare_nC'])<0)]
    finished = [x for x in r if x['status']=='HOLD']
    slack = low(finished,'cycle_spare_mA')
    report('FAIL' if slack < 0 or low(finished,'sliding_spare_nC') < 0 else 'BLOCKED',
           f'{len(finished)} complete starts, {len(r)-len(finished)} incomplete or stalled. Sliding spare {low(finished,"sliding_spare_nC"):.3f} nC. Separate precharge misses {len(rejected)}',
           'Resolve the pin waveform, simultaneous output and thermal oil-ratio bounds on a fixture',
           len(r)+len(options), len(rejected)+sum(min(float(x['cycle_spare_mA']),float(x['sliding_spare_nC']))<0 for x in finished),
           'Subtract both signed bypass currents, check R128 and challenge precharge under light load',
           slack,'mA cycle fitted start', 'power/launch-HOLD.csv','power/prebias-HOLD.csv','power/shunt-HOLD.csv','interfaces/dual-HOLD.csv')

elif gate == 'input':
    check('power/inlet.py',engine=cam)
    check('power/limits.py')
    r = data('power/inlet-limits')
    peak = [min(float(x[k]) for k in ('main_individual_spare_mA','display_individual_spare_mA','aggregate_spare_mA')) for x in r]
    report('FAIL' if min(peak) < 0 else 'CONDITIONAL',
           f'Worst aggregate spare {low(r,"aggregate_spare_mA"):.3f} mA. Individual branch also limiting',
           'Capture the installed two-return harness, vehicle and powered BOX refill currents over repeated excursions',
           len(r),sum(x<0 for x in peak),'Sum simultaneous currents before peaks and integrate RMS with repeated events',
           min(peak),'mA limiting peak','power/inlet-HOLD.csv','power/inlet-limits-HOLD.csv')

elif gate == 'reverse':
    for p in ('exchange','barrier','admission'):
        check(f'power/{p}.py')
    r = data('power/reverse-history')
    count = sum(float(x['Y_spare_mV']) < 0 for x in r)
    report('FAIL' if count else 'BLOCKED', f'{count} Y floor misses. Missing BIAS and reverse SOA evidence',
           'Get signed enabled, turn-off and rejoin limits, then capture local losses at both rails',
           len(r), count, 'Reconcile distributed bank charge versus the ideal isolation and restart counterexamples',
           low(r,'Y_guard35_mV'),'mV guarded Y','power/reverse-history-HOLD.csv','power/transfer-HOLD.csv',
           'power/barrier-HOLD.csv','power/retry-HOLD.csv','power/admission-HOLD.csv',
           'power/redrive-HOLD.csv','power/reverse-parts-20261227.csv')

elif gate == 'clock':
    check('power/handover.py',engine=cam)
    r = data('power/handover')
    w = single(r,trial='fine')
    slack = float(w['socket_guard_mV'])
    report('FAIL' if slack < 0 else 'BLOCKED',
           f'{w["before_clamp"]} rises before clamp, {w["rises_1790"]} total. Last {float(w["last_ns"]):.3f} ns on refined witness',
           'Obtain the real receiver aperture and capture through clamp, busy, power loss and rejoin',
           len(r),sum(int(x['rises_1790']) > 0 for x in r),
           'Independent line delay, integration and hysteresis on the original opening edge',slack,
           'mV refined socket guard','power/handover-HOLD.csv')

elif gate == 'rails':
    check('power/rails.py')
    check('experiments/bias.py','--simulate',cwd=B,engine=cam)
    for p in ('prereg','reset_drive','compare'):
        check(f'design/{p}.py')
    check('design/threshold.py','--simulate')
    check('design/retrigger.py','--simulate',EN_JOBS=str(min(3,THREADS)))
    check('design/quiet.py','--simulate','--jobs',str(THREADS),engine=cam)
    r = data('power/rails')
    c = single(r,test='inclusive128_A',window='conditional')
    banks = [x for x in r if x['window']=='all temperatures']
    report('FAIL' if low(banks,'spare') < 0 else 'BLOCKED',
           f'R128 conditional +{float(c["spare"]):.3f} mA. Differential storage floors unproved, rapid retrigger unresolved',
           'Bound biased banks, actual startup charge, local loop margins and RUN history',
           int(c['n']),sum(int(x['miss']) for x in banks),
           'Separate integrated Q/V from local differential C and keep the 22 mOhm and forced-front controls',
           low(banks,'spare'),'uF limiting bank','power/rails-HOLD.csv','power/storage-limits-HOLD.csv',
           'checks/si/reset-edges-HOLD.json','checks/si/reset-retrigger-HOLD.json','checks/si/reset-envelope-HOLD.json')

elif gate == 'navigation':
    check('auxiliary/hold.py')
    check('system/desktop.py')
    r = data('auxiliary/retention')
    intended = [x for x in r if x['in_budget']=='1']
    report('CONDITIONAL' if low(intended,'reserve_mV') > 0 else 'FAIL',
           f'{len(intended)} in-budget retention controls. UTC, receiver, IMU and aged leakage remain unmeasured',
           'Verify PPS, inertial axes, cold and hot fix, backup and withdrawals on the actual assembly',
           len(intended), len(r)-len(intended),'Replay split and withdrawn GNSS groups and compare SPICE with leakage arithmetic',
           low(intended,'reserve_mV'),'mV','auxiliary/retention-HOLD.csv','system/desktop.py','system/trip-HOLD.csv')

elif gate == 'recorder':
    scripts = ('recovery read_faults dash_probe dropouts continuity retirement debounce parking phase '
               'priority publication receive withdrawal oil rollover card_trip').split()
    with ThreadPoolExecutor(max_workers=min(4,THREADS)) as pool:
        list(pool.map(lambda p:check(f'recorder/{p}.py'), scripts))
    r = data('recorder/read-faults')
    c = data('recorder/recovery')
    eio = [x for x in r if x['mode']=='eio']
    assert {x['operation'] for x in eio} == {x['operation'] for x in r if x['mode']=='ok'}
    violations = sum((x['state_before'], x['state_after_pg'], x['retries'], x['socket'], x['errno']) !=
                     ('7','7','0','0','5') for x in eio)
    report('FAIL' if violations else 'PASS',
           f'{len(c)} recovery and {len(r)} USB controls. {violations} terminal EIO escapes in host replay',
           'Retain media, interruption timing and file durability tests on real hardware',
           len(c),len(eio),'Inject EIO at every tested reader then issue PG before removal',
           -violations,'terminal faults missed','recorder/recovery-HOLD.csv','recorder/read-faults-HOLD.csv',
           'recorder/continuity-HOLD.csv','recorder/card-trip-HOLD.csv','recorder/withdrawal-HOLD.csv')

elif gate == 'display':
    run('bash','dash-link/check.sh')
    run('bash','display/test.sh')
    check('display/rate.py')
    check('display/expiry.py','--challenge')
    check('display/monitor.py')
    w = [r for r in data('display/route-rate') if r['case']=='service']
    m = data('dash-link/sim/monitor-cadence')
    timings = [r for r in data('display/monitor-phase') if int(r['rpm_offer_ms']) == 40]
    worst = max(int(x['max_oil_draw_age_ms']) for x in m if x['service']=='met')
    # 10 ms acquisition stress. Charge a loss just after the latest
    # callback too, and the same decision-to-optical budget as expiry.py.
    deadline = max(max(10+int(r['max_oil_draw_age_ms']),int(r['tail_ms'])) for r in m)
    margin = 250000-1000*deadline-140008
    misses = sum(r['service']!='met' or r['decision']!='within' or int(r['blank_decisions'])>0 for r in m)
    misses += sum(int(r['rpm_age_ms'])>100 or int(r['oil_age_ms'])>106 or
                  max(int(r[k]) for k in ('rpm20_ms','oil20_ms'))*1000+26008>1000000 for r in timings)
    rate = min(low(w,'oil_min'),low(w,'rpm_min'))
    report('FAIL' if misses or margin<0 or rate<20 else 'CONDITIONAL',
           f'{len(w)} wired and hybrid schedules at >= {rate:g}/s, Monitor oil can be {worst} ms old at draw',
           'Bound RaceChrono acquisition delay and verify cadence and expiry optically on all three routes',
           len(w)+len(m)+len(timings),misses,
           'Replay 24 ms alias, delayed phone writes, cut after receipt and a lost recorder transition',
           margin,'us to optical deadline, modeled after loss','dash-link/sim/monitor-cadence-HOLD.csv',
           'dash-link/sim/monitor-fast-HOLD.csv','display/monitor-phase-HOLD.csv',
           'dash-link/sim/monitor-cadence-incoming-HOLD.csv','dash-link/sim/monitor-cadence-alias-HOLD.csv',
           'display/route-rate-HOLD.csv','display/EXPIRY.md')

elif gate == 'interfaces':
    board = extract()
    run('bash','firmware-source/firmware/rev1/check.sh')
    for p in ('startup','directory','links'):
        check(f'interfaces/{p}.py')
    check('interfaces/contacts.py',board)
    check('interfaces/sheets.py',engine=cam)
    result = check('interfaces/limits.py',engine=cam)
    check('interfaces/returns.py',board,engine=cam)
    for probe in ('reference','reference_vendor','load5'):
        check(f'interfaces/{probe}.py',engine=cam)
    trials = data('interfaces/reference-cycles')
    assert sum(r['numerical']=='FAIL' for r in trials)==4
    usb = re.search(r'USB unsorted fresh low/high V ([0-9.]+) ([0-9.]+)', result)
    spare = min(float(usb[1])-4.40, 4.70-float(usb[2]))*1000
    oil = data('interfaces/dual')
    report('FAIL' if spare < 0 else 'CONDITIONAL',
           f'{len(data("interfaces/contacts"))} indexed lands, USB unscreened fresh spare {spare:.3f} mV',
           'Verify actual H2, oil drift, USB screening yield, silent CAN and live accessories',
           len(oil),sum(float(x['margin_ppm']) < 0 for x in oil),
           'Swap F1 returns, oppose sample extrema and restore every USB threshold sign',
           spare, 'mV USB','interfaces/dual-HOLD.csv','interfaces/four-ground-HOLD.csv',
           'interfaces/contacts-HOLD.csv','interfaces/H2-HOLD.pdf','interfaces/limits.py',
           'interfaces/reference.py','interfaces/reference_vendor.py','interfaces/load5.py',
           'interfaces/shunts-20261227.csv','power/candidates-20261227.csv',
           *(f'interfaces/reference-{k}-HOLD.csv' for k in
             ('coast','cost','cycles','dc','load','range','unplug')))

elif gate == 'inspection':
    check('inspection/verify.py')
    trace = Path('inspection/replay-HOLD.txt').read_text()
    section = trace.split('$ python3 -B tools/contradictions.py --cli\n')[1].split('exit=0')[0]
    negative = len(re.findall('^refused ',section,re.M))
    good = len(re.findall('^healthy ',section,re.M))
    sag = trace.split('$ python3 -B inspection/card_sag_trial.py\n')[1].split('exit=0')[0]
    survey = re.search(r'^PASS (\d+) U801 opening captures, (\d+) retained A08 files and (\d+) refusals\.',sag,re.M)
    assert good >= 3 and negative >= 13 and 'Warm PG supplement.' in trace
    assert survey and all(int(n) >= floor for n, floor in zip(survey.groups(),(216,42,68),strict=True))
    assert 'PASS pre-cut 50 mV with opposing errors, 72 mV CLI refusal and original 300 mV whole-event limit' in sag
    # Count the one healthy A08 CLI replay and its independently corrupted archive.
    good += 1
    negative += 1
    report('PASS', f'{good} healthy CLI controls, {negative} CLI refusals. {survey[1]} synthetic U801 captures',
           'Keep actual parent receipts, instruments and all physical dispositions blocked pending independent evidence',
           good,negative,'Alter supply, timing, pre-cut delivery and custody through isolated station entry points',
           0,'incorrect dispositions','inspection/replay-HOLD.txt','inspection/inspection-HOLD.sha256',
           'inspection/witness-HOLD.json','inspection/population-HOLD.csv','inspection/card_sag_trial.py')

elif gate == 'layout':
    check('design/expanded.py')
    run('bash','design/replay.sh')
    check('case/wall.py',extract(),engine=cam)
    r = data('case/wall')
    issued = json.loads(Path('checks/expanded-HOLD.json').read_bytes())
    assert issued['exercised'] and not issued['reported']
    report('BLOCKED', f'{len(issued["exercised"])} ignored rule classes clean, actual stack, enclosure and coupling unproved',
           'Obtain finished stack, lid and contact tolerances and re-evaluate SI, fit and temperatures',
           len(r), sum(float(x['spare_K'])<0 for x in r),
           'Compare both plotters to plated connectivity and include weak enclosure paths and pitch mutations',
           low(r,'spare_K'),'K across housing trials','checks/expanded-HOLD.json','checks/plated-HOLD.json',
           'checks/outer-HOLD.csv','checks/etch-HOLD.csv','case/wall-HOLD.csv','quote/readback-HOLD.json',
           'checks/mask-window-HOLD.csv','sourcing/ten-fit-HOLD.csv','sourcing/ten-split-HOLD.csv')

elif gate == 'factory':
    run('bash','access/replay.sh')
    check('factory/readback.py')
    check('quote/fill.py')
    check('quote/package.py','--out',WORK/'internal-HOLD','--archive',WORK/'internal-HOLD.zip')
    q = json.loads(Path('quote/readback-HOLD.json').read_bytes())
    delta = q['library_approved']-q['placements']
    report('BLOCKED', f'{q["nets"]} plotted nets, {q["apertures"]} cuts. {q["library_approved"]}/{q["placements"]} accepted machine zeros',
           'Obtain the return overlay, panel, via process, stack, thermal profiles, stake and C407 dispositions',
           q['placements'],q['paste_negatives']+q['part_table_negatives'],
           'Read drilled and paste films back against X2 landmarks and a separate parts table',
           delta,'placement approvals','quote/readback-HOLD.json','quote/HOLD.sha256','case/losses-HOLD.csv',
           'factory/landmarks-HOLD.csv','factory/process-HOLD.csv','quote/fill-HOLD.csv','quote/internal-HOLD.sha256')

elif gate == 'build':
    log = run('bash','images/replay.sh')
    r = data('images/rebuild-parity')
    mismatch = sum(len({x[k] for k in ('first_build_sha256','rebuild_sha256','issued_input_sha256')}) != 1 for x in r)
    negatives = int(re.search(r'and (\d+) negative cases',Path('images/build-check-HOLD.txt').read_text())[1])
    altered = [int(x) for x in re.findall(r'(\d+) altered steps rejected',log)]
    assert len(altered)==2 and altered[0]==altered[1]>0
    report('FAIL' if mismatch else 'PASS', f'{len(r)} rebuild comparisons, {mismatch} mismatches, {altered[0]} CAN route mutations rejected per build',
           'Retain full flash readback and reset checks for the first authorized unit',
           len(r), negatives+altered[0],'Build twice, change the logger build source path and parallelism and mutate linked CAN ordering',
           -mismatch,'different artifacts','images/rebuild-parity-HOLD.csv','images/build-check-HOLD.txt',
           'images/provisioning-HOLD.json','images/sender-HOLD.sha256')

elif gate == 'system':
    log = check('system/trip.py')
    r = data('system/trip')
    joined = single(r,scenario='joined')
    negative = int(re.search(r'PASS (\d+) adverse tests', log)[1])
    missing = sum(int(joined[k]) for k in ('offline','overflow','abandoned','unconfirmed')) - int(joined['warned'])
    assert missing == 0 and single(r,scenario='alone')['sha256'] == single(r,scenario='phone')['sha256']
    report('CONDITIONAL', f'{len(r)} host trips. {joined["warned"]} at-risk records reported. Physical F1 timing missing',
           'Exercise actual ignition, crank, oil, BLE, first sync and file recovery with a concurrent accessory load',
           len(r),negative,'Join PG loss, bus-off, controller fault, mount and byte-level recovery',
           -abs(missing),'warning count discrepancies','system/trip-HOLD.csv','system/recovery_test.py')

elif gate == 'challenge':
    tests = check('-m','unittest','discover','-s',KIT/'tools','-p','test_*.py',cwd=ROOT)
    assert re.search(r'^OK$', tests, re.M)
    cpu = check('experiments/overlap_draw.py',engine=cam,cwd=B)
    gpu = check('experiments/overlap_draw.py','--cuda',engine=os.environ['GR86_CUDA_PYTHON'],cwd=B)
    assert cpu == gpu
    # The public-stack comparison uses the same single device queue.
    check('design/stack.py')
    # Independently reconstruct the unselected native option and check both
    # sides of its failure boundaries. The selected board has its own full run.
    check('design/stock/review.py')
    cases = table(B/'experiments/paired-rearm/cases-HOLD.csv')
    total = sum(int(x['samples']) for x in cases)
    subset = int(re.search(r"'released', (\d+),",cpu)[1])
    assert 0 < subset < total
    # Cross-check the selected board with a separate reader of installed values and adverse cases.
    check('operator/product.py')
    report('PASS',f'CPU and CUDA summaries match for {total} events, {subset} within original screens',
           'Retain every overload and independent hardware limit',
           subset, total-subset, 'Recalculate coincident load classes on CPU and device and run product substitution controls',
           0,'CPU/CUDA classification summary differences','operator/product.py','parts.json','experiments/OVERLAP.md',
           'design/STACK.md','checks/si/stack-HOLD.csv','checks/si/stack-extrema-HOLD.csv',
           'checks/si/stock-dielectric-HOLD.csv','checks/si/stock-socket-HOLD.csv',
           'checks/si/stock-control-HOLD.json','checks/si/stock-films-HOLD.json')
else:
    raise ValueError(gate)
