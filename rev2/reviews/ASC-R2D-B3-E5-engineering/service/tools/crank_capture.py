#!/usr/bin/env python3
"""Join one instrumented crank capture to the seated card on the same article."""
import argparse
from bisect import bisect_right
import contextlib
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import re

from card_manifest import inventory,bind
from input_capture import CHANNELS, check_stimulus, family, file_digest, require
from read_session import read_family

EXTRA = ['ignition_V', 'u202_reset_V', 'sd_power_V', 'sd_cd_n_V']
PINS = ['u121_en_V', 'pg_V', 'u202_reset_V', 'esp_en_V']
SAMPLES = {'can1', 'can2', 'adc', 'oil', 'imu_fifo', 'gga', 'rmc_position', 'flex_gpio_edge'}
ROOT = Path(__file__).resolve().parents[1]


def scope_rows(path):
    with path.open(newline='') as stream:
        reader = csv.DictReader(stream)
        keys = CHANNELS + EXTRA
        require(all(k in (reader.fieldnames or []) for k in keys), 'Missing scope channel')
        for row in reader:
            yield {k: float(row[k]) for k in keys}


def voltage_budget(spec, channel):
    tolerance, uncertainty = spec[channel + '_tolerance'], spec[channel + '_uncertainty']
    require(math.isfinite(tolerance) and 0 < uncertainty < tolerance, 'Invalid '+channel+' measurement budget')
    return tolerance - uncertainty


