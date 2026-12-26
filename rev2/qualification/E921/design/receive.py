"""GPIO matrix receive timing on the issued CMD/DAT conductors.

Two selected edges of the 80 MHz APB clock are evaluated independently of
any fixed phase relation to SDMMC. Keep the original bypassed responses,
the opposed/skewed controls and non-nominal capture indices in the record.
"""
from collections import defaultdict
import csv
from math import isclose
import sys
from prereg import E, digest, save

DIVIDERS = 'firmware-source/firmware/rev1/cca_telemetry/src/recording/sd_dividers.h'


def routing():
    # Bind the setting to the actual application, independently of host stubs.
    # Compilation, call ordering and fault injection are checked by recorder/.
    s = (E/DIVIDERS).read_text()
    expected = ('defined(CONFIG_PM_ENABLE) && CONFIG_PM_ENABLE',
                'constexpr uint32_t rxMask=0x1bu;', 'constexpr uint32_t rxEdges=(1u<<3)|2u;',
                'esp_clk_apb_freq()==80000000', 'MCU_SEL_M|FILTER_EN|FUN_IE',
                'SDHOST_CCMD_IN_2_IDX==179 && SDHOST_CDATA_IN_20_IDX==213',
                'board::sdCommand==38 && board::sdData0==41',
                'REG_READ(GPIO_FUNC179_IN_SEL_CFG_REG)&0xffu)==(0x80u|board::sdCommand)',
                'REG_READ(GPIO_FUNC213_IN_SEL_CFG_REG)&0xffu)==(0x80u|board::sdData0)',
                'setReceiveEdges(GPIO_PIN38_REG)', 'setReceiveEdges(GPIO_PIN41_REG)',
                'REG_READ(GPIO_PIN38_REG)&rxMask)==rxEdges', 'REG_READ(GPIO_PIN41_REG)&rxMask)==rxEdges',
                'clock.phase_core || clock.phase_din', '!prepareReceive()')
    for fragment in expected:
        assert fragment in s, fragment
    assert 'setReceiveEdges(GPIO_PIN39_REG)' not in s



def read(path):
    with (E/'interlock'/(path+'-HOLD.csv')).open(newline='') as f:
        return list(csv.DictReader(f))


def close(a,b):
    assert isclose(a,b,rel_tol=1.e-8,abs_tol=1.e-6), (a,b)


def source():
    routes = read('din-routes')
    assert len(routes) == 7 and all(r['board']==digest('cad/GR86_Rev1.kicad_pcb') for r in routes)
    grids = read('din-grid')
    assert len(grids)==64
    step = max(float(r['max_delta_ns']) for r in grids)
    assert 0. < step < .003
    # A subtraction at J801 can add a third independent time observation.
    # Apply even to the cases with only two. A grid difference cannot bound
    # the line model itself. The 2 and 5 ns host skew debits remain intact.
    penalty = 3.*step
    rows = read('din-decks')
    table = read('din-aperture')
    assert len(rows)==256 and len(table)==648
    for index,r in enumerate(table):
        key = r['wire']
        assert key in ('cmd','dat')
        a,b,c,d = (rows[int(r[name+'_case'])] for name in
                   ('clock_early','clock_late','data_early','data_late'))
        assert all(q['Vlogic']==r['Vlogic'] for q in (a,b,c,d))
        def arrival(entry,early):
            z = float(entry[key+'in_'+('depart' if early else 'stable')+'_ns'])
            if r['reference']=='drive':
                return z
            if r['reference']=='valid':
                return z - float(entry[key+'_valid_ns'])
            assert r['reference']=='depart'
            z -= float(entry[key+'_depart_ns'])
            return z if early else max(z,0.)
        first = float(a['clk_depart_ns'])+arrival(c,True)
        last = float(b['clk_stable_ns'])+arrival(d,False)
        khz = int(r['kHz'])
        last += 50. if khz==320 else 14.
        skew = int(r['skew_ns'])
        period = 1e6/(khz*1.005)
        host = {320:10,10000:16,20000:8}[khz]*6.25/1.005
        offset = {'next':0.,'half':-period/2,'early':-host/4}[r['rx_index']]
        setup = period+offset-last-skew
        hold = first-offset-skew
        close(first,float(r['clock_min_ns'])+float(r['data_min_ns']))
        close(setup,float(r['setup_ns']))
        close(hold,float(r['hold_ns']))
        yield dict(record=index,model=r['group'],wire=key,reference=r['reference'],
                   logic=r['Vlogic'],kHz=khz,skew_ns=skew,edge=r['rx_index'],
                   period_ns=period,setup_ns=setup,hold_ns=hold,grid_ns=penalty)
    # Independent monotone RC study. Include first-host-period startup
    # and every selected DIN setting as indexed, even when it fails.
    rc = read('clock-din')
    assert len(rc)==3*2*4*4*2*3
    for index,r in enumerate(rc):
        cap = float(r['capture_ns'])
        skew = int(r['uncertainty_ns'])
        period = float(r['card_period_ns'])
        setup = cap-float(r['latest_ns'])-skew
        close(setup,float(r['setup_available_ns']))
        close(period+float(r['earliest_ns'])-cap-skew,float(r['hold_available_ns']))
        yield dict(record=index,model='RC',wire='either',reference='instant driver',
                   logic='both',kHz=int(r['kHz']),skew_ns=skew,
                   edge=r['edge']+r['DIN_degrees'],period_ns=period,
                   setup_ns=setup,hold_ns=float(r['hold_instant_card_drive_ns']),grid_ns=0.)


