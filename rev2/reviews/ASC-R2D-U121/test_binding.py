"""Regression checks for the native-value binding and the losing E2 comparator setting."""
import csv
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from replay import E2,bind,read_csv,simulate

def run(xml,bom,engine):
    case=read_csv(E2/"timing.csv")[193]
    base=simulate(engine,bind(xml,bom),case)
    assert base["settled_max_Hz"] < 1e6
    with TemporaryDirectory() as temp:
        native=Path(temp)/"native.xml"
        population=Path(temp)/"bom.csv"
        for ref,value,part in (("R121","14.7k /0.1%","RT0603BRD0714K7L"),("L121","47u","SRP1265A-470M")):
            doc=ET.parse(xml)
            component=doc.find(f'components/comp[@ref="{ref}"]')
            component.find("value").text=value
            for key in ("MPN","SupplierMPN"):
                component.find(f'fields/field[@name="{key}"]').text=part
            doc.write(native)
            rows=read_csv(bom)
            row=next(r for r in rows if ref in r["Designator"].split(","))
            row.update(Comment=value,MPN=part)
            with population.open("w",newline="") as stream:
                w=csv.DictWriter(stream,rows[0].keys())
                w.writeheader()
                w.writerows(rows)
            try:
                bind(xml,population)
            except ValueError as err:
                assert ref in str(err)
            else:
                raise AssertionError("BOM-only mutation was accepted at "+ref)
            if ref=="L121":
                try:
                    bind(native,population)
                except ValueError as err:
                    assert ref in str(err)
                else:
                    raise AssertionError("Unknown 47 µH winding was accepted")
            else:
                comparison=simulate(engine,bind(native,population),case)
                assert comparison["settled_max_Hz"]>1e6
                print("R121 mutation, Hz",base["settled_max_Hz"],comparison["settled_max_Hz"])
    print("BOM mismatch and unsupported coil rejected")
if __name__=="__main__":
    run(*(Path(x).resolve() for x in sys.argv[1:]))