def scope(path, s):
    # Each run covers one physical dip in full. The ordered points are the
    # separately registered battery and key reference, on the acquisition clock.
    points = s['profile_s_battery_ignition']
    times = [p[0] for p in points]
    require(len(points) >= 4 and all(len(p) == 3 and all(map(math.isfinite,p)) for p in points)
            and all(a < b for a,b in zip(times,times[1:])), 'Invalid source profile')
    start, restore, ready = (s[k] for k in ['event_start_s','return_start_s','ready_s'])
    require(times[0] < start < restore < ready < times[-1], 'Invalid observation windows')
    bv, iv = voltage_budget(s, 'battery'), voltage_budget(s, 'ignition')
    require(min(p[1] for p in points) < points[-1][1]-2*bv, 'Profile lacks a battery dip')
    require(points[-1][2] > 2*iv, 'Profile ends with ignition unavailable')
    en = s['en_decision_V']
    require(1.2 <= en <= 1.6 and 0 < s['rail_uncertainty_V'] < .1
            and 0 < s['rail3v3_uncertainty_V'] < .3 and 0 < s['sd_uncertainty_V'] < .3, 'Invalid rail budget')
    require(s['max_gap_s']<=.001 and 0 < s['max_gap_s'] < min(start-times[0],times[-1]-ready)/2, 'Invalid sample interval')
    require(0 < s['loop_tolerance_ohm'] and 0 < s['loop_uncertainty_ohm'] < s['loop_tolerance_ohm']
            and s['loop_ohm'] > 0 and s['loop_min_input_A'] > 0, 'Invalid harness measurement plan')
    trip_low, trip_high = s['sense_rising_bounds_V']
    require(3.0 < trip_low <= trip_high < 3.3 and 0 < s['edge_time_uncertainty_s'] < .01, 'Invalid reset timing budget')
    last_below = {'low': None, 'high': None}
    next_above = {'low': None, 'high': None}
    holds = s['holds_s']
    require(holds and all(start <= a < b <= ready and b-a >= 2*s['max_gap_s'] for a,b in holds)
            and all(a[1] < b[0] for a,b in zip(holds, holds[1:])), 'Invalid registered holds')
    edges = {key:[] for key in PINS}
    hold_states = [None]*len(holds)
    previous = previous_t = first = stable = None
    release_crossing = None
    power_lost = False
    brownout_since = None
    scope_end = times[-1]
    ranges = {}
    def observe(name, value):
        low, high = ranges.get(name, (value,value))
        ranges[name] = [min(low,value),max(high,value)]
    for r in scope_rows(path):
        t = r['time_s']
        require(all(map(math.isfinite,r.values())), 'Nonfinite scope data')
        if first is None:
            first = t
            require(abs(first-times[0]) <= s['max_gap_s'], 'Missing pretrigger')
        else:
            require(0 < t-previous_t <= s['max_gap_s']*(1+1e-8), 'Scope gap or time reversal')
        require(times[0]-s['max_gap_s'] <= t <= scope_end+s['max_gap_s'], 'Profile does not span trace')
        j = max(0, min(len(times)-2, bisect_right(times,t)-1))
        f = max(0.,min(1.,(t-times[j])/(times[j+1]-times[j])))
        battery, key = [points[j][k]+f*(points[j+1][k]-points[j][k]) for k in (1,2)]
        check_stimulus((r,),s,battery,True)
        require(abs(r['ignition_V']-key) <= iv, 'Measured ignition differs from command')
        actual = r['battery_plus_V']-r['battery_return_V']
        if t >= restore:
            if abs(actual-points[-1][1]) <= bv and abs(r['ignition_V']-points[-1][2]) <= iv:
                if stable is None:
                    stable = t
            else:
                stable = None
        require(r['sd_cd_n_V'] < .8, 'Card contact opened')
        for k, threshold in [('low',trip_low-s['rail3v3_uncertainty_V']),('high',trip_high+s['rail3v3_uncertainty_V'])]:
            if r['rail3v3_V'] < threshold:
                last_below[k]=t
                next_above[k]=None
            elif last_below[k] is not None and next_above[k] is None:
                next_above[k]=t
        state = {pin:r[pin] > (en if pin=='u121_en_V' else 1.5) for pin in PINS}
        # U202.5 and .6 share 3V3 on H2. Screen a sustained, definite
        # >=5% undervoltage with the supervisor still powered. Allow the
        # startup and propagation budgets. FA23 still needs analog review.
        rail, err = r['rail3v3_V'], s['rail3v3_uncertainty_V']
        if rail-err >= 1.7 and rail+err <= 3.07 * (1-.015) * .95:
            if brownout_since is None:
                brownout_since = t
            if t-brownout_since >= .000350 + s['edge_time_uncertainty_s']:
                require(not state['u202_reset_V'], 'Missing U202 assertion during sustained brownout')
        else:
            brownout_since = None
        if previous:
            for pin in PINS:
                if state[pin] != previous[pin]:
                    require(len(edges[pin]) < 2,'Repeated transitions on '+pin)
                    edges[pin].append([t,state[pin]])
                    if pin=='u202_reset_V' and state[pin]:
                        release_crossing=(last_below['low'],next_above['high'])
        if t < start or t >= ready:
            require(all(state.values()), 'Regulator or reset invalid at recording endpoint')
        hold = next((i for i,(a,b) in enumerate(holds) if a <= t <= b),None)
        if hold is not None:
            pair = [state['u121_en_V'],state['pg_V']]
            if hold_states[hold] is None:
                hold_states[hold] = pair
            require(pair == hold_states[hold] and pair[0] == pair[1], 'Unstable regulator in held dwell')
        if state['pg_V']:
            u5=s['rail_uncertainty_V']
            require(4.9+u5 <= r['tp122_V'] <= 5.1-u5,'tp122_V outside guarded band while PG high')
            if state['esp_en_V'] and state['u202_reset_V']:
                u3=s['rail3v3_uncertainty_V']
                require(3.+u3 <= r['rail3v3_V'] <= 3.6-u3,'rail3v3_V invalid after release')
        if t < start or t >= ready or (hold is not None and state['u121_en_V']):
            for channel,low,high,unc in [('tp122_V',4.9,5.1,s['rail_uncertainty_V']),
                                          ('rail3v3_V',3.,3.6,s['rail3v3_uncertainty_V']),
                                          ('sd_power_V',3.,3.6,s['sd_uncertainty_V'])]:
                if channel == 'sd_power_V' and start <= t < ready:
                    continue  # Firmware enables the socket after processor release.
                require(low+unc <= r[channel] <= high-unc, 'Rail outside guarded limits on '+channel)
        for k in ('sd_power_V','rail3v3_V'):
            observe(k,r[k])
        if not state['esp_en_V'] or r['rail3v3_V'] < 3 or r['sd_power_V'] < 3:
            power_lost = True
        if t < start or t >= ready:
            require(r['input_A'] >= s['loop_min_input_A'], 'Too little measured input current to qualify harness')
            loop = (actual-r['fuse_in_V'])/r['input_A']
            require(abs(loop-s['loop_ohm'])+s['loop_uncertainty_ohm'] <= s['loop_tolerance_ohm'],
                    'Measured round-trip harness differs from command')
            observe('loop_ohm',loop)
        phase = 'pre_recording' if t < start else 'restored' if t >= ready else 'reset' if not state['esp_en_V'] else 'event'
        for channel in ('input_A','load_A','u121_vin_V'):
            observe(phase+'_'+channel,r[channel])
        for name,a,b in [('positive_harness','battery_plus_V','fuse_in_V'),('fuse','fuse_in_V','fuse_out_V'),
                         ('diode','fuse_out_V','diode_out_V'),('pass_fet','diode_out_V','q101_out_V'),
                         ('post_fet','q101_out_V','u121_vin_V')]:
            observe(phase+'_'+name+'_drop_V',r[a]-r[b])
        observe(phase+'_return_drop_V',-r['battery_return_V'])
        previous,previous_t = state,t
    require(previous_t is not None and abs(previous_t-scope_end)<=s['max_gap_s']
            and stable is not None and stable <= ready and None not in hold_states,'Incomplete acquisition')
    for pin, transitions in edges.items():
        require([v for _,v in transitions] in ([],[False,True]),'Unpaired '+pin+' transition')
    if edges['u121_en_V']:
        fall,rise=edges['u121_en_V']
        require(start <= fall[0] < restore <= rise[0] <= ready,'Regulator transitions outside dip and return')
    if ranges['rail3v3_V'][0]+s['rail3v3_uncertainty_V'] < 1.0:
        require(edges['u202_reset_V'] and edges['esp_en_V'],'Missing reset on full 3V3 loss')
    # The R203 path may delay EN release. Do not accept an earlier
    # release resolved beyond the sample bin and calibrated timing error.
    if edges['u202_reset_V']:
        raw_release = edges['u202_reset_V'][1][0]
        en_edges = edges['esp_en_V']
        require(en_edges and en_edges[0][0] < raw_release and
                en_edges[1][0]+s['max_gap_s']+s['edge_time_uncertainty_s'] >= raw_release,
                'ESP_EN did not stay low through supervisor release')
    reset_delay = None
    if release_crossing is not None and release_crossing[0] is not None:
        below,above=release_crossing
        require(above is not None, 'Supervisor SENSE did not recover')
        release=edges['u202_reset_V'][-1][0]
        u=s['edge_time_uncertainty_s']
        reset_delay=[release-s['max_gap_s']-above-u,release-below+u]
        require(.180 <= reset_delay[0] and reset_delay[1] <= .420,'Supervisor release timing outside FA23')
        require(edges['esp_en_V'] and edges['esp_en_V'][1][0]-edges['esp_en_V'][0][0]-s['max_gap_s']-u>=50e-6,
                'ESP_EN did not receive the required reset')
    return dict(reset_release_delay_bounds_s=reset_delay,stable_s=stable,end_s=previous_t,power_interrupted=power_lost,edges_s=edges,
                hold_en_pg=hold_states,measured_ranges=ranges)