# Mode, shortest interval between the stages in APB cycles, largest delay
# including asynchronous arrival, APB MHz, extra non-overlapping debit (ns).
TRIALS = [
    ('bypass',0.,0.,80.,0.), ('single',0.,1.,80.,0.),
    ('both same',1.,2.,80.,0.), ('opposite',.5,1.5,80.,0.),
    ('49-51',.49,1.51,80.,0.), ('48-52',.48,1.52,80.,0.),
    ('48-52 extra',.48,1.52,80.,.25), ('45-55',.45,1.55,80.,0.),
    ('40-60',.40,1.60,80.,0.), ('extra half ns',.5,1.5,80.,.5),
    ('extra ns',.5,1.5,80.,1.), ('lost aperture',.5,2.5,80.,0.),
    ('slow APB',.5,1.5,40.,0.)]


def score(s,trial):
    name,left,right,rate,extra = trial
    # Assign the slowest APB to setup and the fastest to hold. Distinguish
    # this independent disturbance from an ideally common oscillator.
    debit = extra+s['grid_ns']
    tmax = 1000./(rate*.995)
    tmin = 1000./(rate*1.005)
    setup = s['setup_ns']-right*tmax-debit
    hold = s['hold_ns']+left*tmin-debit
    return dict(mode=name,earliest_ns=left*tmin,latest_ns=right*tmax,
                setup_spare_ns=setup,hold_spare_ns=hold,added_ns=extra,
                **s,status='HOLD')


def bound(selected):
    def worst(k):
        return min((r[k],r['record']) for r in selected)
    us,si = worst('setup_spare_ns')
    uh,hi = worst('hold_spare_ns')
    return dict(cases=len(selected),setup_min_ns=us,setup_witness=si,
                hold_min_ns=uh,hold_witness=hi,
                misses=sum(min(r['setup_spare_ns'],r['hold_spare_ns'])<=0 for r in selected))


def margins(source_rows):
    summary = []
    for (mode,*settings) in TRIALS:
        groups = defaultdict(list)
        for row in source_rows:
            key = tuple(row[k] for k in ('model','edge','skew_ns','kHz'))
            groups[key].append(score(row,(mode,*settings)))
        for (model,edge,skew,rate),data in groups.items():
            summary.append(dict(mode=mode,model=model,edge=edge,skew_ns=skew,
                                kHz=rate,**bound(data),status='HOLD'))
    return summary


def witness(data):
    base = [t for t in data if t['model']=='nominal-line' and t['edge']=='next' and t['skew_ns']==2]
    assert len(base)==36
    results={trial[0]:bound([score(x,trial) for x in base]) for trial in TRIALS}
    assert {m for m,q in results.items() if not q['misses']} == {
        'opposite','49-51','48-52','48-52 extra','extra half ns'}
    assert results['bypass']['hold_min_ns'] < -4.2 and results['bypass']['setup_min_ns']>19.4
    assert results['opposite']['hold_min_ns']>1.93 and results['opposite']['setup_min_ns']>.56
    # Determine a necessary duty interval under this timing model. It is
    # not a characterization of the silicon. Account for both clock signs.
    shortest = max(max((r['grid_ns']-r['hold_ns'])*.0804,
                       2.-(r['setup_ns']-r['grid_ns'])*.0796) for r in base)
    assert .45<shortest<.48
    assert all(any(score(r,TRIALS[3])[col]<0 for r in data if r['model']==group and
               r['skew_ns']==skew and r['edge']==edge)
               for group,edge,skew,col in [('all','next',2,'setup_spare_ns'),
                   ('nominal-line','next',5,'hold_spare_ns'),('nominal-line','half',2,'setup_spare_ns'),
                   ('RC','first0',2,'setup_spare_ns')])
    return dict(symmetric_shortest_half_fraction=shortest,next_edge=results)


def main():
    assert __debug__ and sys.argv[1:] in ([],['--write'])
    write = len(sys.argv)>1
    routing()
    data = list(source())
    summary = margins(data)
    output = witness(data)
    assert sum(s['cases'] for s in summary)==len(data)*len(TRIALS)==15912
    save('si/receive-inputs-HOLD.csv',data,write)
    save('si/receive-HOLD.csv',summary,write)
    files = ['interlock/'+k+'-HOLD.csv' for k in ('din-aperture','din-grid','din-routes','din-decks','clock-din')]
    files += [DIVIDERS,'design/receive.py','checks/si/receive-inputs-HOLD.csv','checks/si/receive-HOLD.csv',
              'cad/GR86_Rev1.kicad_pcb']
    save('si/receive-HOLD.json',dict(cases=15912,**output,sha256={f:digest(f) for f in files},
                                    status='HOLD'),write)
    print(len(data),'receive cases x',len(TRIALS),'modes. Opposite APB edges',
          output['next_edge']['opposite'],'HOLD')


if __name__=='__main__':
    main()
