"""First-article SD isolation proof. Read only, with independent scope objects."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat

from rails import CUTS
import sd_link
import veto

TIMES=('core_ns clear_ns q_ns on_ns clock_sel_ns clock_open_ns clock_vil_ns sel4_ns sel10_ns bus_open_ns '
       'last_pass_ns').split()
ANALOG=("logic_valid_ns arm_ns tap_abs_uv pwm_late_uv pwm_early_uv rail_err_uv "
        "diff_a_uv diff_b_uv diff_err_uv c810_ff ref_extra_ff ref_cap_err_ff "
        "tau_low_ns tau_high_ns tau_err_ns c811_ff mon_ff mon_err_ff "
        "input_mid_ff ref_mid_ff return_ff mid_err_ff").split()
CLAMP=("clock_supply_min_uv clock_supply_max_uv select_high_margin_uv vil_margin_uv "
       "clk_pin_high_uv clk_over_uv clk_low_uv clk_peak_ua clk_err_ua slew_mv_ns slew_err_mv_ns "
       "base_pf c812_pf c806_pf socket_cap_err_pf legacy_feed_na selector_feed_na "
       "clock_leak_na clock_load_na feed_err_na clk_off_ns off_until_ns off_clk_uv "
       "r809_mohm r809_err_mohm clamp_unresolved").split()
SUPPLY=("core75_ns switch_idle_ns switch_err_ns switch_peak_ua switch_err_ua "
        "switch_through_ns switch_unresolved").split()
MEASURE=(*TIMES,*ANALOG,*CLAMP,*SUPPLY,*sd_link.FIELDS,"link_first_ns","link_last_ns",*('od15_ns trigger_err_uv slew_floor_uv_us '
                 'start_ns edge_err_ns origin_err_ns skew_ns through_ns valid_to_ns '
                 'logic_min_uv logic_max_uv level_err_uv on_max_uv sel_max_uv '
                 'permission_offset_ps permission_err_ps permission_active_uv permission_off_uv '
                 'clear_low_uv u803_low_uv gpio_offset_ps gpio_err_ps tx_busy_ns lost slips '
                 'rearm credited open_before_q clk_open_high host_rises host_turn turn_begin_ps turn_end_ps turn_err_ps socket_extra socket_unresolved').split())
SPEEDS=(10000,20000)
SLOPE={'020':20000,'100':100000,'20225':202250,'250':250000,'plateau':250000,'pg':0}
STIMULI=tuple(SLOPE)
R812_NV=6780109980
REQUESTS=('held','release')
MATRIX=[(clk,stim,req) for clk in SPEEDS for stim in STIMULI for req in REQUESTS]
BASE_COUNT=len(MATRIX)
MATRIX+=veto.CASES
BIND='serial lot unit board_sha logger_sha design_sha256 instrument_record'.split()
MAX_JSON=8*1024*1024


def check(ok,why):
    if not ok:
        raise ValueError('interlock '+why)


def unique(pairs):
    d=dict(pairs)
    check(len(d)==len(pairs),'duplicate property')
    return d


def digest(v):
    return type(v) is str and re.fullmatch('[0-9a-f]{64}',v) and int(v,16)


def identify(meta,acquisition,phase):
    return dict({k:meta[k] for k in BIND},phase=phase,acquisition_id=acquisition,step='A08')


def vault(folder):
    path=Path(os.environ.get('GR86_A08_RAW',''))
    other=Path(os.environ.get('GR86_I05_CUSTODY','')).resolve()
    check(not path.is_relative_to(other) and not other.is_relative_to(path)
          and path.is_absolute() and path.is_dir() and path.resolve()==path
          and not path.is_relative_to(Path(__file__).resolve().parents[4])
          and not path.is_relative_to(folder) and not folder.is_relative_to(path),
          'independent waveform vault required')
    return path


def read(root,name,expect=None,binary=False):
    """Stream actual scope bytes on every verification, including replays."""
    path=root/name
    check(path.is_file() and not path.is_symlink(),'raw file missing or linked')
    data=bytearray()
    h=sha256()
    with path.open('rb') as fp:
        before=os.fstat(fp.fileno())
        check(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size>0,
              'empty or linked raw data')
        check(binary or before.st_size<=MAX_JSON,'oversize index')
        while block:=fp.read(1024*1024):
            h.update(block)
            if not binary:
                check(len(data)+len(block)<=MAX_JSON,'oversize index')
                data.extend(block)
        after=os.fstat(fp.fileno())
    key=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    check(key(before)==key(after)==key(path.stat(follow_symlinks=False)),'capture changed')
    if expect:
        check(h.hexdigest()==expect,'waveform digest' if binary else 'index digest')
    if not binary:
        return json.loads(data.decode('utf-8'),object_pairs_hook=unique)


def trial(event,mode,stimulus):
    # The supplemental open-path sweep uses the full card veto. It
    # cannot replace any of the original 42 slots in bundle().
    card=stimulus in veto.TRIGGERS or stimulus=='open'
    keys=set(MEASURE)|set(veto.FIELDS if card else ())
    check(type(event) is dict and event.keys()==keys and all(
        type(x) is int and abs(x)<=10**12 for x in event.values()),'event fields')
    d=event
    u=d['level_err_uv']
    check(u>0 and 3116050+u<d['logic_min_uv']<=d['logic_max_uv']<=3460000-u,
          'monitor supply')
    check(0<=d['clear_low_uv']<=800000-u and 0<=d['on_max_uv']<=350000-u and 0<=d['u803_low_uv']<=350000-u and
          0<=d['sel_max_uv']<=450000-u,'disable levels')
    edge,origin,skew=(d[k] for k in ('edge_err_ns','origin_err_ns','skew_ns'))
    check(min(edge,origin,skew)>0,'timing uncertainty')
    if stimulus=='pg':
        check(d['od15_ns']==d['trigger_err_uv']==d['slew_floor_uv_us']==0,'false PG voltage origin')
    else:
        slope=d['slew_floor_uv_us']
        check(0<slope<=SLOPE.get(stimulus,250000) and d['trigger_err_uv']>0
              and origin*slope>=1000*d['trigger_err_uv'],'trigger uncertainty')
        if not card:
            check(d['start_ns']+2*(edge+skew)<=d['od15_ns']<=d['through_ns']-2*(edge+skew),
                  'comparator coverage')
    # The earliest threshold crossing can precede our recorded origin.
    # The last forwarded bit is a separate gate, even if an OFF pin is
    # already low. Card-internal busy time earns no completion credit.
    check(d['start_ns']+2*(edge+skew)+origin<=min([0]+[d[k] for k in TIMES]),
          'prehistory')
    end=max(d[k] for k in TIMES)
    limit=1300 if mode=='held' else 2200
    check(end+edge+origin+skew<=limit,'isolation deadline')
    check(end+2*(edge+skew)<d['valid_to_ns']<=d['through_ns']
          and d['through_ns']>=3000+edge+origin+skew,'nonpositive rail slack')
    # Raw scope times share one trigger. Oppose the uncertainty of
    # both the final opening and last observed sample. Clock ringing
    # or a host edge leaking through the disabled mux counts separately
    # from the last intentional transfer. Keep the early 3 us guard too.
    check(d['through_ns']-d['bus_open_ns']>=10000+2*(edge+skew),'short clock tail')
    check(d['clk_open_high'] in (0,1) and d['host_rises']>=0 and
          d['socket_extra']==d['socket_unresolved']==0,'late socket clock')
    # A high-level or low-level witness alone cannot exclude an
    # ambiguous handoff half way through the opposite host transition.
    # Bracket the first *physical source disconnect* at the U806.3 input.
    # Relative measurements must include disconnect localization and
    # both independent endpoint errors after common-mode cancellation.
    turn=d['host_turn']
    left,right,err=(d[k] for k in ('turn_begin_ps','turn_end_ps','turn_err_ps'))
    check((turn==0 and left==right==err==0) or
          (turn in (-1,1) and 0<err<min(-left,right)
           and right-left+2*err<=10000),'clock handoff interval')
    # Permit isolation before the conservative low-voltage crossing.
    # A later transfer, even after allowing opposing metrology error,
    # contradicts the reported physical instant of bus isolation.
    check(d['last_pass_ns']<=d['bus_open_ns']+2*(edge+skew),
          'transfer after isolation')
    check(not any(d[k] for k in ('lost','slips','rearm','credited')) and
          0<=d['tx_busy_ns']<=d['through_ns']-origin-edge-skew,'capture loss, rearm or credit')
    off,e=d['gpio_offset_ps'],d['gpio_err_ps']
    check(e>0 and d['open_before_q'] in (0,1),'GPIO42 uncertainty')
    check(1000*(d['start_ns']-d['q_ns']+edge+skew)<=off-e and
          off+e<=1000*(d['through_ns']-d['q_ns']-edge-skew),'request trace span')
    if mode=='held':
        check(not d['open_before_q'] and
              off-e>1000*(end-d['q_ns']+2*(edge+skew)),'early request withdrawal')
    else:
        check(not d['open_before_q'] or off+e<0,'inconsistent open control')
    # The added reset qualifier means GPIO42 and the physical fourth
    # selector are distinct signals. Measure both relative to U803.Q.
    # A held sample may report the end of proven high coverage. No
    # forced request edge or extrapolated phase is required there.
    sig,unc=d['permission_offset_ps'],d['permission_err_ps']
    check(unc>0 and 1000*(d['start_ns']-d['q_ns']+edge+skew)<=sig-unc and
          sig+unc<=1000*(d['through_ns']-d['q_ns']-edge-skew),'permission trace span')
    check(1350000+u<=d['permission_active_uv']<=d['logic_max_uv']+2*u and
          0<=d['permission_off_uv']<=450000-u,'permission levels')
    if mode=='held':
        check(sig-unc>1000*(end-d['q_ns']+2*(edge+skew)),'early permission withdrawal')
    else:
        check(not d['open_before_q'] or sig+unc<0,'inconsistent permission control')
    # First valid logic until the real arm, all times in ns on one clock.
    span=2*(edge+skew)
    check(d['start_ns']+edge+skew<=d['logic_valid_ns'] and
          d['logic_valid_ns']+20000000+span<=d['arm_ns'] and
          d['arm_ns']+span<=min([0]+[d[k] for k in TIMES]),'logic dwell')
    # Report magnitudes independently. The early and late PWM limits apply
    # in input-voltage units after removing the measured DC tap.
    rail=d['rail_err_uv']
    check(rail>0 and 0<=d['tap_abs_uv']<=8000-rail and
          0<=d['pwm_late_uv']<=40000-rail and 0<=d['pwm_early_uv']<=42000-rail,'rail distortion')
    err=d['diff_err_uv']
    check(err>0 and 0<=d['diff_a_uv']<=5000-err and 0<=d['diff_b_uv']<=5000-err,'comparator margins')
    ref=d['ref_cap_err_ff']
    check(ref>0 and 446500+ref<=d['c810_ff']<=493500-ref and
          5000+ref<=d['ref_extra_ff']<=25000-ref,'reference capacitance')
    t=d['tau_err_ns']
    check(t>0 and 3600+t<=d['tau_low_ns']<=d['tau_high_ns']<=4250-t,'reference pole')
    mon=d['mon_err_ff']
    check(mon>0 and 15680+mon<=d['c811_ff']<=16320-mon and
          max(16000+mon,d['c811_ff']+2*mon)<=d['mon_ff']<=25000-mon,'loaded input capacitance')
    mid=d['mid_err_ff']
    check(mid>0 and 0<=d['return_ff']<=1500-mid and
          all(300+mid<=d[k]<=1500-mid for k in ('input_mid_ff','ref_mid_ff')),'divider capacitance')
    # Bound the new RSE switch independently of the U802 data channels.
    # Clock-off and latest sustained VIL are both in TIMES. No second
    # grace period after the 1.30/2.20 us isolation deadline.
    # An already-low clock uses the disconnection itself as the VIL
    # marker. Allow both endpoint errors on coincidence, but neither
    # timestamp can grant extra time to finish this handoff.
    opened,low=d['clock_open_ns'],d['clock_vil_ns']
    check(opened<=d['bus_open_ns'] and low+span>=opened and
          max(opened,low)-d['clock_sel_ns']+span<=80 and
          (not d['clk_open_high'] or d['clock_vil_ns']>=d['clock_open_ns']+span),
          'clock clamp timing')
    check(2700000+u<=d['clock_supply_min_uv']<=d['clock_supply_max_uv']<=3600000-u and
          73*u<=50*d['select_high_margin_uv']<=50*3600000-23*d['clock_supply_min_uv'] and
          5*u<=4*d['vil_margin_uv']<=d['clock_supply_max_uv']-4*d['clk_low_uv'],
          'clock select and VIL')
    check(8*(d['clk_pin_high_uv']-u)>=5*(d['clock_supply_min_uv']+u) and
          d['clk_pin_high_uv']<=3600000-u and
          d['clk_pin_high_uv']>=d['clk_low_uv']>=u and d['clk_over_uv']+2*u<=300000 and
          d['clk_pin_high_uv']-d['clock_supply_min_uv']>=d['clk_over_uv']>=
          d['clk_pin_high_uv']-d['clock_supply_max_uv'],
          'clock terminal levels')
    check(d['clk_err_ua']>0 and 0<=d['clk_peak_ua']<=40000-d['clk_err_ua'] and
          d['slew_err_mv_ns']>0 and 0<d['slew_mv_ns']<=3000-d['slew_err_mv_ns'],
          'clock drive')
    # Keep the slower partial-power survey in each original scope
    # archive. The ten-microsecond high-speed tail cannot prove that
    # CLK and the socket stay discharged after U806 loses its VCC.
    # Independent high envelopes include the installed card. Neither
    # new bypass may consume spare headroom from the original node.
    cap=d['socket_cap_err_pf']
    base=d['base_pf']+cap
    bypass=d['c812_pf']+cap
    shared=d['c806_pf']+cap
    check(0<cap and 2*cap<base<=34476000 and 2*cap<bypass<=156000 and
          2*cap<shared<=156000 and base+bypass<=34632000 and
          base+bypass+shared<=34788000,'clock socket capacitance')
    feed=d['feed_err_na']
    check(feed>0 and 0<=d['clock_leak_na']<=13000-feed and
          0<=d['clock_load_na']<=50000-feed,'clock switch leakage')
    original,added=d['legacy_feed_na'],d['selector_feed_na']
    check(0<=original<=11000-feed and 0<=added<=2000-feed and
          max(original,added)-2*feed<=d['clock_leak_na']<=original+added+3*feed,
          'clock leakage split')
    check(d['clock_vil_ns']<=d['clk_off_ns']<=d['on_ns']+140000000-span and
          d['off_until_ns']>=d['on_ns']+140000000+span and
          0<=d['off_clk_uv']<=300000-u and d['clamp_unresolved']==0,
          'partial-power clamp')
    error=d['r809_err_mohm']
    check(error>0 and 1036875+error<=d['r809_mohm']<=1063125-error,'R809 discharge load')
    # Pin-level gating and extinction of load current are separate
    # events. The switched socket capacitance can power the card after
    # the upstream switch has stopped drawing current. A renewed input
    # charge must not overlap a lingering switch load, on either path.
    earliest=min(d[k] for k in ("core75_ns","on_ns","clock_open_ns","bus_open_ns"))
    t=d["switch_err_ns"]
    idle=d["switch_idle_ns"]
    check(t>0 and d["arm_ns"]+span<=d["core75_ns"]<=d["core_ns"]+span
          and d["start_ns"]+edge+skew+t<=idle and
          idle+t-(earliest-edge-skew)<=25000,"switch extinction")
    check(d["switch_err_ua"]>0 and 0<=d["switch_peak_ua"]<=100-d["switch_err_ua"] and
          d["switch_through_ns"]-t>=d["on_ns"]+140000000+edge+skew and
          not d["switch_unresolved"],"switch residual")
    if card:
        veto.verify(d,stimulus,check)
    return off,e


def active(event,speed,phase,stim):
    # The mount cut can precede the first data transaction. For that
    # actual cut alone, record all zeros if the raw trace proves there
    # was no transfer. Its separate full-rate sweeps remain mandatory.
    begin,end=event["link_first_ns"],event["link_last_ns"]
    d={k:event[k] for k in sd_link.FIELDS}
    if phase=="mount" and stim=="actual" and begin==end==0 and not any(d.values()):
        check(event['host_rises']==0 and event['clk_open_high']==event['host_turn']==0,"SD link absent transfer")
        return
    sd_link.verify(d,speed,check)
    edge=event["edge_err_ns"]+event["skew_ns"]
    span=2*edge
    if "gate_low_ns" in event:
        # Count only where a physical GPIO39 edge could still fit.
        # Take the widest observation and shortest forced LOW span,
        # with a possible boundary edge in each remaining piece.
        first=event["clock_open_ns"]-edge
        last=event["clock_open_ns"]+10000+edge
        left=min(last,event["gate_low_ns"]+edge)
        right=max(first,event["gate_park_ns"]-edge)
        possible=sum(1+dt*speed*201//200000000 for dt in (left-first,last-right) if dt>0)
        check(event["host_rises"]<=possible,"clock rises while parked")
    # Every observed powered transaction needs a real load after arm.
    # The discharged socket cannot start under the sustained 100 µA
    # ceiling. R809 alone draws over 280 µA even at 0.30 V. A forced
    # U801 interruption can precede the last bit on stored energy.
    check(event["switch_idle_ns"]-event["switch_err_ns"]>event["arm_ns"]+edge,
          "switch idle before arm")
    check(event["arm_ns"]+110000000+span<=begin<end and
          end+span<event["valid_to_ns"] and end<=event["last_pass_ns"] and
          1000*(end-begin-span)>=d["link_period_max_ps"],"SD link trace span")
    # CMD and DAT0 are the only data lines. Count qualified transfer
    # bits, each driven by one endpoint, including both boundary bits.
    # CMD/DAT tails can outlast CLK. Neither line can add transfer
    # bits after physical clock isolation, even with a later bus marker.
    cycles=(min(end,event["clock_open_ns"])-begin+span)*speed*201//200000000+1
    check(d["link_tx_edges"]+d["link_rx_edges"]<=2*cycles,"SD link impossible transfer count")


def measure(case,phase=None):
    mode,stim=case['mode'],case['stimulus']
    check(case['trigger_nv']==veto.TRIGGERS.get(stim,0 if stim=='pg' else R812_NV),'late trigger')
    rows=case['events']
    check(type(rows) is list and rows,'missing events')
    if mode=='held':
        check(len(rows)==1,'held event count')
        trial(rows[0],mode,stim)
    else:
        check(mode=='release' and len(rows)>=3,'missing release sweep')
        low,e=trial(rows[0],mode,stim)
        check(rows[0]['open_before_q']==1 and low+e<0,'fully open control')
        first,u=trial(rows[1],mode,stim)
        check(first+u<=-100000,'early sweep coverage')
        check(low+e<first-u,'open control overlaps sweep')
        prev=first
        for row in rows[2:]:
            val,v=trial(row,mode,stim)
            # Opposite uncertainty signs for both a skipped interval
            # and a duplicate / unresolved release setting.
            check(val-prev>u+v and val-prev+u+v<=5000,'phase gap or duplicate')
            prev,u=val,v
        check(prev-u>=100000,'late sweep coverage')
        # Replay the *same* trials with independent physical timing. Do
        # not discard a slow crossing or select a more favorable segment.
        phase4=[(r['permission_offset_ps'],r['permission_err_ps']) for r in rows]
        (low,e),(first,u)=phase4[:2]
        check(first+u<=-100000,'early selector coverage')
        check(low+e<first-u,'selector open overlaps sweep')
        prev=first
        for val,v in phase4[2:]:
            check(val-prev>u+v and val-prev+u+v<=5000,'selector gap or duplicate')
            prev,u=val,v
        check(prev-u>=100000,'late selector coverage')


    for row in rows:
        active(row,case["speed_khz"],phase,stim)


def bundle(root,identity,index,seen):
    check(digest(index),'index identity')
    doc=read(root,index+'.json',index)
    check(type(doc) is dict and doc.keys()=={'identity','cases'} and
          doc['identity']==identity,'unit or acquisition')
    cases=doc['cases']
    full=identity['phase']==CUTS[0]
    check(type(cases) is list and len(cases)==2+(len(MATRIX) if full else 0),
          'capture count')
    check(all(type(c) is dict for c in cases) and
          cases[0].get("speed_khz")==cases[1].get("speed_khz"),'case order')
    busy=set()
    clocks=set()
    handoffs=set()
    for i,c in enumerate(cases):
        check(type(c) is dict and c.keys()=={'speed_khz','stimulus','mode','trigger_nv','raw_sha256','events'}
              and type(c['trigger_nv']) is int and type(c['speed_khz']) is int and c['speed_khz'] in SPEEDS,'scope fields')
        expected=MATRIX[i-2] if i>=2 else (cases[0]['speed_khz'],'actual',REQUESTS[i])
        check((c['speed_khz'],c['stimulus'],c['mode'])==expected,'case order')
        raw=c['raw_sha256']
        check(digest(raw) and raw not in seen,'missing or repeated waveform')
        seen.add(raw)
        measure(c,identity["phase"])
        # Count only certain host-side rises fully inside the ten
        # microsecond interval from CLK opening. A natural abort may
        # stop the host. Each rate and request also needs a separate
        # high-CLK opening while the host continues at the tested rate.
        low,high=(99,101) if c['speed_khz']==10000 else (198,201)
        check(all(r['host_rises']<=high for r in c['events']),'host clock count')
        if 2<=i<2+BASE_COUNT:
            for r in c["events"]:
                if r["host_rises"]<low:
                    continue
                context=(c["speed_khz"],c["mode"])
                if r["host_turn"]==0 and r["clk_open_high"]==1:
                    clocks.add(context)
                else:
                    handoffs.add((*context,r["host_turn"]))
        if 2<=i<2+BASE_COUNT and any(r['tx_busy_ns'] for r in c['events']):
            busy.add((c['speed_khz'],c['mode']))
        # A waveform has only one independent index and one case within
        # it. Rebinding a waveform also invalidates its earlier evidence.
        owner=read(root,raw+'.owner.json')
        check(type(owner) is dict and owner.keys()=={'index','slot'} and
              type(owner['slot']) is int and owner==dict(index=index,slot=i),'scope owner')
        read(root,raw+'.scope',raw,binary=True)
    if full:
        check(clocks=={(s,m)for s in SPEEDS for m in REQUESTS},'no high clock opening under drive')
        check(handoffs=={(s,m,t) for s in SPEEDS for m in REQUESTS for t in (-1,0,1)},
              'missing clock handoff polarity')
        check(busy=={(s,m)for s in SPEEDS for m in REQUESTS},'no pending busy coverage')


def verify(meta,folder,rows):
    root=vault(folder.resolve())
    token=meta['artifacts']['interruption_review']['acquisition_id']
    seen=set()
    observed=[]
    for r in rows:
        cell=r.get('interlock_index')
        if r['t_us']=='0':
            observed.append(r['phase'])
            check(observed==CUTS[:len(observed)],'phase order')
            bundle(root,identify(meta,token,r['phase']),cell,seen)
        else:
            check(cell=='','misplaced acquisition')
    check(observed==CUTS and len(seen)==len(MATRIX)+2*len(CUTS),'phase coverage')