def bus_markers(path,s):
    tokens = [s['pre_payload'].lower(),s['post_payload'].lower()]
    require(len(set(tokens))==2 and all(re.fullmatch('[0-9a-f]{16}',v) for v in tokens),'Invalid witness tokens')
    hits = {tok:[] for tok in tokens}
    with path.open(newline='') as stream:
        for row in csv.DictReader(stream):
            payload = row['payload_hex'].lower()
            if int(row['can_id'],0)==0x5a5 and payload in hits:
                hits[payload].append(float(row['time_s']))
    require(all(len(h)==1 and math.isfinite(h[0]) for h in hits.values()), 'Missing or ambiguous scope witness')
    return tokens,[hits[t][0] for t in tokens]


class DecodedRows:
    def __init__(self, source, tokens, post_scope=None, offset=None, stable=None, duration=None, record_gap=None, end=None):
        self.source,self.tokens=source,tokens
        self.hits=[[],[]]
        self.header=None
        self.count=0
        self.first=self.sustained=self.last=None
        self.post_scope,self.offset,self.stable,self.duration=post_scope,offset,stable,duration
        self.following=0
        self.record_gap=record_gap
        self.end=end

    def write(self, text):
        if not text.strip():
            return
        row=json.loads(text)
        if row['kind']=='header':
            require(self.header is None and row.get('chain_seed') is not None and
                    (row['board_profile'],row['harness_contract'],row['source_id'])==(6,2,self.source[:16]),
                    'Unexpected recording header')
            self.header=row['mono_us']
            return
        self.count+=1
        stamp=row['mono_us']
        witness=(row['kind']=='can1' and not row['extended'] and not row['rtr'] and int(row['can_id'],0)==0x5a5
                 and row['data_hex'].lower() in self.tokens)
        if witness:
            i=self.tokens.index(row['data_hex'].lower())
            require(not self.hits[i],'Duplicate card witness')
            self.hits[i].append(stamp)
        if self.offset is None or row['kind'] not in SAMPLES:
            return
        ts=self.offset+stamp/1e6
        if ts > self.end:
            return
        if ts >= self.stable and (self.first is None or ts < self.first):
            self.first=ts
        if self.hits[1] and not witness and ts>self.post_scope and (self.last is None or ts>self.last):
            reference=self.post_scope if self.last is None else self.last
            require(ts-reference<=self.record_gap, 'Gap in sustained recording window')
            self.last=ts
            self.following+=1
            if self.sustained is None and self.following>=2 and ts-self.post_scope>=self.duration:
                self.sustained=ts


