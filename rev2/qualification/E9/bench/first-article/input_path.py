"""F1 and D101 bounds shared by the restart screen and first-article inspection."""
from decimal import Decimal

def d101_ok(f1, drop, prior_gate, sense):
    """Use voltage bounds on this sample. A conducting gate alone is insufficient."""
    ceiling = Decimal('1.15') if f1 >= Decimal('12.5') or (prior_gate and sense) else Decimal('0.75')
    return 0 < f1 <= 16 and 0 < drop <= ceiling


def illustrative_return(case, load_edge, sense_lag_ms=3):
    """Synthetic final rise only. All times are ms relative to the end of the ramp.

    Replay the threshold model's gate edge. The assumed lag to SENSE exercises
    the transition and is not a bound on the hardware. A failed start has no
    gate or SENSE edge. Never synthesize measured evidence from these samples.
    """
    if load_edge not in ('sense','after_gate') or sense_lag_ms < 1:
        raise ValueError('invalid synthetic transition')
    target = Decimal(str(case['return_V']))
    rise = int(case['rise_ms'])
    gate = case['main_ms_from_ramp_end']
    gate = None if gate == '' else int(gate)
    last = 0 if gate is None else max(0, gate + sense_lag_ms)
    cold = Decimal(str(case['start_drop_V']))
    loaded = Decimal(str(case['loaded_drop_V']))
    for t in range(-rise, last+1):
        f1 = target + (target-6)*min(t,0)/rise
        conducting = gate is not None and t >= gate
        sense = conducting and t >= gate + sense_lag_ms
        load = sense or (load_edge == 'after_gate' and conducting and t > gate)
        yield t, f1, conducting, sense, loaded if load else cold
