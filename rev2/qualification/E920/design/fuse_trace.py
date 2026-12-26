"""Independent A01 current reconstruction. Read-only. Never a lot disposition.

Input is an original, simultaneous current export in ns and microamps.
Piecewise-linear interpolation is explicit. Include any unobserved energy,
analog bandwidth and timebase uncertainties in the calibrated error budget.
"""
from argparse import ArgumentParser
from array import array
from fractions import Fraction
from hashlib import sha256
import json
from math import isqrt
from pathlib import Path
import re

CHANNELS = ('F1', 'F101', 'F1101')
PEAK = dict(zip(CHANNELS, (1800000, 800000, 900000)))
HOT = dict(zip(CHANNELS, (1800000, 600000, 750000)))
W = 100_000_000
HEADER = b't_ns,F1_ua,F101_ua,F1101_ua'
INT = re.compile(rb'-?(?:0|[1-9][0-9]{0,15})')


def require(test, detail):
    if not test:
        raise ValueError(detail)


def decode(lines):
    # An original export, rather than selected samples copied from a plot.
    require(next(lines, b'').rstrip(b'\r\n') == HEADER, 'trace header')
    cols = [array('q') for _ in range(4)]
    for no, raw in enumerate(lines, start=2):
        parts = raw.rstrip(b'\r\n').split(b',')
        require(len(parts) == 4 and all(INT.fullmatch(p) for p in parts), ('data', no))
        for column, number in zip(cols, parts):
            v = int(number)
            require(abs(v) <= 10**15, ('range', no))
            column.append(v)
        require(no == 2 or cols[0][-1] > cols[0][-2], ('time order', no))
    require(len(cols[0]) >= 2 and cols[0][-1]-cols[0][0] >= W, 'trace duration')
    return cols


def area(t, x, i):
    # All primitives are three times the integral, in uA^2 ns.
    a, b = x[i], x[i+1]
    return (a*a + a*b + b*b)*(t[i+1]-t[i])


def partial(t, x, i, n, d):
    # Return numerator, denominator up to exact rational time n/d.
    span = t[i+1]-t[i]
    u = n - d*t[i]
    if not u:
        return 0, 1
    if u == span*d:
        return area(t, x, i), 1
    a = x[i]*span*d
    b = a + (x[i+1]-x[i])*u
    return u*(a*a + a*b + b*b), d**3*span**2


def rolling(t, x, w=W):
    """Exact max sliding integral on a nonuniform, signed, linear trace.

    On each interval between knots at either end of the window, the
    derivative is right(t)^2-left(t)^2. Its two linear factors give all
    possible interior extrema, including opposite-polarity endpoints.
    """
    lo, stop = t[0], t[-1]-w
    require(w > 0 and stop >= lo, 'window')
    i = j = prefix_i = prefix_j = 0
    best, den, start = -1, 1, None

    def score(n, d):
        nonlocal best, den, start
        a, b = partial(t, x, i, n, d)
        c, f = partial(t, x, j, n+d*w, d)
        numer = (prefix_j-prefix_i)*b*f + c*b - a*f
        if numer*den > best*b*f:
            best, den, start = numer, b*f, (n, d)

    while True:
        while t[i+1] <= lo:
            prefix_i += area(t, x, i)
            i += 1
        while j+2 < len(t) and t[j+1] <= lo+w:
            prefix_j += area(t, x, j)
            j += 1
        score(lo, 1)
        if lo == stop:
            break
        hi = min(t[i+1], t[j+1]-w)
        di, dj = t[i+1]-t[i], t[j+1]-t[j]
        ai, aj = x[i+1]-x[i], x[j+1]-x[j]
        yi = x[i]*di + (lo-t[i])*ai
        yj = x[j]*dj + (lo+w-t[j])*aj
        for sign in (-1, 1):
            n = yi*dj + sign*yj*di
            d = -ai*dj - sign*aj*di
            if d < 0:
                n, d = -n, -d
            if 0 < n < d*(hi-lo):
                score(lo*d+n, d)
        lo = hi
    return Fraction(best, 3*den), Fraction(*start)