class Digest:
    def __init__(self):
        self.hash=hashlib.sha256()
        self.size=0

    def write(self,raw):
        self.hash.update(raw)
        self.size+=len(raw)


def inspect_card(path, sink, allow_tail=False):
    hashes=family(path)
    require('.GR1' in hashes, 'Missing GR1')
    digest=Digest()
    errors=io.StringIO()
    with path.open('rb') as stream, contextlib.redirect_stderr(errors):
        status=read_family(path,stream,digest,sink)
    require(sink.header is not None and sink.count>0, 'Family lacks a header and recorded data')
    tail=0
    if status or errors.getvalue():
        # A final torn frame can be qualified automatically. Keep complex media
        # faults for FA16 inspection; never skip an invalid interior record.
        pattern=r'byte (\d+): (?:short record \(\d+ of 32 bytes\)|CRC mismatch); verified prefix \1 bytes\nstopped in (.+)\n'
        m=re.fullmatch(pattern,errors.getvalue())
        require(allow_tail and status==1 and m is not None,'Invalid recording: '+errors.getvalue().strip())
        final=path if len(hashes)==1 else path.with_suffix('.%03X'%(len(hashes)-1))
        require(m[2].upper()==final.name.upper(),'Fault before final segment')
        tail=(path.parent/m[2]).stat().st_size-int(m[1])
        require(0 < tail <= 32,'Corruption precedes end of recording')
    return dict(files_sha256=hashes,verified_bytes=digest.size,verified_sha256=digest.hash.hexdigest(),
                observed_torn_tail_bytes=tail,header_mono_us=sink.header,decoded_records=sink.count)


