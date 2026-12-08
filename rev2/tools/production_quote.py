"""Verify the ASC-R2 25-board quote BOM and optionally build its supplier packet."""
import argparse
import csv
from collections import Counter
from hashlib import sha256
import io
from pathlib import Path
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[1]
VARIANT = "production/quote-variant.csv"
QUOTE_BOM = "production/BOM-for-quote.csv"
ORDER = "production/assembly-order.md"
FACTORY_BOM = "manufacturing/BOM.csv"
CPL = "manufacturing/CPL.csv"
OWNER = "manufacturing/owner-install.csv"
BOARD = "cad/GR86_Rev1.kicad_pcb"
SUPPLIER_FILES = (
    "manufacturing/Factory-Gerbers-and-drills.zip",
    CPL,
    OWNER,
    "manufacturing/electrical-test.d356",
    "assembly/placement-datums.csv",
    "drawings/schematic.pdf",
    "drawings/assembly-orientation.pdf",
    "drawings/enclosure-fit.pdf",
    "drawings/mated-fit.pdf",
    "verification/first-article.csv",
)

# SHA-256 of the sorted path and content hashes of issued CAD and quote inputs.
# A change in geometry, assembly, inspection inputs or variant needs engineering review.
ISSUED_INPUTS = "16b5156dc8615064398ec09eef18b3805c78670b862136dba4590116e4de8e97"


def read_inputs():
    paths = {VARIANT, FACTORY_BOM, "manufacturing/by-designator.csv", *SUPPLIER_FILES}
    for path in (ROOT / "cad").rglob("*"):
        if path.suffix in (".kicad_sch", ".kicad_pcb", ".kicad_pro", ".kicad_dru",
                           ".kicad_mod", ".kicad_sym") or path.name in ("fp-lib-table", "sym-lib-table"):
            paths.add(path.relative_to(ROOT).as_posix())
    data = {name: (ROOT / name).read_bytes() for name in sorted(paths)}
    signature = sha256()
    for name, content in data.items():
        signature.update(f"{sha256(content).hexdigest()}  {name}\n".encode())
    if signature.hexdigest() != ISSUED_INPUTS:
        raise ValueError("Issued CAD, manufacturing inputs, drawings, test sheet or quote variant changed")
    return data


def rows(data):
    return list(csv.DictReader(io.StringIO(data.decode("utf-8"), newline="")))


def make_bom(data):
    native = rows(data[FACTORY_BOM])
    flat = {}
    for row in native:
        for ref in row["Designator"].split(","):
            if ref in flat:
                raise ValueError(f"Duplicate native BOM designator {ref}")
            flat[ref] = dict(row, Designator=ref)
    by_ref = rows(data["manufacturing/by-designator.csv"])
    if len(by_ref) != 300 or flat != {row["Designator"]: row for row in by_ref} or len(flat) != 300:
        raise ValueError("The grouped BOM and 300 individually exported positions disagree")
    cpl = rows(data[CPL])
    if (Counter(r["Designator"] for r in cpl) != Counter(flat.keys()) or
            Counter(r["Layer"] for r in cpl) != {"Top": 128, "Bottom": 172}):
        raise ValueError("The placement file disagrees with the 300-position factory population")
    if rows(data[OWNER]) != [{"Designator": "U401", "MPN": "PA1616D"}] or "U401" in flat:
        raise ValueError("Expected only U401 PA1616D for owner installation")
    tht = {"F1", "J701", "J702", "J703", "J704", "J705", "J706", "J202", "J203"}
    board = data[BOARD].decode()
    actual_tht = set()
    for footprint in board.split('\n\t(footprint "')[1:]:
        if '\n\t\t(property "Assembly" "FACTORY_THT"' in footprint:
            actual_tht.add(footprint.split('\n\t\t(property "Reference" "', 1)[1].split('"', 1)[0])
    if actual_tht != tht or not tht <= flat.keys():
        raise ValueError("Expected the nine native factory through-hole headers")
    variant = rows(data[VARIANT])
    if Counter(r["Designator"] for r in variant) != {"U101": 1, "U202": 1}:
        raise ValueError("Expected exactly the U101 and U202 substitutions")
    grouped = {r["Designator"]: r for r in native}
    for change in variant:
        ref = change["Designator"]
        part = grouped.get(ref)  # Both approved positions must have their own BOM row.
        if part is None or (part["MPN"], part["LCSC Part #"], part["Footprint"]) != (
                change["Native MPN"], change["Native LCSC"], change["Footprint"]):
            raise ValueError(f"{ref} differs from the reviewed native part or footprint")
        part.update({"MPN": change["Quote MPN"], "LCSC Part #": change["Quote LCSC"],
                     "Comment": change["Quote comment"]})
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, native[0].keys(), lineterminator="\n")
    writer.writeheader()
    writer.writerows(native)
    return buffer.getvalue().encode("utf-8")


def write_packet(path, files):
    path = path.resolve()
    if path.suffix.lower() != ".zip" or path.is_relative_to(ROOT.parent):
        raise ValueError("Choose a .zip output outside the source repository")
    with tempfile.TemporaryDirectory(dir=path.parent) as temp:
        pending = Path(temp) / path.name
        with ZipFile(pending, "w") as packet:
            for name, content in files.items():
                # Stable timestamps and permissions make byte-for-byte comparisons possible.
                entry = ZipInfo(name)
                entry.external_attr = 0o100644 << 16
                packet.writestr(entry, content, compress_type=ZIP_DEFLATED)
        with ZipFile(pending) as packet:
            if packet.namelist() != list(files) or any(packet.read(k) != v for k, v in files.items()):
                raise ValueError("Supplier packet verification failed")
        pending.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write-bom", action="store_true", help="regenerate the checked-in quote BOM")
    parser.add_argument("--zip", type=Path, metavar="PATH", help="build a supplier quote ZIP outside the repository")
    args = parser.parse_args()
    inputs = read_inputs()
    bom = make_bom(inputs)
    bom_path = ROOT / QUOTE_BOM
    if args.write_bom:
        with tempfile.TemporaryDirectory(dir=bom_path.parent) as temp:
            pending = Path(temp) / bom_path.name
            pending.write_bytes(bom)
            pending.replace(bom_path)
    if bom_path.read_bytes() != bom:
        raise ValueError("Quote BOM does not match the variant. Inspect it, then regenerate with --write-bom.")
    print("Verified 300 factory positions per board, nine through-hole headers and owner-fitted U401.")
    if args.zip:
        order = (ROOT / ORDER).read_bytes()
        if not order.strip():
            raise ValueError("Missing 25-board assembly order instructions")
        packet = {ORDER: order, QUOTE_BOM: bom, VARIANT: inputs[VARIANT]}
        packet.update({name: inputs[name] for name in SUPPLIER_FILES})
        write_packet(args.zip, packet)
        print(f"Built {args.zip} for an engineering quote of 25 boards.")


if __name__ == "__main__":
    main()
