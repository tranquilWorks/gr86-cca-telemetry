"""Disconnected clock, held host and receive timing controls on the issued deck."""
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from hashlib import sha256
from itertools import product
from math import isclose
from pathlib import Path
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE.parent))
import clock_cut as cut
import clock_receiver as rx

# A source resistor and a hypothetical second resistor between the
# common terminal of U806 and J801. 0.01 ohm is an idealized bridge.
SPLITS = ((47., 0.), (47., 27.), (33., 39.), (39., 39.),
          (33., 33.), (39., 33.), (36., 43.))
MOVED = ((47., 0.), (.01, 47.), (33., 39.))
STUBS = (2., 6., 12., 25.82961318, 40.)
STATIC = ('static-H', 'static-L')


def cut_plan():
    """Return fully specified independent cases, including the unmodified path."""
    def case(label, stub, source, damp, move, phase, gap, **kw):
        param = cut.complete(dict(source=source, damp=damp, move=move,
                                 phase=phase, gap=gap, **kw))
        return label, stub, param
    for source, damp in SPLITS:
        for gap, (direction, phase) in product((0., 30.),
                (('fall', 3.), ('fall', .5), ('rise', .5), ('rise', 3.),
                 ('fall', 2.5), ('fall', 3.5))):
            yield case('opposed', None, source, damp, direction, phase, gap)
        for phase in (3., .5):
            yield case('coasting', None, source, damp, 'fall', phase, 30.,
                       uA=0., transfer=0.)
        for gap, direction in product((0., 30., 73.), ('H', 'L')):
            # First test an opening during a high or low plateau, still
            # followed by normal traffic. Then hold the level for all 100 ns.
            yield case('plateau', None, source, damp, direction, 0., gap)
            yield case('static-' + direction, None, source, damp, direction, 0., gap)
    for stub, gap, (source, damp), (direction, phase) in product(
            STUBS, (0., 30.), MOVED,
            (('fall', 3.), ('fall', .5), ('rise', 3.), ('rise', .5))):
        yield case('shift', stub, source, damp, direction, phase, gap)


def held_plan():
    # Refine plateau results at 30 ns, then change the make slope,
    # leg capacitance and loss one at a time. No applied charge kick.
    for source, damp in ((47.,0.), (47.,27.), (33.,39.), (36.,43.)):
        for variant in (
                dict(ps=2.5), dict(ps=1.25), dict(ps=2.5, method='trap'),
                dict(ps=2.5, transfer=0., uA=0.), dict(ps=2.5, loss=5.),
                dict(ps=2.5, leg_pf=.1), dict(ps=2.5, leg_pf=1.5),
                dict(ps=2.5, leg_pf=5.), dict(ps=2.5, delay=.1),
                dict(ps=2.5, delay=1.), dict(ps=2.5, delay=2.5),
                dict(ps=2.5, delay=4.5)):
            param = cut.complete(dict(source=source, damp=damp, move='H',
                                      phase=0., gap=30., **variant))
            yield 'static-H', None, param


def timing_plan():
    for (source, damp), witness, loading, step in product(
            SPLITS, (0, 1), ('as_loaded', 'same_total'), (2.5, 1.25)):
        yield source, damp, witness, loading, step


@lru_cache(None)
def layout(stub):
    head, link, card = cut.topology()
    assert isclose(card[0], STUBS[3], abs_tol=1e-7)
    if stub is None:
        return [head, link, card]
    # This pressure redistributes *copper*, including pad-side stubs.
    # The line-cut experiment does not remove any length or shunt.
    # Retain via count and plate capacitance on their original segments.
    ratio = stub / card[0]
    proposed = [head,
        (link[0] + card[0] - stub, link[1] + card[1] * (1. - ratio), *link[2:]),
        (stub, card[1] * ratio, *card[2:])]
    assert all(a > 0. and b > 0. for a,b,_,_ in proposed)
    for col in range(4):
        assert isclose(sum(x[col] for x in proposed),
                       sum(x[col] for x in (head, link, card)))
    return proposed


def solve_cut(job, write_wave=True):
    """Use the parent's complete handover circuit and metrics without modifying files."""
    label, stub, param = job
    path = layout(stub)
    with patch.object(cut, 'topology', lambda: path):
        deck, stop, level = cut.circuit(**param)
    if label in STATIC:
        old, = [s for s in deck.splitlines() if s.startswith('Vref ')]
        assert old.startswith(f'Vref ref 0 pulse({level} ')
        assert level == (param['v'] if label == 'static-H' else 0.)
        deck = deck.replace(old + '\n', f'Vref ref 0 {level}\n')
    digest = sha256(deck.encode()).hexdigest()
    fields = dict(series=label, link_mm=path[1][0], stub_mm=path[2][0],
                  link_pF=path[1][1], stub_pF=path[2][1], **param)
    if not write_wave:
        return dict(**fields, deck=digest)
    # Each task owns a separate worker process. Reuse cut.simulate for
    # its edge and threshold interpolation, convergence and step checks.
    def selected(**spec):
        assert spec == param
        return deck, stop, level
    with patch.object(cut, 'circuit', selected):
        response = cut.simulate(param)
    assert response['deck'] == digest
    return dict(**fields, **response, status='HOLD')


def solve_timing(job):
    return rx.variant(*job)


def full(jobs):
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        first = list(pool.map(solve_cut, cut_plan()))
        more = list(pool.map(solve_timing, timing_plan()))
        held = list(pool.map(solve_cut, held_plan()))
    return first, more, held
