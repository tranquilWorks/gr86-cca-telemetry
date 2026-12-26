"""A08 handoff interval arithmetic. Inputs are signed µV and ps on one timebase."""
from fractions import Fraction

# Bounded curvature in µV/ns² times ps², divided by K, is a bound
# on the deviation in µV from the line between the true endpoints.
K = 8_000_000
TAIL = 10_000_000
FIELDS = ("time_ps", "alignment_ps", "gap_ps", "socket_uv", "card_uv",
          "host_uv", "socket_uv_per_ns2", "card_uv_per_ns2", "host_uv_per_ns2")


def require(ok, message):
    if not ok:
        raise ValueError("A08 clock " + message)


def numbers(d, fields):
    require(type(d) is dict and d.keys() == set(fields) and
            all(type(v) is int and 0 < v <= 10**15 for v in d.values()),
            "positive integer qualification bounds")


def fraction(clock, rail):
    """A sampled ratio clipped to [1/4,5/8] without rounding."""
    if 4*clock <= rail:
        return 1, 4
    if 8*clock >= 5*rail:
        return 5, 8
    return clock, rail


class Rise:
    """Largest guaranteed rise for a single possible threshold among ordered samples.

    The caller establishes positive rail and nonoverlapping sample times. This
    witness can reject, but its absence cannot certify between-sample behavior.
    """
    def __init__(self):
        self.minimum = None
        self.best = (0, 1)
        self.pair = None

    def push(self, t, clock, rail, ec, er):
        if self.minimum is not None:
            a, b, start = self.minimum
            c, d = fraction(clock-ec, rail+er)
            n, scale = c*b-a*d, b*d
            if n*self.best[1] > self.best[0]*scale:
                self.best = n, scale
                self.pair = start, t, (a*d+c*b, 2*scale)
        a, b = fraction(clock+ec, rail-er)
        if self.minimum is None or a*self.minimum[1] < self.minimum[0]*b:
            self.minimum = a, b, t

    def report(self):
        if self.pair:
            a, b, ratio = self.pair
            return f"definite rise across possible threshold {Fraction(*ratio)} of rail, {a} to {b} ps"
        return ""


def falling(c0, c1, v0, v1, ec, ev, bc, bv):
    """Enclose X = clock - q·rail for every q in [1/4,5/8].

    Endpoint errors may have opposite signs in both channels. bc and bv
    are unsigned deviations scaled by K. The M·T/2 derivative error is
    multiplied by actual T before rounding T *up* to its worst length.
    """
    low = K*(max(4*c0-v0, 4*c1-v1)+4*ec+ev) + 4*bc+bv < 0
    high = K*(min(8*c0-5*v0, 8*c1-5*v1)-8*ec-5*ev) - 8*bc-5*bv > 0
    if low or high:
        return low, high, True
    # Negative at the two ends of an affine function of q implies
    # strictly negative at every possible receiver threshold fraction.
    dc = K*(c1-c0+2*ec) + 4*bc
    dv = K*(v0-v1+2*ev) + 4*bv
    return False, False, 4*dc+dv < 0 and 8*dc+5*dv < 0


