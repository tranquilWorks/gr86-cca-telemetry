"""D04 engineering limits for the E6 crank profile.

12 V to 6.5 V and back at the battery posts, key held at 12 V, 0.99 A
fixture and 0.25 ohm harness. The commanded return ends at 0.410 s.
Require application entry within 1.000 s of measured stable return after
a reset. That reserves 190 ms of the nominal recording window including
150 ms to demonstrate resumed logging. Limit the interval from the last
verified pre-dip sample to the first verified recovered sample to 1.500 s
including clock errors. This is a product design allocation for this dip,
not a measured guarantee. Other profiles need their own allocation.

Use the E6 station input files plus an app_entry digital column in the
scope CSV. The fixture must latch each independently observed firmware
entry as a rising edge on this timebase. Start low and return low between
entries. Include fixture skew in edge_time_uncertainty_s. A continuing
session must have neither a reset nor a new boot. Witness frames establish
the two clocks and never count as recorded samples.
"""
import argparse
import csv
import json
from pathlib import Path
import sys

BASE = Path(__file__).resolve().parents[1] / 'reviews/ASC-R2D-B3-E6-engineering'
sys.path.insert(0, str(BASE / 'service/tools'))
import crank_capture as station
from input_capture import require, file_digest
from card_manifest import bind

RESTART_S = 1.000
TOTAL_GAP_S = 1.500
PROFILE = json.loads((station.ROOT / 'protocol/crank-settings.example.json').read_text())


def check_plan(s):
    for key in ('profile_s_battery_ignition', 'event_start_s', 'return_start_s',
                'holds_s', 'ready_s', 'fixture_load_A', 'loop_ohm', 'sense_rising_bounds_V',
                'en_decision_V'):
        require(s[key] == PROFILE[key], 'Outside D04 profile: '+key)
    for key in ('max_gap_s', 'max_record_gap_s', 'clock_uncertainty_s',
                'edge_time_uncertainty_s', 'battery_tolerance', 'ignition_tolerance',
                'loop_tolerance_ohm', 'load_tolerance'):
        require(0 < s[key] <= PROFILE[key], 'Invalid or relaxed limit: '+key)
    for key in ('sustained_observation_s','loop_min_input_A'):
        require(s[key] >= PROFILE[key], 'Relaxed observation: '+key)


def boot_time(trace, report, edge_error):
    edges = []
    previous = None
    with trace.open(newline='') as stream:
        for row in csv.DictReader(stream):
            bit = row.get('app_entry')
            require(bit in ('0','1'), 'Missing or invalid app_entry channel')
            require(previous is not None or bit == '0', 'Entry detector starts high')
            if previous == '0' and bit == '1':
                edges.append(float(row['time_s']))
            previous = bit
    electrical = report['electrical']
    enable = electrical['edges_s']['esp_en_V']
    if report['continued']:
        require(not enable and not edges, 'Unexpected restart in continuing session')
        return None
    require(len(edges) == 1, 'Need exactly one application entry')
    app = edges[0]
    earliest = enable[-1][0]+edge_error if enable else PROFILE['event_start_s']
    require(app-edge_error >= earliest, 'Application before release')
    require(app+edge_error <= report['header_scope_s']-report['clock_uncertainty_s'],
            'Recording header before application entry')
    return app


class Brackets(station.DecodedRows):
    """Stream the verified families again using their own witness offsets."""
    def __init__(self, source, tokens, offset, before, after, end):
        super().__init__(source,tokens)
        self.delta = offset
        self.before, self.after, self.stop = before, after, end
        self.pre = self.post = None

    def write(self, text):
        if not text.strip():
            return
        hits = tuple(map(len, self.hits))
        super().write(text)
        row = json.loads(text)
        if hits != tuple(map(len,self.hits)) or row['kind'] not in station.SAMPLES:
            return
        t = self.delta + row['mono_us']/1e6
        if self.before is not None and self.hits[0] and t < self.before:
            if self.pre is None or self.pre < t:
                self.pre = t
        if self.after is not None and self.after <= t <= self.stop:
            if self.post is None or self.post > t:
                self.post = t


def limits(stable, app, pre, post, clock, edge):
    require(pre is not None and post is not None, 'Missing verified sample bracket')
    gap = post-pre+2*clock
    require(0 < gap <= TOTAL_GAP_S, 'Total recording gap exceeds 1.500 s')
    restart = None if app is None else max(0.,app-stable+2*edge)
    require(restart is None or restart <= RESTART_S, 'Application restart exceeds 1.000 s')
    return dict(last_pre_s=pre, first_recovered_s=post, application_entry_s=app,
                restart_upper_s=restart, recording_gap_upper_s=gap,
                recovery_upper_s=post-stable+clock+edge,
                restart_limit_s=RESTART_S, recording_gap_limit_s=TOTAL_GAP_S)


def analyze(spec, trace, bus, prior_saved, prior_card, active, recovered):
    hashes = {k:file_digest(p) for k,p in [('settings',spec),('scope',trace),('bus',bus)]}
    s = json.loads(spec.read_text())
    check_plan(s)
    r = station.analyze(spec,trace,bus,prior_saved,prior_card,active,recovered)
    require(hashes == r['inputs_sha256'], 'Changed station input')
    electrical = r['electrical']
    stable = electrical['stable_s']
    clock = s['clock_uncertainty_s']
    edge = s['edge_time_uncertainty_s'] + s['max_gap_s']
    app = boot_time(trace,r,edge)
    require(file_digest(trace) == hashes['scope'], 'Changed application trace')
    tokens = [s['pre_payload'].lower(),s['post_payload'].lower()]
    first = stable+edge
    if app is not None:
        first = max(first,app+edge)
    brackets = []
    for i,(path,key,anchor) in enumerate(((active,'interrupted','pre_scope_s'),
                                           (recovered,'recovered','post_scope_s'))):
        original = r[key]
        check = station.DecodedRows(s['source_id'],tokens)
        tail = i == 0 and not r['continued']
        require(station.inspect_card(path,check,tail)==original, 'Changed recording')
        offset = r[anchor]-check.hits[i][0]/1e6
        sink = Brackets(s['source_id'],tokens,offset,
                        s['event_start_s']-clock-edge if i==0 else None,
                        first+clock if i==1 else None, electrical['end_s']-clock-edge)
        require(station.inspect_card(path,sink,tail)==original, 'Changed recording')
        brackets.append(sink.pre if i==0 else sink.post)
    timing = limits(stable,app,*brackets,clock,edge)
    result = dict(station=r, d04=timing)
    result['receipt_sha256'] = bind(result)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    keys = ('spec','trace','bus','prior_saved','prior_card','active','recovered')
    for key in keys:
        parser.add_argument(key,type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(analyze(*(getattr(args,k) for k in keys)), indent=2, allow_nan=False))
    except (ValueError, OSError, KeyError, TypeError) as exc:
        parser.exit(1,str(exc)+'\n')

