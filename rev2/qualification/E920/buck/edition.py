"""Emit current extrema from both native width corners, including rejections."""
from collections import Counter
from pathlib import Path
import sys
from input_check import get,read,HERE,sha,require
import input_native as inputs
import shape_check,ft_check,ct_pair


def low(q,k):return min(float(r[k])for r in q if r[k])
def high(q,k):return max(float(r[k])for r in q if r[k])
def misses(q):return sum(r['conditional_screen']=='False'for r in q)


def render():
    geometry,=read(HERE.parent/'thermal/geometry-HOLD.csv')
    require(sha(HERE.parent/'cad/GR86_Rev1.kicad_pcb')==geometry['pcb_sha256'],'native revision')
    lines=['# U121 issued measurements from numerical runs · HOLD','',
        f"Native PCB SHA-256 `{geometry['pcb_sha256']}`. The normalized [K9 copper digest](../thermal/geometry-HOLD.csv) "
        f"is `{geometry['filled_K9_copper_sha256']}`. Compare [retained control results](CORE.md) separately.",
        '',
        'This report keeps the 90% and 80% width extractions separate. Every column uses its own extremum. '
        'The selected envelopes and assumptions are defined in [the engineering record](README.md). '
        'Counts represent deterministic tests and repeat some physical conditions. No production measurements are implied.',
        '',
        '## Physical transfer',
        '',
        '| Width | Study | Selected | Misses | Raw R128 mA | Inclusive mA | Cycle mA | SD mA | Write mA | IL A | P/A/S/T spare mV | X spare mV | Y spare mV |',
        '|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    allrows=[]
    extras=[]
    sharp=[]
    fitted=[]
    wear=[]
    adverse=[]
    storage=[]
    networks=[]
    budgets=[]
    for w,prefix in ((90,'pwm-'),(80,'pwm80-')):
        tables={k:get(k,prefix=prefix)for k in (*inputs.PROGRAMS,'shape','ft','network','budgets')}
        wear.extend(inputs.wear_check(get('wear',prefix=prefix)))
        networks.extend(tables['network'])
        budgets.extend(tables['budgets'])
        for name in (*inputs.PROGRAMS,'shape','ft'):
            batch=tables[name]
            if name=='ft':
                chosen=ft_check.fitted(batch)
                rejects=[q for q in batch if q['profile']=='ftPeak']
                fitted.extend(chosen)
            elif name=='shape':
                chosen=shape_check.check(batch)
                rejects=[q for q in batch if q['scope']=='unbounded']
                sharp.extend(rejects)
                extras.extend(chosen)
            else:
                chosen=[r for r in batch if inputs.installed_case(name,r)]
                rejects=[r for r in batch if not inputs.installed_case(name,r)]
                allrows.extend(chosen)
                if name=='storage':storage.extend(chosen)
            tag=f"[{name}]({prefix}{name}-HOLD.csv)"
            currents=' | '.join(f"{high(chosen,k)*1000:.4f}"for k in
                            ('raw128_A','inclusive128_A','cycle128_A','sd128_A','write128_A'))
            margins=' | '.join(f"{low(chosen,k):+.4f}"for k in
                            ('minimum_guard_mV','X_spare_mV','Y_spare_mV'))
            lines.append(f"| {w}% | {tag} | {len(chosen)} | {misses(chosen)} | {currents} | "
                         f"{high(chosen,'IL_high_A'):.7f} | {margins} |")
            if rejects:
                adverse.append(f"| {w}% | {tag} | {len(rejects)} | {misses(rejects)} | "
                  f"{low(rejects,'shunt_spare_mA'):+.4f} | {low(rejects,'winding_spare_mA'):+.4f} | "
                  f"{low(rejects,'minimum_guard_mV'):+.4f} |")
    require(len(allrows)==1320 and len(extras)==192 and not misses(allrows+extras),'primary envelope')
    require(len(fitted)==80 and not misses(fitted),'installed FT')
    q=allrows+extras+fitted
    lines.extend(['',
        f"The 1,320 core cases, 192 extra equal-charge cases and 80 production CT cases leave at least {low(q,'shunt_spare_mA'):+.5f} mA "
        f"to 930 mA, {low(q,'winding_spare_mA'):+.5f} mA to 1.25 A and {low(q,'minimum_guard_mV'):+.6f} mV on P/A/S/T. "
        f"The lowest demand X and Y are {low(q,'demand_minX'):.7f} and {low(q,'demand_minY'):.7f} V. "
        f"The minimum modeled off-time spare is {low(q,'minimum_effective_off_spare_ns'):+.3f} ns.",
        '',
        f"Y at U151 enable spans {low(q,'Y_enable_floor'):.7f}–{high(q,'Y_enable_ceiling'):.7f} V. "
        f"Minimum ramp and loaded Y are {low(q,'chargingFloor'):.7f} and {low(q,'serviceFloor'):.7f} V. "
        f"U403 minimum input is {low(q,'GPS_min'):.6f} V and U1401 minimum input is {low(q,'U1401_min'):.6f} V. "
        f"C162 reaches {high(q,'C162_peak_A'):.6f} A event peak and {high(q,'C162_write_RMS_A'):.6f} A write-window RMS. "
        'Confirm with all parasitics, component drift and fixture uncertainty.',
        '',
        '## Combined load and resistor ageing',
        '',
        f"The separate [nominal width](pwm-wear-HOLD.csv) and [80% width](pwm80-wear-HOLD.csv) screens "
        "hold 470 µA C162 leakage, 1 mA Y enable demand and 1 or 1.5 mA extra on U405. "
        "They cross both secondary frequency endpoints, logic plus 0 or 1 mA above the normal 3 mA "
        "allowance, minimum socket CT and a third attempt. "
        f"These {len(wear)} overload challenges leave {low(wear,'shunt_spare_mA'):+.5f} mA "
        f"at R128 and {low(wear,'minimum_guard_mV'):+.6f} mV at P/A/S/T. "
        "Keep 171 Ω and the current limits for acceptance.",
        '',
        '## Socket startup',
        '',
        f"With [C802 and C805](ft-life-HOLD.csv) between 9.212 and 9.588 nF combined, "
        f"the 80 FT tests include a 1 ms delay to stable power and two full-discharge retries. "
        f"The slowest host ramp is {high(fitted,'host_ms'):.5f} ms against 35 ms. "
        f"The smallest valid dwell is {low(fitted,'dwell_ms'):.5f} ms against 20 ms. "
        f"The largest charge current is {high(fitted,'rush_mA'):.5f} mA and R128 retains "
        f"{low(fitted,'shunt_spare_mA'):+.5f} mA of margin. "
        'The 16 front-loaded triple-current controls appear in the rejection table. '
        'The older ±6% CT cases remain independently calculated in the core and additional tables. '
        'Confirm the capacitance after ageing, the actual U801 waveform and the '
        '[host timing](ft-ramp-HOLD.csv) with card, voltage, temperature and measurement allowance.',
        '',
        '## Additional socket charge cases',
        '',
        '| Fastest coefficient in mV/µs × pF | Rows | Charge peak mA | Fastest host ms | Slowest host ms | Least dwell ms | R128 spare mA | Misses |',
        '|---:|---:|---:|---:|---:|---:|---:|---:|'])
    for sr in sorted({float(r['SRON_bound'])for r in extras+sharp}):
        group=[r for r in extras+sharp if float(r['SRON_bound'])==sr]
        lines.append(f"| {sr:g} | {len(group)} | {high(group,'rush_mA'):.4f} | {low(group,'host_ms'):.4f} | "
                 f"{high(group,'host_ms'):.4f} | {low(group,'dwell_ms'):.4f} | "
                 f"{low(group,'shunt_spare_mA'):+.4f} | {misses(group)} |")
    lines.extend(['',
        'The 3800 and 4600 rate groups probe twice the typical 3.6 and 5 V coefficient, respectively. '
        'Higher rates are deliberate adverse controls. The table includes late and central charge concentration.',
        '',
        '## Retained additional cases',
        '',
        'Miss counts here use the transfer decision. A case can stay under 930 mA and fail its independent timing or component constraint.',
        '',
        '| Width | Study | Extra rows | Transfer misses | R128 spare mA | Winding spare mA | P/A/S/T spare mV |',
        '|---:|---|---:|---:|---:|---:|---:|',*adverse,
        '',
        '## Stability and route envelope',
        '',
        '| Loop sweep | Rows | Misses | Phase min ° | Clockwise gain min dB | Crossover max fraction |',
        '|---|---:|---:|---:|---:|---:|'])
    for tag in sorted({r['stress']for r in networks}):
        z=[r for r in networks if r['stress']==tag]
        lines.append(f"| {tag} | {len(z)} | {sum(r['within']=='False'for r in z)} | {low(z,'PM_deg'):.5f} | "
                  f"{low(z,'clockwise_dB'):.5f} | {high(z,'fc_over_fsw'):.6f} |")
    lines.extend(['','| Native path | Unit | Minimum | Maximum | Smallest spare | Misses |',
                  '|---|---|---:|---:|---:|---:|'])
    for path in dict.fromkeys(r['path']for r in budgets):
        z=[r for r in budgets if r['path']==path]
        lines.append(f"| {path} | {z[0]['unit']} | {low(z,'value'):.6f} | {high(z,'value'):.6f} | "
                     f"{low(z,'spare'):+.6f} | {sum(r['within']=='False'for r in z)} |")
    lines.extend(['',
        'Measure the final paths, including solder, return and tolerance. The 0.94 Ω and 59 mΩ terms deliberately exceed the installation budgets. '
        'Do not infer enclosure, pulse, immunity, procurement or manufacturing approval from any numerical result.', ''])
    return '\n'.join(lines)


if __name__=='__main__':
    result=render()
    file=HERE/'issued-HOLD.md'
    if sys.argv[1:]==['--write']:file.write_text(result)
    require(file.read_text()==result,'issued margins changed')
