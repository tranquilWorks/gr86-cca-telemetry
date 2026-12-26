"""Trade independent timing, charge and held-level bounds without hardware credits."""
import csv
from itertools import product
from math import isclose
from circuits import HERE, ROOT, rx


def table(name):
    with (ROOT/'interlock'/(name+'-HOLD.csv')).open() as stream:
        return list(csv.DictReader(stream))


def budgets():
    # Match the eligibility and cap on credit in interlock/clock_route.py.
    loads = table('clock-charge')
    credit = min(float(r['net_saved_pF']) for r in loads
                 if float(r['paired_fringe']) >= .8 and float(r['paired_via_pF']) >= .2
                 and float(r['extra_pF']) <= .13)
    assert isclose(credit, 1.449332117)
    choices = table('monitor-combined')
    assert len(choices) == 630
    # Retain the forced sub-ground history separately from a nonnegative RUN_DIV.
    for tcr, span, floor in product((5, 10), (80, 125), (-.30, 0.)):
        if tcr == 5 and span == 80:
            continue
        cases = [r for r in choices if float(r['koa_ppm_K']) == tcr
                 and float(r['span_K']) == span and float(r['divider_V']) >= floor
                 and float(r['R831_drift']) <= .05]
        run, veto = (min(float(q[k]) for q in cases) for k in ('run_uA','veto_uA'))
        for MHz, pads in product((.3216, 10.05, 20.1), (0., .32)):
            shortage = max(0., 1.25 - (credit - pads))
            # The reduction in savings appears only while clocking.
            debit = 3.49 * MHz * shortage
            yield dict(tcr_ppm_K=tcr, span_K=span, min_RUN_DIV_V=floor,
                       upper_MHz=MHz, added_pad_pF=pads, routed_saving_pF=credit,
                       counted_pF=1.25, lost_credit_pF=shortage,
                       debit_uA=debit, gross_pads_uA=3.49*MHz*pads,
                       original_20M10_spare_uA=run, remaining_uA=run-debit,
                       above20_uA=run-debit-20., veto_spare_uA=veto,
                       max_extra_pF=credit-1.25+(run-20.)/(3.49*MHz),
                       status='HOLD')


def gate():
    # Compare the card-powered AND branch with the rail the TS3USB221A
    # uses now. Optimistically release its full 50 uA and assume zero
    # short-circuit, internal switching and quiescent current in the AND.
    row, = (r for r in table('clock-bleed') if
            [float(r[k]) for k in ('ohm','U806_uA','injection_uA',
            'installed_fraction','delay_ms')] == [1050., 50., 13., .0125, 140.])
    rail = 3.46
    bleed = rail*1.e6/(1050.*.9875)
    old = 3550. - bleed - rail*1.e6/(40200.*.989875+10000.*.99765-.19)
    actual = 3550. - bleed - rail*1.e6/(40700.*.99375+10000.*.99765-.35)
    assert isclose(old, 143.5292404) and isclose(actual, float(row['spare_uA']))
    for MHz, load, duty in product((.3216,10.05,20.1), (2.,5.,10.,20.,40.), (.55,1.)):
        # A static high-level case consumes no switching current. It can
        # last arbitrarily long on a stalled high host before withdrawal.
        freq = 0. if duty == 1. else MHz
        if not freq and (MHz,load) != (.3216,2.):
            continue
        pull = rail*1.e6*duty/(22600.*.9875)
        dyn = freq*rail*load
        free = actual + 50. - pull
        yield dict(MHz=freq, duty=duty, load_pF=load if freq else 0.,
                   earlier_spare_uA=old, fitted_spare_uA=actual, removed_uA=50.,
                   transferred_R818_uA=pull, output_uA=dyn, remaining_uA=free-dyn,
                   above20_uA=free-dyn-20.,
                   max_pF=(free-20.)/(freq*rail) if freq else '', status='HOLD')