def analyze(spec, trace, bus, prior_saved, prior_card, active, recovered):
    s=json.loads(spec.read_text())
    identity=json.loads((ROOT/'firmware/build-identity.json').read_text())
    control=json.loads((ROOT/'control-identity.json').read_text())
    require(s['pcb_sha256']==control['pcb_sha256'] and s['source_id']==identity['source_id'], 'Wrong control or firmware')
    require(all(str(s.get(k,'')).strip() and 'REPLACE' not in str(s[k]).upper() for k in ['serial','capture_id','scope','probes','card_id','loom_id'])
            and math.isfinite(s['temperature_C']), 'Missing article, card or capture metadata')
    require(s['clock_uncertainty_s']<=.005 and s['sustained_observation_s']>0 and 0<s['clock_uncertainty_s']<s['sustained_observation_s'] and
            0<s['max_record_gap_s']<=s['sustained_observation_s'],
            'Invalid timing plan')
    e=scope(trace,s)
    tokens,(pre,post)=bus_markers(bus,s)
    require(s['profile_s_battery_ignition'][0][0] <= pre < s['event_start_s']
            and max(e['stable_s'],s['ready_s']) <= post < e['end_s'],'Witness outside scoped state')
    require(s['event_start_s']-pre-s['clock_uncertainty_s']>2,'Insufficient pre-marker lead for write and sync')
    card=prior_card.parent.resolve()
    require(prior_saved.parent.resolve()!=card and active.parent.resolve()==recovered.parent.resolve()==card
            and prior_saved.name.upper()==prior_card.name.upper()
            and prior_card.stem.upper() not in (active.stem.upper(),recovered.stem.upper()),'Invalid card family selection')
    require(family(prior_saved)==family(prior_card),'Previously closed recording changed')
    prior=DecodedRows(s['source_id'],tokens)
    previous=inspect_card(prior_card,prior)
    require(prior.hits==[[],[]],'Witness reused from closed recording')
    same=active.stem.upper()==recovered.stem.upper()
    require(not same or not e['power_interrupted'],'Missing new recording after interruption')
    require(active.is_file() and recovered.is_file(),"Missing GR1")
    receipt=inventory(prior_saved.parent,prior_card.parent,[active,recovered])
    old=DecodedRows(s['source_id'],tokens)
    interrupted=inspect_card(active,old,allow_tail=not same)
    require(len(old.hits[0])==1 and (same or not old.hits[1]),'Missing pre-crank recording or misplaced witness')
    current=old if same else DecodedRows(s['source_id'],tokens)
    after=interrupted if same else inspect_card(recovered,current)
    require(len(current.hits[1])==1 and (same or not current.hits[0]),'Missing recovery witness or reused recording')
    # Additional recordings require a matched, byte-identical pre-test copy.
    selected={p.name.upper() for p in (prior_card,active,recovered)}
    original={p.name.upper():p for p in prior_saved.parent.iterdir() if p.suffix.upper()=='.GR1' and p!=prior_saved}
    extras={p.name.upper():p for p in card.iterdir() if p.suffix.upper()=='.GR1' and p.name.upper() not in selected}
    require(original.keys()==extras.keys(),'Unexpected recording family inventory')
    for name,path in extras.items():
        require(family(original[name])==family(path),'Other closed recording changed')
        other=DecodedRows(s['source_id'],tokens)
        inspect_card(path,other)
        require(other.hits==[[],[]],'Witness reused in other recording')
    offset=post-current.hits[1][0]/1e6
    header_time=offset+current.header/1e6
    if same:
        require(abs(offset+current.hits[0][0]/1e6-pre)<=s['clock_uncertainty_s'],'Witness clocks disagree')
    else:
        low=e['edges_s']['esp_en_V']
        earliest=s['event_start_s']
        if low:
            # For this image, worker() waits 150 + 30 + 20 ms before
            # SD_MMC.begin. Account for a tick of quantization per delay.
            earliest=low[-1][0]+.197-s['max_gap_s']-s['edge_time_uncertainty_s']
        require(earliest-s['clock_uncertainty_s'] <= header_time <= post,'New header outside measured startup')
    timed=DecodedRows(s['source_id'],tokens,post,offset,e['stable_s'],s['sustained_observation_s'],s['max_record_gap_s'],e['end_s'])
    inspect_card(recovered,timed)
    require(timed.first is not None and timed.sustained is not None and timed.sustained<=e['end_s'],
            'Missing sustained advancing samples within acquisition')
    require(e['end_s']-timed.last<=s['max_record_gap_s'],'Recording stopped before acquisition end')
    # Join actual current to the recording clock after decoding. A logger-only
    # run measures boot demand independently of the rated output-load runs.
    phases={}
    discharge=False
    for r in scope_rows(trace):
        t=r['time_s']
        if not same and low:
            release=low[-1][0]
            if release<=t<=release+.178-s['max_gap_s']-s['edge_time_uncertainty_s']:
                discharge |= r['sd_power_V']+s['sd_uncertainty_V']<.4
                if discharge:
                    require(r['sd_power_V']-s['sd_uncertainty_V']<3.,'Socket enabled before discharge and contact delay')
        if same or t >= header_time-.020-s['clock_uncertainty_s']-s['max_gap_s']:
            us=s['sd_uncertainty_V']
            require(3.+us<=r['sd_power_V']<=3.6-us,'sd_power_V missing during mount or logging')
        label='sustained_logging' if timed.sustained<=t else 'startup' if e['stable_s']<=t<timed.first else None
        if label:
            for k in ('input_A','load_A'):
                key=label+'_'+k
                a,b=phases.get(key,(r[k],r[k]))
                phases[key]=[min(a,r[k]),max(b,r[k])]
    require(same or not low or discharge,'Socket discharge not observed')
    require(receipt==inventory(prior_saved.parent,prior_card.parent,[active,recovered]),'Changed recording during analysis')
    image=ROOT/'firmware/cca_telemetry.ino.bin'
    digest=file_digest(image)
    require(digest==identity['image_sha256'][image.name]==control['fw']['image_sha256'][image.name],'Wrong binary identity')
    result=dict(card_manifest=receipt,firmware_sha256=digest,card_id=s['card_id'],loom_id=s['loom_id'],
                pcb_sha256=s['pcb_sha256'],source_id=s['source_id'],serial=s['serial'],capture_id=s['capture_id'],electrical=e,closed=previous,
                interrupted=interrupted,recovered=after,continued=same,pre_scope_s=pre,post_scope_s=post,
                header_scope_s=header_time,first_valid_after_stable_s=timed.first-e['stable_s'],
                sustained_after_stable_s=timed.sustained-e['stable_s'],following_advancing_samples=timed.following,
                recording_current_ranges=phases,clock_uncertainty_s=s['clock_uncertainty_s'],
                inputs_sha256={k:file_digest(p) for k,p in [('settings',spec),('scope',trace),('bus',bus)]})

    result["receipt_sha256"]=bind(result)
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('spec','trace','bus','prior_saved','prior_card','active','recovered','output'):
        parser.add_argument(name,type=Path)
    a=parser.parse_args()
    try:
        report=analyze(a.spec,a.trace,a.bus,a.prior_saved,a.prior_card,a.active,a.recovered)
        with a.output.open('x') as out:
            json.dump(report,out,indent=2,allow_nan=False)
            out.write('\n')
    except (ValueError,OSError,KeyError) as exc:
        parser.exit(1,str(exc)+'\n')


if __name__=='__main__':
    main()
