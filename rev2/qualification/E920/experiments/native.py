"""Shared routines for disposable KiCad 9 experiments.

Rebuild from the issued filled board and private schematic copies only.
External drivers perform readback and keep the HOLD population separate.
"""
from pathlib import Path
import re
import uuid
import xml.etree.ElementTree as ET

P = Path('cad/GR86_Rev1.kicad_pcb')
MATCH = re.compile(r'\(property "([^"]+)" "([^"]*)"')
AT = re.compile(r'\(at ([\d.]+) ([\d.]+) ')


def uid(name):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'gr86/e920/experiments/' + name))


def one(s, src, dst):
    if s.count(src) != 1:
        raise ValueError(src)
    return s.replace(src, dst)


def props(line):
    return dict(MATCH.findall(line))


def fields(line, update):
    assert set(update) <= set(props(line))
    return MATCH.sub(lambda m: '(property "' + m[1] + '" "' + update.get(m[1], m[2]) + '"', line)


def at(line, x, y):
    start = AT.search(line)
    def moved(m):
        def shift(i, new):
            n = float(m[i]) - float(start[i]) + new
            return f'{n:.6f}'.rstrip('0').rstrip('.')
        return '(at ' + shift(1, x) + ' ' + shift(2, y) + ' '
    return AT.sub(moved, line)


def copy_symbol(src, ref, x, y):
    s = at(src, x, y).replace('"' + props(src)['Reference'] + '"', '"' + ref + '"')
    return re.sub(r'\(uuid "([^"]+)"', lambda m: '(uuid "' + uid(ref + m[1]) + '"', s)


def wire(x1, y1, x2, y2):
    a = f'(wire (pts (xy {x1} {y1}) (xy {x2} {y2})) (stroke (width 0.23) (type default) )'
    return a + ' (uuid "' + uid(a) + '"))'


def dot(x, y):
    a = f'(junction (at {x} {y}) (diameter 1.02) (color 0 0 0 0)'
    return a + ' (uuid "' + uid(a) + '"))'


def scratch():
    root = Path.cwd().resolve()
    base = Path(__file__).resolve().parents[1]
    if (not __debug__ or root.is_relative_to(base) or
            not (root/'unfitted-scratch').is_file() or not P.resolve().is_relative_to(root)
            or any(p.is_symlink() for p in P.parent.rglob('*'))):
        raise SystemExit('Require a disposable copy outside E920 with assertions enabled')


def build_board(netlist, module, tracks, refill=True):
    scratch()
    import pcbnew as k
    def vec(x, y):
        return k.VECTOR2I(round(1e6*x), round(1e6*y))
    def xy(p):
        return p.x/1e6, p.y/1e6
    project = P.with_suffix('.kicad_pro')
    saved = project.read_bytes()
    b = k.LoadBoard(str(P))
    net = ET.parse(netlist)
    conn = {(p.get('ref'), p.get('pin')): n.get('name')
            for n in net.findall('nets/net') for p in n.findall('node')}
    for name in module.NETS:
        assert not b.FindNet(name)
        b.Add(k.NETINFO_ITEM(b, name))
    for r in module.ALL:
        node = net.find(f'components/comp[@ref="{r}"]')
        name = node.findtext('footprint')
        old = b.FindFootprintByReference(r)
        assert bool(old) == (r not in module.EXTRA)
        if old:
            assert old.IsFlipped() == (r in module.BACK) and name.split(':')[0] == 'RevB'
        x, y, ang = module.POSITION[r] if r in module.POSITION else (*xy(old.GetPosition()), old.GetOrientationDegrees())
        if old and old.GetFPIDAsString() == name:
            f = old
        else:
            if old:
                b.Delete(old)
            f = k.FootprintLoad('cad/libraries/RevB.pretty', name.split(':')[1])
            assert f and len(f.Models()) == 1
            f.SetFPIDAsString(name)
            f.SetReference(r)
            path = k.KIID_PATH()
            path.clear()
            for ident in (node.find('sheetpath').get('tstamps') + node.findtext('tstamps')).strip('/').split('/'):
                path.push_back(k.KIID(ident))
            f.SetPath(path)
            b.Add(f)
            if r in module.BACK:
                f.Flip(f.GetPosition(), k.FLIP_DIRECTION_TOP_BOTTOM)
        f.SetPosition(vec(x, y))
        f.SetOrientationDegrees(ang)
        f.SetValue(node.findtext('value'))
        label = f.Reference()
        label.SetLayer(k.B_Fab if f.IsFlipped() else k.F_Fab)
        label.SetPosition(f.GetPosition())
        label.SetTextSize(vec(.55, .55))
        label.SetTextThickness(85000)
        label.SetTextAngle(k.EDA_ANGLE(0, k.DEGREES_T))
        label.SetVisible(True)
        f.Value().SetVisible(False)
        d = {a.get('name'): a.text or '' for a in node.findall('fields/field')}
        d.update(Description=node.findtext('description'), Datasheet=node.findtext('datasheet'))
        if r in module.DRAW:
            d['Drawing'] = module.DRAW[r]
        for key, val in d.items():
            if key not in ('Value', 'Reference', 'Footprint'):
                f.SetField(key, val)
                fld = f.GetFieldByName(key)
                if fld:
                    fld.SetVisible(False)
        for p in f.Pads():
            n = conn[(r, p.GetNumber())]
            assert n and b.FindNet(n)
            if p.GetNetname() and (r, p.GetNumber()) not in module.REWIRE:
                assert p.GetNetname() == n
            p.SetNet(b.FindNet(n))
    module.clear(b, k, vec, xy)
    for row in tracks:
        assert row['n'] in module.ALLOWED
        if 'd' in row:
            t = k.PCB_VIA(b)
            t.SetLayerPair(k.F_Cu, k.B_Cu)
            t.SetDrill(round(row['d']*1e6))
            t.SetWidth(round(row['w']*1e6))
            t.SetPosition(vec(*row['xy']))
            t.SetNet(b.FindNet(row['n']))
            b.Add(t)
            continue
        t = k.PCB_TRACK(b)
        t.SetStart(vec(*row['a']))
        t.SetEnd(vec(*row['b']))
        t.SetWidth(round(row['w']*1e6))
        t.SetLayer([k.F_Cu, k.In1_Cu, k.In2_Cu, k.In3_Cu, k.In4_Cu, k.B_Cu][row['l']])
        t.SetNet(b.FindNet(row['n']))
        b.Add(t)
    b.GetTitleBlock().SetTitle('UNFITTED ' + module.NAME + ' EXPERIMENT / DO NOT BUILD')
    b.BuildConnectivity()
    if refill:
        k.ZONE_FILLER(b).Fill(b.Zones())
    k.SaveBoard(str(P), b)
    project.write_bytes(saved)
    P.with_suffix('.kicad_prl').unlink(missing_ok=True)

if __name__ == '__main__':
    import importlib
    import json
    import sys
    here = Path(__file__).resolve().parent
    sys.path.insert(0, str(here))
    if not __debug__ or sys.argv[1] not in ('oil', 'launch', 'bank', 'film'):
        raise SystemExit('Use the isolated checker')
    study = importlib.import_module(sys.argv[1])
    scratch()
    if sys.argv[2:] == ['sheet']:
        study.trial_sheet()
        raise SystemExit(0)
    if sys.argv[2:]:
        raise SystemExit('Unexpected arguments')
    tag = 'oil' if sys.argv[1]=='film' else sys.argv[1]
    routes = json.loads((here / (tag + '.json')).read_text())
    build_board('native.xml', study, routes)