def nearest_rms(energy, span):
    q = energy / span
    floor = isqrt(q.numerator // q.denominator)
    return floor + int(4*q.numerator >= (2*floor+1)**2*q.denominator)


def reconstruct(data):
    t, src, main, screen = data
    result = dict(first_ns=t[0], last_ns=t[-1], samples=len(t),
                  max_interval_ns=max(b-a for a,b in zip(t, t[1:])),
                  worst_balance_ua=max(abs(a-b-c) for a,b,c in zip(src,main,screen)))
    seq = {}
    for name, x in zip(CHANNELS, data[1:], strict=True):
        energy = Fraction(sum(area(t,x,k) for k in range(len(t)-1)), 3)
        window, at = rolling(t,x)
        seq[name] = dict(peak_ua=max(abs(min(x)), abs(max(x))),
                         rms_ua=nearest_rms(energy, t[-1]-t[0]),
                         roll100_ua=nearest_rms(window, W), roll_start_ns=str(at),
                         ripple_pp_ua=max(x)-min(x), i2t_a2ns=round(energy/10**12))
    result['branches'] = seq
    return result


def compare(observed, window):
    """Compare raw integer results with one sealed A01 window.

    Recheck against *unrounded* integral limits separately in validate().
    """
    fields = window['samples']
    require(all(type(fields[k]) is int and fields[k] == observed[k]
                for k in ('first_ns', 'last_ns')), 'endpoints')
    require(type(fields['time_error_ns']) is int and fields['time_error_ns'] > 0 and
            observed['last_ns']-observed['first_ns'] >= W+2*fields['time_error_ns'], 'duration')
    b = window['branches']
    require(set(b) == set(CHANNELS), 'channels')
    for name, row in observed['branches'].items():
        stored = b[name]
        for k,v in row.items():
            if k == 'roll_start_ns':
                continue
            # Integer extrema are exact. Derived values permit one last count.
            tolerance = int(k in ('rms_ua', 'roll100_ua', 'i2t_a2ns'))
            require(type(stored[k]) is int and abs(v-stored[k]) <= tolerance, (name,k))
        require(type(stored['error_ua']) is int and stored['error_ua'] >= 10000,
                (name,'current error'))
    require(sum(r['error_ua'] for r in b.values()) >= observed['worst_balance_ua'],
            'RAW_12V current balance')


def hot_cycle(t, x, a, b):
    """Exact raw RMS for one complete interval, endpoints between samples OK."""
    from bisect import bisect_right
    require(type(a) is int and type(b) is int and t[0] <= a < b <= t[-1], 'cycle selection')
    def integral(q):
        i = min(len(t)-2, bisect_right(t, q)-1)
        return sum(area(t,x,k) for k in range(i)) + Fraction(*partial(t,x,i,q,1))
    return (integral(b) - integral(a)) / (3*(b-a))


def cover(t, a, z, u):
    require(all(type(v) is int for v in (a,z,u)) and u > 0 and
            t[0] <= a-u and a+u < z-u and z+u <= t[-1], 'uncertain endpoint coverage')


def hot_excess(t, x, a, z, u, ceiling):
    """Maximum integral of (current**2 - ceiling**2) through a complete cycle.

    Endpoint uncertainty is independent. The extrema of the primitive in
    each endpoint band occur at its ends or where |current| == ceiling.
    Return exact signed excess and the two witness times, in uA and ns units.
    """
    from bisect import bisect_right
    cover(t,a,z,u)
    require(type(ceiling) is int and ceiling > 0, 'current ceiling')
    square = ceiling**2

    def band(p):
        first = bisect_right(t,p-u)-1
        last = min(len(t)-2, bisect_right(t,p+u)-1)
        prefix = sum(area(t,x,k) for k in range(first))
        for j in range(first,last+1):
            delta = x[j+1]-x[j]
            points = [max(t[j],p-u), min(t[j+1],p+u)]
            if delta:
                for y in (ceiling, -ceiling):
                    at = t[j]+Fraction((y-x[j])*(t[j+1]-t[j]),delta)
                    if points[0] < at < points[1]:
                        points.append(at)
            for q in points:
                three = prefix + Fraction(*partial(t,x,j,q.numerator,q.denominator))
                yield three/3-square*q,q
            prefix += area(t,x,j)
    low, left = min(band(a))
    high, right = max(band(z))
    return high-low, left, right


def guarded_pulse(t, x, a, z, u, e):
    """Integral of (|current| + error)**2 over the widest possible pulse."""
    from bisect import bisect_right
    cover(t,a,z,u)
    require(type(e) is int and e >= 10000, 'pulse current uncertainty')
    lo, hi = a-u, z+u
    area_abs = Fraction()
    # Skip exact intermediate fractions on uninterrupted same-sign segments.
    whole = 0
    for i in range(bisect_right(t,lo)-1,min(len(t)-1,bisect_right(t,hi))):
        left,right = max(lo,t[i]),min(hi,t[i+1])
        if left==right:
            continue
        if left==t[i] and right==t[i+1] and x[i]*x[i+1]>=0:
            whole += (right-left)*(abs(x[i])+abs(x[i+1]))
            continue
        slope = Fraction(x[i+1]-x[i], t[i+1]-t[i])
        b,c = (x[i]+(q-t[i])*slope for q in (left,right))
        if b*c<0:
            area_abs += (right-left)*(b*b+c*c)/(2*(abs(b)+abs(c)))
        else:
            area_abs += (right-left)*(abs(b)+abs(c))/2
    area_abs += Fraction(whole,2)
    return (hi-lo)*(hot_cycle(t,x,lo,hi)+e**2)+2*e*area_abs


def validate(data, window, cycles=(), pulses=()):
    observed = reconstruct(data)
    compare(observed, window)
    t = data[0]
    for name, x in zip(CHANNELS, data[1:], strict=True):
        b = window['branches'][name]
        e, limit = b['error_ua'], b['hot_limit_ua']
        require(type(limit) is int and e < limit <= HOT[name], (name,'hot limit'))
        require(observed['branches'][name]['peak_ua']+e <= PEAK[name], (name,'peak'))
        require(sum(area(t,x,k) for k in range(len(t)-1))
                <= 3*(t[-1]-t[0])*(limit-e)**2, (name,'RMS'))
    observed['selected_cycles'] = []
    u = window['samples']['time_error_ns']
    for a, z in cycles:
        result = dict(first_ns=a,last_ns=z)
        cover(t,a,z,u)
        for name, x in zip(CHANNELS, data[1:], strict=True):
            b = window['branches'][name]
            q = hot_cycle(t,x,a,z)
            require(q <= (b['hot_limit_ua']-b['error_ua'])**2, (name,'cycle RMS'))
            require(type(b['hot_rms_ua']) is int and b['error_ua'] < b['hot_rms_ua'] <= b['peak_ua']
                    and b['hot_rms_ua']+b['error_ua'] <= b['hot_limit_ua']
                    and q <= (b['hot_rms_ua']+1)**2,
                    (name,'hot RMS receipt'))
            excess, left, right = hot_excess(t,x,a,z,u,b['hot_limit_ua']-b['error_ua'])
            require(excess <= 0, (name,'cycle boundary RMS',str(left),str(right)))
            result[name+'_ua'] = nearest_rms(q,1)
            result[name+'_excess_ua2ns'] = str(excess)
            result[name+'_excess_bounds_ns'] = [str(left),str(right)]
        observed['selected_cycles'].append(result)
    observed['selected_pulses'] = []
    for name, a, z in pulses:
        require(name in CHANNELS and all(r['branch']!=name for r in observed['selected_pulses']),
                'pulse channel')
        x = data[1+CHANNELS.index(name)]
        b = window['branches'][name]
        cover(t,a,z,u)
        base, error, maximum = (b[k] for k in ('pulse_a2ns','pulse_error_a2ns','pulse_limit_a2ns'))
        require(all(type(v) is int and v>0 for v in (base,error,maximum)), (name,'pulse units'))
        value = hot_cycle(t,x,a,z)*(z-a)/10**12
        upper = guarded_pulse(t,x,a,z,u,b['error_ua'])/10**12
        require(abs(value-base)<=1 and base <= b['i2t_a2ns'], (name,'pulse receipt'))
        require(upper <= base+error <= maximum, (name,'pulse guard'))
        observed['selected_pulses'].append(dict(branch=name,first_ns=a,last_ns=z,
            measured_a2ns=str(value),upper_a2ns=str(upper),margin_a2ns=str(maximum-upper)))
    return observed


def unique(pairs):
    require(len(dict(pairs)) == len(pairs), 'duplicate fields')
    return dict(pairs)


def readback(index, scope, cycles=(), pulses=()):
    # The index and scope must retain the A01 escrow filenames. No search
    # through adjacent folders or rewrites of raw instrument records.
    def content(path, suffix):
        require(path.is_file() and not path.is_symlink(), 'file')
        value = path.read_bytes()
        require(path.name == sha256(value).hexdigest()+suffix, 'escrow digest')
        return value
    import io
    require(index.parent==scope.parent and index.parent.resolve()==index.parent, 'one absolute escrow')
    summary = json.loads(content(index, '.json'), object_pairs_hook=unique)
    windows = summary['windows']
    require(type(windows) is list, 'windows')
    keys = [w['scope'] for w in windows]
    require(len(set(keys))==len(keys) and scope.stem in keys, 'window identity')
    slot = keys.index(scope.stem)
    window = windows[slot]
    owner = scope.with_suffix('.owner.json')
    require(owner.is_file() and not owner.is_symlink(), 'missing owner')
    tag = json.loads(owner.read_bytes(), object_pairs_hook=unique)
    require(type(tag) is dict and type(tag.get('slot')) is int and
            tag==dict(index=index.stem,step='A01',slot=slot), 'scope owner')
    data = decode(io.BytesIO(content(scope, '.scope')))
    return dict(scope=scope.stem, index=index.stem, phase=window['phase'], slot=slot,
                reconstructed=validate(data, window, cycles, pulses), disposition='HOLD')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('index', type=Path)
    parser.add_argument('scope', type=Path)
    parser.add_argument('--cycle', type=int, nargs=2, metavar=('START_NS','END_NS'),
                        action='append', default=[], help='compare a complete hot cycle with the receipt')
    parser.add_argument('--pulse', nargs=3, metavar=('CHANNEL','START_NS','END_NS'),
                        action='append', default=[], help='check a limiting pulse or train per branch')
    p = parser.parse_args()
    pulses = [(branch,int(a),int(z)) for branch,a,z in p.pulse]
    print(json.dumps(readback(p.index, p.scope, p.cycle, pulses), indent=2))
