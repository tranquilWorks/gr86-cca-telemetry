"""Join selected A07 measurements to the actual CRC-chained logger stream."""
import json
import struct
import zlib
from pathlib import Path
import sys

firmware = Path(__file__).resolve().parents[2]/'firmware-source/firmware/rev1'
sys.path.insert(0, str(firmware/'tools'))
import read_session as gr


class Observations:
    """Keep only selected groups. read_session validates each J/W/O atomically."""
    def __init__(self, times):
        self.sequence_gaps = 0
        self.times = times
        self.groups = {}
        self.snapshot = None
        self.revision = None
        self.last_oil = None

    def observe(self, row):
        if row['kind'] == 'oil_calibration':
            if self.snapshot is not None:
                raise ValueError('changed pressure revision or duplicate calibration')
            self.snapshot = row
        elif row['kind'] == 'oil':
            # The acquisition plan selects only steady steps. A calibration
            # change between them invalidates the entire uninterrupted run.
            if not row['calibration_snapshot'] or self.snapshot['mono_us']>row['mono_us']:
                raise ValueError('pressure calibration mismatch on publication')
            if self.last_oil is not None and row['mono_us']<=self.last_oil:
                raise ValueError('pressure publication order')
            self.last_oil=row['mono_us']
            if 'inputs' in row:
                rev=row['inputs']['calibration_revision']
                if not rev or self.revision not in (None,rev):
                    raise ValueError('changed pressure revision')
                self.revision=rev
            if row['mono_us'] not in self.times:
                return
            stamp = row['mono_us']
            if stamp in self.groups:
                raise ValueError('ambiguous pressure publication')
            self.groups[stamp] = (self.snapshot, row)


def read_pressure(path, times, station, installed_boot):
    """One uninterrupted A07 recording. A loss or a remount needs a fresh capture."""
    selected = Observations(times)
    state = gr.FamilyState()
    with path.open('rb') as f:
        header, binding = gr.decode(f.read(gr.SIZE)), gr.decode(f.read(gr.SIZE))
        if (header.get('chain_seed') is None or binding.get('start') != 'initial'
                or header['chain_seed'] != zlib.crc32(struct.pack('<IQ', int(binding['family'],16), header['mono_us']))):
            raise ValueError('pressure recording start or family seed')
        f.seek(0)
        status = gr.read(f, None, None, timing=selected, family=state)
    if status or selected.sequence_gaps or state.verified_bytes != path.stat().st_size:
        raise ValueError('invalid pressure recording or sequence gap')
    source = json.loads((firmware/'SOURCE_MANIFEST.json').read_text())['input_sha256'][:16]
    # ESP.getEfuseMac() places the first printed octet in the low byte.
    device = int.from_bytes(bytes.fromhex(station['unit'].replace(':', '')), 'little')
    if (installed_boot in (station['before_boot'], station['after_boot'])
            or state.identity is None or state.identity[:3] != (7, 2, source)
            or state.binding is None or state.binding[:2] !=
            (f'{device:016x}', installed_boot.lower())):
        raise ValueError('pressure source, board, MAC or boot mismatch')
    if any(t<header['mono_us'] for t in times):
        raise ValueError('pressure publication before mount')
    if set(selected.groups) != times:
        raise ValueError('missing pressure publication')
    revision = None
    for stamp, (cal, oil) in selected.groups.items():
        if (not cal or not oil['calibration_snapshot'] or not cal['ready']
                or cal['mono_us'] > stamp or cal['pressure_points'] != 0
                or cal['calibration_crc32'].upper() != station['crc']
                or abs(cal['ratio_0_psi']-.1) > 5e-8 or abs(cal['ratio_150_psi']-.9) > 5e-8):
            raise ValueError('pressure calibration mismatch')
        for field, channel in [('signal', 'SIG'), ('excitation', 'EXC')]:
            mapping = cal[field]
            values = mapping['adc_V'] + mapping['connector_V'] + [mapping['max_error_V']]
            # CAL SHOW prints six decimals. GR1 retains the firmware floats.
            if any(abs(a-b) > 0.00000051 for a,b in zip(values, station['parsed'][channel], strict=True)):
                raise ValueError('pressure map mismatch')
        if 'inputs' not in oil or oil['fault_bits'] or oil['psi'] is None:
            raise ValueError('missing pressure group or logger fault')
        j,w = oil['inputs'], oil['filter']
        # J contains the RAM revision since boot. CAL SHOW reports the
        # persistent calibration counter, so those are different identifiers.
        if not j['calibration_revision'] or revision not in (None, j['calibration_revision']):
            raise ValueError('changed pressure revision')
        revision = j['calibration_revision']
        if (j['signal_us'] is None or j['reference_us'] is None
                or j['mono_us']-j['signal_us'] > 10000
                or j['mono_us']-j['reference_us'] > 25000
                or not 0 <= w['signal_code'] < 32767 or w['reference_code'] <= 0
                or w['alpha'] != .5 or w['raw_psi'] is None or not 0 <= w['raw_psi'] <= 150):
            raise ValueError('invalid pressure inputs or filter')
        # The first valid sample initializes the filter. Allow rounding
        # of W to millipsi and O to tenths. Subsequent intermediate 10 ms
        # calculations need not have been published at the 20 ms rate.
        # Even without an intermediate history a 50% update from any
        # valid previous state (0..150 psi) must lie in this interval.
        if not .5*w['raw_psi']-.050501 <= oil['psi'] <= .5*w['raw_psi']+75.050501:
            raise ValueError('unreachable pressure filter output')
        if j['filter_reset'] and abs(w['raw_psi']-oil['psi']) > .050501:
            raise ValueError('pressure initialization')
    return {stamp: group[1] for stamp, group in selected.groups.items()}