def secants(prior, delta, error, dt, jitter, curvature):
    """Reject even locally impossible certificates. This cannot prove M."""
    # Enclose the previous and current chord slopes independently in µV/ps.
    lo, hi = delta-2*error, delta+2*error
    shortest, longest = dt-2*jitter, dt+2*jitter
    ld = shortest if lo < 0 else longest
    hd = shortest if hi > 0 else longest
    # Carry an outward-rounded enclosure of all possible endpoint
    # slopes, in 1/2,000,000 µV/ps. Inconsistent slow drift across
    # many nominally noisy adjacent chords cannot reset this state.
    bound = curvature*longest
    lower = lo*2_000_000//ld - bound
    upper = -((-hi*2_000_000)//hd) + bound
    valid = True
    if prior:
        a, b, c, d, span, old_lo, old_hi = prior
        # Averages of an M-Lipschitz derivative over adjacent intervals
        # differ by at most M times the distance between their midpoints.
        limit = curvature*(span+longest)
        valid = ((lo*d-c*ld)*2_000_000 <= limit*ld*d and
                 (a*hd-hi*b)*2_000_000 <= limit*hd*b)
        valid = valid and old_hi >= lower and old_lo <= upper
        lower = max(lower, old_lo-2*bound)
        upper = min(upper, old_hi+2*bound)
    return (lo, ld, hi, hd, longest, lower, upper), valid and lower <= upper


def bracket(d, limits, before, after, error):
    """Last demonstrably coupled and first demonstrably weakened observations."""
    numbers(limits, FIELDS)
    stamp = limits["time_ps"] + limits["alignment_ps"]
    station = 1000*(d["edge_err_ns"]+d["skew_ns"])
    require(stamp <= error and before+error < after-error, "first break bracket")
    start, end = before-error, after+error
    require(1000*d["arm_ns"]+station < start and
            end <= 1000*d["clock_open_ns"]+station and
            end-start <= 2*station, "first break order")
    require(d["clock_vil_ns"]*1000+station >= 1000*d["clock_open_ns"]-station,
            "VIL precedes opening")
    if d["host_turn"]:
        require(end-start <= 2*d["turn_err_ps"], "handoff localization")
    return start, end


def inspect(samples, d, speed, limits, marker, bands=None):
    """Consume the complete calibrated sequence once. No interpolated crossings."""
    start, end = bracket(d, limits, *marker)
    jitter = limits["time_ps"]
    stamp = jitter + limits["alignment_ps"]
    station = 1000*(d["edge_err_ns"]+d["skew_ns"])
    err = d["level_err_uv"]
    ec, ev, eh = (max(err, limits[k]) for k in ("socket_uv", "card_uv", "host_uv"))
    mc, mv = limits["socket_uv_per_ns2"], limits["card_uv_per_ns2"]
    mh = limits["host_uv_per_ns2"]
    direction = d["host_turn"]
    turn = d["turn_err_ps"]
    # Check the sign of the change during the bracketed upstream edge.
    left = end + d["turn_begin_ps"] + turn
    right = start + d["turn_end_ps"] - turn
    before = after = None
    approach = depart = None
    band_index = 0
    floor, upper = {10000:(99,101), 20000:(198,201)}[speed]
    overlap = False
    deadline = 1000*d["clock_vil_ns"] + station
    tail = 1000*d["bus_open_ns"] + station + TAIL
    watch = 1000*d["through_ns"] + station
    require(end <= deadline and deadline < tail <= watch, "incomplete parent span")
    rising = Rise()
    unresolved = None
    clock_slope = rail_slope = host_slope = None
    inconsistent = None
    prev = None
    safe_from = end
    last_low = False
    excursions = 0
    largest_gap = 0
    count = 0
    for t, c, v, host in samples:
        count += 1
        require(1000*d["start_ns"]-station <= t-stamp and t+stamp <= watch, "timestamp outside capture")
        require(eh <= host <= 3600000-eh, "host sample voltage")
        if t-stamp <= deadline:
            require(v+ev >= d["clock_supply_min_uv"]-err and
                    v-ev <= d["clock_supply_max_uv"]+err, "supply summary mismatch")
            require(c+ec >= d["clk_low_uv"]-err and c-ec <= d["clk_pin_high_uv"]+err and
                    c-v-ec-ev <= d["clk_over_uv"]+2*err, "clock summary mismatch")
        if t-stamp >= deadline:
            # Oppose both raw and summary errors. A declared clamp
            # margin impossible even on the sampled points is a conflict.
            require(v+ev-4*(c-ec) >= 4*d["vil_margin_uv"]-5*err, "VIL summary mismatch")
        if t-stamp >= 1000*d["clk_off_ns"]+station:
            require(c-ec <= d["off_clk_uv"]+err, "off summary mismatch")
        if bands:
            # U801 card-sag summaries are contemporaneous. Around a band
            # boundary allow either band when the time bounds overlap it.
            a, b = t-stamp-station, t+stamp+station
            while band_index < len(bands) and a > 1000*bands[band_index]["end_ns"]:
                band_index += 1
            if band_index < len(bands) and a >= 1000*bands[0]["start_ns"] and b <= 1000*bands[-1]["end_ns"]:
                overlap = True
                i = band_index
                while i < len(bands) and b >= 1000*bands[i]["start_ns"]:
                    if bands[i]["card_min_uv"]-err <= v+ev and v-ev <= bands[i]["card_max_uv"]+err:
                        break
                    i += 1
                else:
                    raise ValueError("A08 clock socket-sag summary mismatch")
        if prev is None:
            require(t+stamp <= start and (not direction or
                    t+stamp <= start+d["turn_begin_ps"]-turn), "missing prehistory")
        else:
            t0, c0, v0, h0 = prev
            width = t-t0+2*jitter
            require(2*jitter < t-t0 and width <= limits["gap_ps"], "aliased or unordered sample times")
            largest_gap = max(largest_gap, width)
            require(abs(host-h0)-2*eh <= (d["slew_mv_ns"]+d["slew_err_mv_ns"])*width,
                    "host slew summary mismatch")
            clock_slope, ok_c = secants(clock_slope, c-c0, ec, t-t0, jitter, mc)
            rail_slope, ok_v = secants(rail_slope, v-v0, ev, t-t0, jitter, mv)
            host_slope, ok_h = secants(host_slope,host-h0,eh,t-t0,jitter,mh)
            if (not ok_c or not ok_v or not ok_h) and inconsistent is None:
                inconsistent = t0
            square = width*width
            bc, bv = mc*square, mv*square
            require(K*(min(v0,v)-ev-2700000) >= bv and K*(3600000-ev-max(v0,v)) >= bv,
                    "unqualified local supply or partial power")
            require(K*(min(c0,c)-ec) >= bc and K*(3600000-ec-max(c0,c)) >= bc and
                    K*(300000-ec-ev-max(c0-v0,c-v)) >= bc+bv, "unresolved socket voltage envelope")
            if t+stamp >= start:
                low, high, certain = falling(c0,c,v0,v,ec,ev,bc,bv)
                if not low:
                    safe_from = max(safe_from, t+stamp)
                if not certain and unresolved is None:
                    unresolved = t0
                if t0-stamp <= end:
                    # A transition witness must also be moving in the
                    # asserted direction at every possible break instant.
                    if direction:
                        require(K*(direction*(host-h0)-2*eh)>4*mh*square,
                                "unproven host direction at first break")
                    elif d["host_rises"]>=floor:
                        hlow, hhigh, _ = falling(h0,host,v0,v,eh,ev,mh*square,bv)
                        require(hhigh if d["clk_open_high"] else hlow,
                                "unproven driven plateau at first break")
                    if d["clk_open_high"]:
                        require(high, "reported high not proven")
                    elif not direction:
                        require(low, "steady low not proven")
                if t+stamp >= 1000*d["clk_off_ns"]+station:
                    require(K*(300000-ec-max(c0,c)) >= bc, "late clock voltage")
        if t-stamp >= end:
            # Use only samples certainly after physical loss. The continuous
            # test above includes every interval that could straddle it.
            if v > ev:
                rising.push(t, c, v, ec, ev)
        state = -1 if 4*(host+eh)<v-ev else 1 if 8*(host-eh)>5*(v+ev) else 0
        if direction:
            if t+stamp < start+d["turn_begin_ps"]-turn:
                approach = state
            if t-stamp > end+d["turn_end_ps"]+turn and depart is None:
                depart = state
            # Use the first and last certain interior readings, not a
            # favorable pair selected after looking at the waveform.
            if t-stamp > left and t+stamp < start and before is None:
                before = direction*host
            if t-stamp > end and t+stamp < right:
                after = direction*host
        # A HOST challenge requires observable large swings in its window.
        # These comparative levels are not a host input switching model.
        if t-stamp >= end and t+stamp <= start+TAIL:
            if state == -1:
                last_low = True
            elif last_low and state == 1:
                excursions += 1
                last_low = False
        prev = t, c, v, host
    require(prev is not None and prev[0]-stamp >= tail, "short guarded clock tail")
    require(not bands or overlap, "no socket-sag overlap")
    if rising.pair:
        raise ValueError("A08 clock " + rising.report())
    require(inconsistent is None, f"curvature contradicted at {inconsistent} ps")
    require(unresolved is None, f"unresolved threshold interval at {unresolved} ps")
    require(safe_from <= deadline, "late or ambiguous sustained VIL")
    require(max(safe_from, 1000*d["clock_open_ns"]+station) >= 1000*d["clock_vil_ns"]-station,
            "VIL summary later than sustained low")
    elapsed = safe_from-(1000*d["clock_sel_ns"]-station)
    require(elapsed <= 80000, "selector to sustained VIL")
    if direction:
        require(approach == -direction and depart == direction and
                before is not None and after is not None and after-before > 2*eh,
                "host handoff direction")
    require(min(d["host_rises"],floor) <= excursions <= upper
            and (d["host_rises"] or not excursions), "host challenge coverage")
    return dict(samples=count, interval_ps=largest_gap, selector_to_low_ps=elapsed,
                tail_spare_ps=prev[0]-stamp-tail)
