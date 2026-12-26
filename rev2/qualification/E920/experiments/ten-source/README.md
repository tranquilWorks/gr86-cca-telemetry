# Taiyo Yuden 10 µF mixed bank · unfitted · HOLD

**The proposed MCAST32MSB7106KPNA01 fits the screened body envelope. Factory supply and installed performance remain open.** Keep issue 256 unchanged. The [trial](../ten_native.py) replaces six 22 µF positions and adds nine 10 µF positions. C157 remains 22 µF. Public observations below date from 26 December 2026 UTC. This study requested, bought and reserved no parts. All 16 physical holds remain in force.

## Exact identity and factory route

[Taiyo Yuden](https://ds.yuden.co.jp/TYCOMPAS/or/detail?pn=MCAST32MSB7106KPNA01&u=M) lists mass production for the automotive body and infotainment grade, AEC-Q200 qualified, two-terminal standard construction, reflow, 10 µF ±10%, 25 V, X7R, −55 to +125 °C, JIS 3225 / EIA 1210. The manufacturer’s part-number sheet E14R02 pp. 1, 3 and 5 gives code P for a 178 mm reel at 4 mm pitch. Standard packing is 1,000 embossed. Require the exact reel label, lot trace and feeder dimensions. Do not assume a soft termination.

* **Global lead.** [Mouser 963-T32MSB7106KPNA01](https://www.mouser.com/en/ProductDetail/TAIYO-YUDEN/MCAST32MSB7106KPNA01?qs=bDnubaabCY9Sqdu1i7Pewg%3D%3D) lists this exact MPN as non-stocked, estimated 11 weeks for factory production, order minimum and increment one, factory pack 1,000. Mouser is on the [maker’s distributor list](https://www.yuden.co.jp/en/product/distributor/). [JLC describes Mouser as a Global channel](https://jlcpcb.com/blog/basics-of-electronic-devices-and-circuits). Use the exact MPN and Mouser SKU as lookup keys only. Retain `GLOBAL_UNCONFIRMED` with blank C-code until independently accepted.
* **Negative search control.** The [public JLC search](https://jlcpcb.com/parts/componentSearch?searchTxt=MCAST32MSB7106KPNA01), public index and maker stock lookup did not establish an exact stocked line. The [same search for the fitted 22 µF](https://jlcpcb.com/parts/componentSearch?searchTxt=MCAST32MSB7226KPNA01) also returned no results in the captured page despite [C5372271](https://jlcpcb.com/partdetail/C5372271). Search misses cannot establish absence. Confirm actual channel, orderability, allocation, dates, tape and automated SMT through [JLC Parts Manager](https://jlcpcb.com/features/global-sourcing-parts) before disposition.
* **Reject near matches.** [C6666420](https://jlcpcb.com/partdetail/C6666420) is [MCAST32MAB7106KPNB25](https://ds.yuden.co.jp/TYCOMPAS/or/detail?pn=MCAST32MAB7106KPNB25&u=M) with 2.80 mm maximum width and thickness. [C7301001](https://jlcpcb.com/partdetail/C7301001) is [X5R to +85 °C](https://ds.yuden.co.jp/TYCOMPAS/or/detail?pn=MCAST32MSB5106KPNA01&u=M). [C386097](https://jlcpcb.com/partdetail/C386097) identifies TMK325B7106KN-TR. Even the correct old code TMK325B7106KMHP also appears on the [different A1J suffix](https://ds.yuden.co.jp/TYCOMPAS/or/detail?pn=MCAST32MSB7106KPNA1J&u=M).

### Public price screen in USD

Each 25-board setup needs 375 new parts and 125 retained 22 µF parts. Compare the Mouser breaks above with the existing [JLC observation](../../factory/public-20261226-HOLD.csv) and [intake ledger](../../factory/intake-20261226-HOLD.csv) for C5372271. These are component-only comparisons across different channels, before losses for two setups, fees, freight or taxes. JLC price, stock and pooling remain unconfirmed.

| Two builds of 25 | 10 µF purchase model | Retained 22 µF purchase model | Total |
|---|---:|---:|---:|
| Issued population, 11 per board | — | 550 × 0.2187 | 120.285 |
| Mixed, bought separately | 2 × 375 × 0.406 | 2 × 125 × 0.2469 | 366.225 |
| Mixed, common cut quantity | 750 × 0.353 | 250 × 0.2187 | 319.425 |
| Mixed, common factory reel | 1,000 × 0.204 | 250 × 0.2187 | 258.675 |

The reel saves $60.75 against the 750-piece column and leaves 250 gross pieces before losses. Even that case adds $138.39 over the issued quantity screen. [JLC terms](https://jlcpcb.com/help/article/global-sourcing-parts-order-terms-conditions) allow multiple batches, require assembly review and limit mixing routes for one MPN in a build. Keep both allocations and attrition explicit. Verify shelf history through the second build. The maker’s Precautions E14R02 p. 6 calls for packaging and mounting rechecks beyond six months from delivery and solderability checks beyond one year. No direct purchase, consignment or owner operation is assumed.

## C157 and the factory drawing

Open [10 µF](https://ds.yuden.co.jp/TYCOMPAS/or/detail?pn=MCAST32MSB7106KPNA01&u=M) and [22 µF](https://ds.yuden.co.jp/TYCOMPAS/or/detail?pn=MCAST32MSB7226KPNA01&u=M) separately and choose **Land Pattern (DXF)** from each page in the same browser session. Both original AC1032 files are byte-identical. Copper is on `L1`, mask openings on `Resist`. No paste layer is supplied. Compare the [issued pattern](../../cad/libraries/RevB.pretty/C_1210_3225Metric.kicad_mod), [C157 on the board](../../cad/GR86_Rev1.kicad_pcb) at (36.2, 22.0) rear, and [stencil](../../factory/stencil-HOLD.csv). Dimensions below are mm in the part frame. Pad length follows the terminal axis.

| Geometry | Size of each opening or pad | Centre distance from origin | Inner gap | Outside span |
|---|---:|---:|---:|---:|
| Maker Cu, rectangles 14D / 14E | 1.000 × 2.500 | 1.500 | 2.000 | 4.000 |
| Maker resist, rectangles 153 / 154 | 1.100 × 2.600 | 1.500 | 1.900 | 4.100 |
| Issued C157 Cu, mask and paste, rounded R≈0.250 | 1.150 × 2.700 | 1.475 | 1.800 | 4.100 |

C157 extends copper 0.100 farther in and 0.050 farther out on each end. The maker’s generic [reflow examples](https://www.yuden.co.jp/en/product/support/pdf_spice_spara/upload/c_mlcc_prec_e.pdf#page=1), also in Precautions E14R02 p. 1, give 3225 gap 1.80–2.70, length 1.00–1.50 and width 1.80–3.30. C157 sits at the example’s minimum gap. A hypothetical 25 µm copper growth per side would give 1.75 at C157 and 1.95 on the proposed land. Obtain agreement on actual copper, mask and paste. These example ranges do not certify a finished tolerance.

The [trial film check](../ten_read.py) uses the maker’s copper dimensions, 0.050 mask expansion with rounded outer corners, and assumed rectangular 1:1 print. Compared with the square-corner resist drawing, each expanded opening loses about 0.00235 mm² at its corners. The two trial paste cuts per part total 5.000 mm² against 6.10266 at C157, a reduction of 18.07% at equal foil thickness. At 120 µm the rectangular opening gives area ratio 2.97619. A 3 µm inset on each edge gives 2.96139, compared with C157’s measured-film calculation of 3.48132. Area ratio alone cannot determine delivered volume, fillet or retention. Preserve the tighter [registration and stencil terms](../../factory/RFQ.md). For the 0.075 × 0.100 contact patch at 2° yaw the axial displacement bounds are 0.371189 trial and [0.471189 C157](../../checks/contact-HOLD.csv). With 0.100 mm total displacement against each of copper, mask and print, the trial retains 0.271189 mm geometrically.

### Maximum body and second pass

The exact manufacturer pages give L 3.20 ±0.30, W and T 2.50 ±0.20, terminal wrap 0.60 ±0.30 mm. Both manufacturer STEP files are identical and depict **3.20 × 2.50 × 2.70**. Use **3.50 × 2.70 × 2.70** for clearance. The [15-site readback](clearance-HOLD.csv) uses the local review solids and [continuous swept bounds](../../factory/body_screen.py). Among 3,273 unique same-face pairs involving these parts, the limiting C155–L151 gap goes from 0.555 to 0.179698 mm with independent ±0.100 mm per axis and ±2° yaw. The coarser all-direction bound leaves 0.026912 mm. Among added sites C182–C183 limits at 0.319454 mm swept. C157–R153 reproduces [1.088171 mm](../../factory/landmarks-HOLD.csv). This is a body screen only. Verify actual tooling, standoff, rear support and strain. In particular C213/C215 and C214/C216 occupy matching front/rear coordinates.

Rear C155, C156, C182, C183, C215 and C216 experience two reflow cycles. Nine other 10 µF sites run on the front. Follow the [assembly order](../../factory/process-HOLD.csv) and stricter board limits. The maker’s Precautions E14R02 pp. 4–5 recommends 1–3 N static nozzle force with backing, at most 130 °C solder-to-component difference for 3225 and two reflows. A 2.70 mm part falls in the **250 °C** peak class. The profile shows 150–200 °C for 60–120 s preheat, 60–150 s at or above 217 °C, maximum rise/fall rates of 3/6 °C per second and an eight-minute maximum from 25 °C to peak. Check actual fillets against one third to one half of body thickness and qualify inverted retention, flex, cracking and repeated reflow on the proposed copper. No wave or additional repair pass.

## Electrical evidence and a count-preserving placement fault

* [Maker ripple guidance](https://www.yuden.co.jp/en/product/support/useful/faq/mlcc/) gives no fixed permissible RMS current for MLCCs. Keep ambient plus self-heating within +125 °C, including other heat sources and uncertainty. The exact 10 µF Characteristics Data 23QA09 ripple plot crosses 10 °C rise near **1.12, 2.40 and 2.70 A RMS** at 10 kHz, 100 kHz and 1 MHz respectively. These are readings at the log-axis midpoint on the reference chart with a 25 ±2 °C test ambient. Do not turn them into branch ratings or divide current equally among parts. At +125 °C local ambient the temperature budget leaves zero positive rise. Measure individual current sharing, frequency content, temperature and combined DC plus excursion voltage against 25 V.
* The maker’s Reliability Data E14R02 p. 2 separates 10 µF (1 kHz ±10%) from 22 µF (120 ±10 Hz) for the class 2 reference measurement with no bias after conditioning. Confirm the specified AC amplitude and delivered limits per MPN. Record the actual thermal and aging history separately from those reference tests. [Biased small-signal evidence](../ten-HOLD.csv) cannot certify large-signal charge or service-life retention.
* The [mixed-bank floors](../ten-floor-HOLD.csv) need at least **84.021%** retention in the limiting row after the modeled initial tolerance. At 85% retention the lowest margins over 53 / 38 / 12 µF are +0.618 / +4.740 / +0.625 µF. All three minima turn negative at 70%. [Launch screens](../ten-charge-HOLD.csv) preserve −31.2 µF relative to the independent 235 µF ceiling in the 266.2 µF pressure case. Even though that case leaves +4.105 mA at 1.5 ms against 930 mA, it misses by 287.73 mA at 1 ms. Verify the actual Q(V), ramp, damping, storage switch and thermal extremes before any disposition.

**Adverse control.** Exchange rear C157 (22 µF) with rear C215 (10 µF). The totals by side and MPN still match. At −55 °C, 3.46 V and 100 kHz, the [trial](../ten.py) with 0.90 initial and 0.85 retained factors loses 0.765 × (12.44247661 − 8.228695936) = 3.223542 µF locally. Local and remote totals move from 53.617841 / 42.740277 to 50.394299 / 45.963819 µF. **The arithmetic sum stays 96.358118 µF, yet the local bank misses by 2.605701 µF.** Fifteen of 42 temperature/frequency rows fail the local floor. Omitting one 10 µF instead produces 22 local, 15 remote or 42 socket misses in their respective tests. Require feeder-to-reference tracing, value verification and separate bank measurements. Gross counts, appearance and a lumped sum cannot close this fault.

## Optional local checks

These checks consume existing files and give no release credit. The vendor downloads remain external. The two product pages above also expose the Dimensions image, 3D model, Precautions, Characteristics Data, Reliability Data and Part Number sheet. If a download differs, establish whether the drawing or product has changed first.

<details>
<summary>Original drawing hashes and exact copper and resist vertices</summary>

| Manufacturer file | SHA-256 of original download |
|---|---|
| Land DXF, both 99,855 bytes | `8e1fc6f96e63551d0bb5eefedce7a941d60653e07af571a18c1825e75d5604bd` |
| STEP, both 21,171 bytes | `32f681d818b20de075cba4bb059dd7fc82fe27ee3e7147ae3f9fac5311de96a3` |
| 10 µF Characteristics Data | `3a8aaf9c6a98689af32944534fd7d61f0879613360573db8aa8cc68c6d44cb76` |
| 10 µF Precautions | `55d6ac3b16a6c8a55036aa970a7687aea88ed22b1af591de51f5a36f4c5367ef` |

Use the two original downloads as `TEN_DXF` and `TWENTYTWO_DXF`. Preserve the file bytes and line endings.

```sh
python3 -B - "$TEN_DXF" "$TWENTYTWO_DXF" <<'PY'
from pathlib import Path
from hashlib import sha256
from itertools import product
import sys
a,b = map(Path,sys.argv[1:])
data = a.read_bytes()
assert __debug__ and data == b.read_bytes() and len(data) == 99855
assert sha256(data).hexdigest() == '8e1fc6f96e63551d0bb5eefedce7a941d60653e07af571a18c1825e75d5604bd'
raw = [v.strip() for v in data.decode('latin1').splitlines()]
pairs = list(zip(map(int,raw[::2]),raw[1::2]))
assert pairs[pairs.index((9,'$INSUNITS'))+1] == (70,'4')
i = pairs.index((2,'ENTITIES'))
j = pairs.index((0,'ENDSEC'),i)
for h,layer,x,y in [('14D','L1',(-2,-1),1.25),('14E','L1',(1,2),1.25),
                    ('153','Resist',(-2.05,-.95),1.30),('154','Resist',(.95,2.05),1.30)]:
    k = pairs.index((5,h),i,j)
    assert pairs[k-1] == (0,'LWPOLYLINE')
    poly = pairs[k:k+16]
    assert (8,layer) in poly and (70,'1') in poly and (90,'4') in poly
    coords = [[round(float(v),8) for code,v in poly if code==c] for c in (10,20)]
    assert set(zip(*coords)) == set(product(x,(-y,y)))
print('Both original DXFs match. Copper and resist in mm, HOLD')
PY
```

</details>

<details>
<summary>Exchange and omission controls</summary>

From the issue directory use the [bank replay](../ten.py) to verify the floor table first.

```sh
python3 -B - <<'PY'
import csv
from pathlib import Path
rows = list(csv.DictReader(Path('experiments/ten-floor-HOLD.csv').read_text().splitlines()))
r = [x for x in rows if float(x['age']) == .85]
assert __debug__ and len(r) == len({(x['degC'],x['Hz']) for x in r}) == 42
def ten(x):
    return .9*.85*float(x['ten_uF'])
def loss(x):
    return .9*.85*float(x['twentytwo_uF'])-ten(x)
def swapped(x):
    return float(x['local_uF'])-loss(x),float(x['remote_uF'])+loss(x)
assert sum(swapped(x)[0]<53 for x in r) == 15
assert [sum(float(x[b+'_spare_uF'])<ten(x) for x in r)
        for b in ('local','remote','socket')] == [22,15,42]
x, = [x for x in r if (x['degC'],x['Hz']) == ('-55','100000')]
assert [round(q,6) for q in swapped(x)] == [50.394299,45.963819]
assert abs(sum(swapped(x))-float(x['local_uF'])-float(x['remote_uF']))<1e-9
print('Count-preserving swap and three omissions retained, HOLD')
PY
```

</details>

<details>
<summary>Independent maximum-body projection on the disposable mixed layout</summary>

From the issue directory use the existing CAM interpreter. Set `TEN_TRIAL` to the completed scratch directory produced by [ten_stage.py](../ten_stage.py). This check uses that trial’s fitted 460 body positions, with mounted planes projected to a common top view. Native Y is negated only for projection. Each CSV row gives all three distances to the neighbour controlling the swept gap. The all-direction bound independently debits both parts by √2 × 0.100 mm plus the maximum rotational chord at their outermost radii. The swept construction includes the half-degree sampling sagitta. Neither calculation certifies different faces against tooling.

```sh
"$CAM" -B - "$TEN_TRIAL" <<'PY'
import csv, io, json, math, re, sys
from pathlib import Path
sys.path.insert(0, 'factory')
import model_check as M
import body_screen as B
assert __debug__
trial = Path(sys.argv[1])
fp = json.loads((trial/'evidence/board.json').read_bytes())['fp']
parts = json.loads((trial/'parts.json').read_bytes())
old = {r['ref'] for r in csv.DictReader(Path('factory/landmarks-HOLD.csv').read_text().splitlines())}
ten = {k for k,p in parts.items() if p.get('MPN') == 'MCAST32MSB7106KPNA01'}
assert (len(old),len(ten),len(old|ten)) == (451,15,460)
sites, boxes = {}, {}
for chunk in (trial/'cad/GR86_Rev1.kicad_pcb').read_text().split('\n\t(footprint "')[1:]:
    k = re.search(r'\(property "Reference" "([^"]+)"',chunk)[1]
    if k not in old|ten:
        continue
    models = [Path(n).name for n in re.findall(r'\(model\s+"([^"]+)"',chunk)]
    assert models and k not in sites and not parts[k]['dnp']
    if k in ten:
        assert models == ['REVIEW_E920_C_1210_3225Metric.step']
    for n in models:
        if Path(n).stem in boxes:
            continue
        data = (trial/'cad/models'/n).read_bytes()
        assert data == (Path('cad/models')/n).read_bytes()
        db = dict(re.findall(r'^#(\d+)\s*=\s*([^;]*);',data.decode(),re.M))
        ids = re.findall(r'VERTEX_POINT\([^#]*#(\d+)',data.decode())
        boxes[Path(n).stem] = M.bounds({M.xyz(db[i]) for i in ids})
    x,y = fp[k]['xy']
    a = math.radians(fp[k]['angle'])
    z = {0:1,5:-1}[fp[k]['l']]
    sites[k] = dict(ref=k,face='F' if z>0 else 'B',step_normal_z=z,
        origin_x_mm=x,origin_y_mm=-y,axis_x=math.cos(a),axis_y=math.sin(a),
        review_models=' '.join(models))
assert set(sites) == old|ten
M.verify_sources(Path('cad'),boxes)
assert boxes['REVIEW_E920_C_1210_3225Metric'] == ((-1.75,1.75),(-1.35,1.35),(0,2.7))
body = {k:B.project(r,boxes,parts[k]) for k,r in sites.items()}
sweep = {k:B.swept(r,*body[k][:2]) for k,r in sites.items()}
assert round(sweep['C157'].distance(sweep['R153']),6) == 1.088171
nearest = {k:[] for k in ten}
pairs = set()
for k in ten:
    for j in sites:
        if k == j or sites[k]['face'] != sites[j]['face']:
            continue
        pairs.add(tuple(sorted((k,j))))
        d = body[k][0].distance(body[j][0])
        c = d-sum(B.allowance(body[h][1],.10,2) for h in (k,j))
        g = sweep[k].distance(sweep[j])
        assert min(g,c)>0, (k,j,g,c)
        nearest[k].append((g,j,d,c))
assert len(pairs) == 3273
buf = io.StringIO()
w = csv.writer(buf,lineterminator='\n')
w.writerow('ref,change,face,x_native_mm,y_native_mm,angle_deg,swept_neighbor,nominal_mm,radial_spare_mm,swept_gap_mm,status'.split(','))
for k in sorted(ten):
    g,j,d,c = min(nearest[k])
    w.writerow([k,'replace' if k in old else 'add',sites[k]['face'],*fp[k]['xy'],fp[k]['angle'],j,
        *(f'{n:.6f}' for n in (d,c,g)),'HOLD'])
assert buf.getvalue().encode() == Path('experiments/ten-source/clearance-HOLD.csv').read_bytes()
print('3,273 same-face pairs, 15 nearest neighbours, HOLD')
PY
```

</details>
