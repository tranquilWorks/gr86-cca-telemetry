"""LM5013-Q1 absolute feedback limits, independent divider limits and switched-bank states."""
from concurrent.futures import ProcessPoolExecutor
from itertools import product

from power_transient import simulate


def one(case):
    source, reference, path, excitation_input_f = case
    ratio = .999 / 1.001 if reference < 1.2 else 1.001 / .999
    v = simulate(source, .85, .00475, .5, 5e-9, initial=.60, bulk_path=path,
                 reference_v=reference, divider_scale=ratio, excitation_input_f=excitation_input_f)
    return dict(source_V=source, reference_V=reference, ratio_scale=ratio, enabled_bank_ohm=path,
                step_min_V=v[2], settled_min_V=v[3], settled_max_V=v[4], restart_min_V=v[5],
                peak_coil_A=v[7], unload_max_V=v[14],
                active_step_within_4p90_to_5p10=v[2] >= 4.90 and v[14] <= 5.10)


def run(excitation_input_f=0.):
    with ProcessPoolExecutor(max_workers=4) as pool:
        return list(pool.map(one, product((8., 16.), (1.181, 1.218), (None, .15), (excitation_input_f,))))
