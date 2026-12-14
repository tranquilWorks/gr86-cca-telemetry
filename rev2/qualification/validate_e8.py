"""Assert the design comparisons. Does not accept first-article evidence."""
from pathlib import Path
from collections import Counter
import csv,hashlib,sys,math,json
import xml.etree.ElementTree as ET

here=Path(__file__).resolve().parent
base=here.parent/'reviews/ASC-R2D-B3-E6-engineering'
def digest(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()
def netlist(path):
    doc=ET.parse(path)
    return ({n.get('name'):sorted((t.get('ref'),t.get('pin'))for t in n.findall('node'))for n in doc.findall('nets/net')},
            {c.get('ref'):(c.findtext('value'),c.findtext('footprint')) for c in doc.findall('components/comp')})
def read(f):
    with f.open()as h:return list(csv.DictReader(h))
def validate(d):
    assert netlist(d/'evidence/native.xml')==netlist(base/'evidence/native.xml')
    assert digest(d/'cad/GR86_Rev1.kicad_pcb')==digest(here/'E8/cad/GR86_Rev1.kicad_pcb')
    bom=read(base/'evidence/BOM.csv')
    refs=[ref for b in bom for ref in b['Designator'].split(',')]
    machine={r['Designator'] for r in read(base/'forms/SMT-with-J1201.csv')}
    manual={r['Designator'] for r in read(base/'forms/manual.csv')}
    assert len(bom)==178 and len(refs)==len(set(refs))==321 and 'U401' not in refs
    assert len(machine)==313 and len(manual)==8 and set(refs)==machine|manual
    assert set(refs)=={r['reference'] for r in read(d/'datums.csv')}
    assert (d/'datums.csv').read_bytes()==(base/'evidence/placement-datums.csv').read_bytes()
    p=read(d/'results/fullE8.csv')
    assert Counter((r['expected'],r['pass']) for r in p)=={('True','True'):13632,('False','False'):32}
    assert digest(d/'results/fullE8.csv')==digest(base/'results/fullE6.csv')
    print('Unchanged connectivity and 321 placement datums. Regulator replay matches all 13,664 rows.')
    modes=read(d/'modes.csv')
    assert len(modes)==92
    pour=[float(r['nearest_ground_edge_mm'])for r in read(d/'results/usb-pour.csv') if float(r['width_mm']) in (.15,.21)]
    assert len(pour)==30 and all(.349<v<.352 for v in pour)
    for name in ('E8_rear','E8_inner'):
        runs=[r for r in modes if r['case']==name]
        assert runs
        assert all(81<=float(r['Zdiff'])<=99 for r in runs if r['condition'] in ('nominal','low5','high5'))
        fine=[float(r['Zdiff']) for r in runs if r['mesh']=='3']
        print(name,'nominal ohms',min(fine),max(fine),'10% cases outside band',
              sum(not 81<=float(r['Zdiff'])<=99 for r in runs if r['condition'].endswith('10')))
    steps=read(d/'steps.csv')
    assert Counter(r['target']for r in steps)=={'SPI':144,'E7':48,'E8':48}
    assert all(int(r['mid_crossings'])==1 and math.isfinite(float(r['settled_5pct_ns'])) for r in steps)
    spi=[r for r in steps if r['target']=='SPI']
    settle=max(float(r['settled_5pct_ns'])for r in spi)
    print('SPI worst peak V',max(float(r['peak_V']) for r in spi),'victim peak V',
          max(float(r['victim_peak_V'])for r in spi),'settling ns',settle)
    assert 125-5-settle>0 and 125-20-2*settle>0
    rails=read(d/'results-rails.csv')
    assert len(rails)==64 and all(float(r['E8_mV'])<=float(r['E7_mV']) for r in rails)
    sensors=read(d/'sensor.csv')
    assert len(sensors)==1536 and all(4.90<=float(r['lo_V'])<=float(r['hi_V'])<=5.1 for r in sensors)
    heat=read(d/'heat.csv')
    assert len(heat)==720
    print('Worst reference temperature at 85 C and 0.99 A',max(float(r['at_990mA_C'])for r in heat
          if r['assumed_theta_C_W']=='43.4' and r['ambient_C']=='85'))
    assert len(read(d/'sourcing.csv'))==138
    image=d/'fw/cca_telemetry.ino.bin'
    identity=json.loads((here/'E8/firmware-source/firmware/rev1/SOURCE_MANIFEST.json').read_text())['input_sha256']
    print('Board',digest(d/'cad/GR86_Rev1.kicad_pcb'))
    print('Firmware source',identity)
    print('Application',digest(image))
    print('Engineering comparisons only. HOLD.')
if __name__=='__main__':validate(Path(sys.argv[1]))

