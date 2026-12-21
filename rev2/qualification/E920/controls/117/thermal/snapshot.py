"""Generate the geometry-dependent section to prevent stale thermal claims."""
from common import require,HERE,read
from loads import fitted


def render(rows):
    def single(name,**fields):
        q=[r for r in rows[name] if all(str(r[k])==str(v)for k,v in fields.items())]
        require(len(q)==1,('snapshot',name,fields))
        return q[0]
    def data(key):return read(HERE/(key+'-HOLD.csv'))
    mesh=data('geometry')[0]
    top=data('artwork')
    crm=sum(float(r['surface_connected_mm2'])for r in top if r['site'].startswith('R165.'))
    left,right=[float(next(r['under_8x8_mm2']for r in top if r['site']==pin and r['layer']=='1'))
                for pin in ('D1111.1','D1111.2')]
    wire=max(float(r['self_mOhm'])for r in data('supply')if r['port']=='U1101.1')
    main=[r for r in rows['main'] if r['operating']]
    display=[r for r in rows['display'] if r['operating']]
    q=[r for r in rows['loaded'] if r['load_A']>.8 and r['eta']==.8 and r['F1_V']==12. and
       r['drop_V']==.72 and r['ripple_RMS_A']==.05 and r['stress']==1.65]
    base={k:min(r['reserve_on_floor_mA'] for r in q if r['peak_duty']==k)for k in (0.,.075)}
    nominal=min(r['reserve_on_floor_mA'] for r in q if r['load_A']<.9 and r['peak_duty']==.075)
    thermal=data('spread')
    sinks=data('sinks')
    def case(h,ref,scenario='fitted',model='strip'):
        return next(r for r in thermal if r['profile']==scenario and r['stack']=='7628B'
             and r['model']==model and r['grid_mm']=='0.5'and r['h_W_m2K']==str(h)and r['ref']==ref)
    def peak(h,ref,scenario='fitted',model='strip'):return float(case(h,ref,scenario,model)['peak_pad_at_60_C'])
    def diode(h,cool,share='0.5'):
        return next(r for r in sinks if r['profile']=='fitted'and r['D1111_V']=='1.15'and
             r['h_W_m2K']==str(h)and r['additional_W_K_each']==str(cool)and r['cathode_fraction']==share)
    def observe(h,ref):
        return single('temperature',h_W_m2K=h,ref=ref,profile='fitted',model='strip',grid='0.5',stack='7628B')
    def c162(h,duty):
        return max(r['estimated_part_C']for r in rows['capacitor']if r['ref']=='C162'and r['film']==h
                    and r['study']==duty and r['thermal_path_K_W']==100. and r['esr_mOhm']<=80.)
    lines=['# Native thermal snapshot · engineering HOLD','',
        'The [CAD fingerprint](geometry-HOLD.csv) covers '+str(mesh['traces'])+' traces, '+str(mesh['vias'])+
        ' vias and '+str(mesh['zones'])+' zones. See the [model and external requirements](README.md).',
        '', '## Input and branch margins','',
        f"* [Hot DC path](supply-HOLD.csv) from Q1103.3 to U1101.1 reaches {wire:.3f} mΩ.",
        f"* [Cold pickup](main-HOLD.csv) needs up to {max(r['pickup_V'] for r in main):.6f} V at the harness boundary. "
        f"Minimum local trip is {min(r['local_at_trip_V']for r in main):.4f} V. The 12 V worst-drop model leaves {min(r['at_F1_floor_V']for r in main):.5f} V.",
        f"* [Display turn-on](display-HOLD.csv) needs up to {max(r['turn_on_V']for r in display):.6f} V. "
        f"Remote floor {min(r['remote_V']for r in display):.4f} V, minimum rising UV gap {min(r['rising_gap_V']for r in display):.4f} V, "
        f"OV gap {min(r['overvoltage_gap_V']for r in display):.4f} V.",
        f"* [F101 RMS margin](loaded-HOLD.csv) at 12 V, 0.72 V rectifier, 80% conversion, 50 mA ripple and concurrent peak drops is "
        f"{base[0.]:+.3f} mA at sustained 930 mA, {base[.075]:+.3f} mA including an 800 mA input interval of 150 ms per two seconds, "
        f"and {nominal:+.3f} mA for the same pulse with {fitted()*1e3:.3f} mA fitted demand. This calculation cannot qualify repetition or clearing.",
        '', '## Heat-flow sensitivities','',
        f"At 60 °C ambient, {float(case(20,'U121')['source_W']):.3f} W simultaneous fitted stress, 0.5 mm grid and 7628B strip conduction. "
        'All temperatures are °C. U121 and U151 include typical junction-to-bottom paths. U201 is a pad probe and requires a separate air measurement. '
        'C162 includes 100 K/W additional local heating, up to 80 mΩ and the worst modeled write.',
        '', '| Film W/m²K | F101 | F1101 | D1111 lead | U121 | U121 spare to 43.4 K/W | U151 | U201 pad | C162 | C407 pad |',
        '|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for h in (5,10,20,35,60):
        values=[peak(h,'F101'),peak(h,'F1101'),peak(h,'D1111'),observe(h,'U121')['at_60_C'],
                observe(h,'U121')['U121_43p4_spare_K_W'],observe(h,'U151')['at_60_C'],peak(h,'U201'),
                c162(h,'write'),peak(h,'C407')]
        lines.append('| '+str(h)+' | '+' | '.join('—'if v is None else f'{v:.2f}' for v in values)+' |')
    lines.extend(['',
      f"At h = 20 the [D1111 model](sinks-HOLD.csv) permits {float(diode(20,0)['max_drop_at_60_V']):.3f} V "
      f"under equal terminal heat and the existing 100 °C lead gate, or {float(diode(35,0)['max_drop_at_60_V']):.3f} V at h = 35. "
      f"The lower-duty h = 20 lead proxy is {peak(20,'D1111','lower duty'):.2f} °C. "
      f"At full duty the alternate area interpolation gives {peak(20,'D1111',model='average'):.2f} °C. "
      f"The 0.1 W/K per-region supplemental path gives {100.-float(diode(20,.1)['lead_spare_K']):.2f} °C at equal split. "
      f"A 75% cathode share under that path gives {100.-float(diode(20,.1,'0.75')['lead_spare_K']):.2f} °C. Check the actual heat split and package.",
      '',
      f"Connected top copper occupies {left:.2f} and {right:.2f} mm² in the D1111 8 × 8 mm regions and "
      f"{crm:.2f} mm² in total on R165. The C162 event-peak-as-steady stress reaches "
      f"{c162(20,'held peak'):.2f} °C at h = 20 and {c162(10,'held peak'):.2f} °C at h = 10 against 105 °C. "
      f"Plated-barrel sensitivity at F1.3 is {peak(20,'F1'):.2f} °C around the rim versus "
      f"{peak(20,'F1',model='point barrel'):.2f} °C with all vertical wall conductance at one mesh site. "
      'The single-point control can strand heat on the far side of the hole. Check connector body, mating contacts and temperatures under simultaneous load.',
      '', 'Do not approve an enclosure or duty profile from this screen. Test the actual hot circuit, harness and cooling path with uncertainty included.', ''])
    return '\n'.join(lines)


def check(rows,write):
    dest=HERE/'snapshot-HOLD.md'
    text=render(rows)
    if write:dest.write_text(text)
    else:require(dest.read_text()==text,'snapshot changed')