def wait_low():
    # No delay to detect or act on LOW. Even this optimistic lower bound
    # on worst-case waiting time must fit each real isolation deadline.
    for f, ppm in product((.32, 10., 20.), (-5000, 5000)):
        actual = f*(1.+ppm*1.e-6)
        wait = .55*1000./actual
        yield dict(nominal_MHz=f, ppm=ppm, actual_MHz=actual, high_ns=wait,
                   card_800_ns=800.-wait, primary_1300_ns=1300.-wait,
                   race_2200_ns=2200.-wait, stopped_high='unbounded',status='HOLD')


def aperture():
    # Every aperture is a necessary interval on the *additional net*
    # clock delay, including routing and switching shifts. Joint sign
    # coverage uses different records for the endpoints when required.
    data = list(rx.receive.source())
    rx.receive.routing()
    for skew in (2, 5):
        base = [x for x in data if x['model']=='nominal-line' and
                x['edge']=='next' and x['skew_ns']==skew]
        assert len(base)==36
        for trial in rx.receive.TRIALS:
            if trial[0] not in ('opposite','48-52 extra','45-55','single','bypass'):
                continue
            for speed in (320, 10000, 20000, 0):
                cases = [rx.receive.score(r,trial) for r in base if not speed or r['kHz']==speed]
                early = max(-q['hold_spare_ns'] for q in cases)
                late = min(q['setup_spare_ns'] for q in cases)
                # Preserve the direct hold margin as well as the interval
                # for a potential positive-delay addition.
                yield dict(APB=trial[0], skew_ns=skew, kHz=speed or 'all',
                           cases=len(cases), delay_gt_ns=early, delay_lt_ns=late,
                           positive_width_ns=max(0., late-max(0.,early)),
                           positive_solution=late>max(0.,early), status='HOLD')


def overview(rows, timing):
    def peak(sample, column, gap):
        return max(float(r[column]) for r in sample if float(r['gap'])==gap)
    def key(row):
        return (row['series']=='shift', float(row['stub_mm']),
                float(row['source']), float(row['damp']))
    for shifted, stub, source, damp in sorted(set(map(key, rows))):
        sample = [r for r in rows if key(r)==(shifted,stub,source,damp)]
        by = lambda series: [r for r in sample if r['series']==series]
        edge = by('shift' if shifted else 'opposed')
        assert len(edge)==(8 if shifted else 12)
        data = dict(series='shift' if shifted else 'as_routed', stub_mm=stub,
                    R807_ohm=source, extra_ohm=damp, cases=len(sample),
                    post0_mV=peak(edge,'held_mV',0.), post30_mV=peak(edge,'held_mV',30.),
                    late30_mV=peak(edge,'late_mV',30.),
                    port_min_V=min(float(q['open_min_V']) for q in sample),
                    port_max_V=max(float(q['port_max_V']) for q in sample),
                    settle_spare_ns=min(float(q['settle_spare_ns']) for q in sample),
                    coasting_late_mV='', plateau_post_mV='', static_post_mV='',
                    static_settle_ns='', setup40_ns='', setupSameCard_ns='',
                    hold40_ns='', holdSameCard_ns='', status='HOLD')
        if not shifted:
            def least(check, mode):
                q = [float(r['new_spare_ns']) for r in timing if
                     (float(r['source_ohm']), float(r['added_ohm']), r['check'], r['loading'])
                     ==(source,damp,check,mode)]
                assert len(q)==2
                return min(q)
            data.update(coasting_late_mV=peak(by('coasting'),'late_mV',30.),
                    plateau_post_mV=max(float(q['held_mV']) for q in by('plateau')),
                    static_post_mV=max(float(q['held_mV']) for q in by('static-H')),
                    static_settle_ns=min(float(q['settle_spare_ns']) for q in by('static-H')),
                    setup40_ns=least('setup','same_total'),
                    setupSameCard_ns=least('setup','as_loaded'),
                    hold40_ns=least('hold','same_total'),
                    holdSameCard_ns=least('hold','as_loaded'))
        yield data
