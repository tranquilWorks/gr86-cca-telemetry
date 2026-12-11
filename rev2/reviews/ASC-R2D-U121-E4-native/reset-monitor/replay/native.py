import re
from xml.etree.ElementTree import parse

class NativeParts(dict):
    def __init__(self, values, unfitted):
        super().__init__(values)
        self.unfitted = frozenset(unfitted)

def read(xml):
    doc = parse(xml)
    pins = {}
    for net in doc.findall("nets/net"):
        for node in net.findall("node"):
            pins.setdefault(node.get("ref"), {})[node.get("pin")] = net.get("name")
    parts = {c.get("ref"): (c.findtext("value"), c.findtext('fields/field[@name="MPN"]'),pins.get(c.get("ref"),{}))
            for c in doc.findall("components/comp")}
    return NativeParts(parts, (c.get("ref") for c in doc.findall("components/comp") if c.find("property[@name='dnp']") is not None))

def value(parts, ref):
    match = re.fullmatch(r'([0-9.]+)([Rkmunp]?)', parts[ref][0].split()[0])
    if not match: raise ValueError((ref,parts[ref][0]))
    return float(match[1])*{'':1,'R':1,'k':1e3,'m':1e-3,'u':1e-6,'n':1e-9,'p':1e-12}[match[2]]

def verify(parts, contract):
    for ref,spec in contract.items():
        if ref.startswith('#'):continue
        val,mpn,nets=parts[ref]
        if spec['value']!=val or mpn!=spec['mpn']: raise ValueError('component mismatch: '+ref)
        actual={n:v for n,v in nets.items() if not v.startswith('unconnected-')}
        expected={n:v for n,v in spec['pins'].items() if v is not None}
        if actual!=expected:raise ValueError(f'{ref}: {actual} != {expected}')
