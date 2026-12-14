"""Export IPC-D-356 in the absolute coordinate system of the Rev1 copper and drills."""
import argparse
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory


def export(board, output, kicad_cli):
    # KiCad 9 uses the auxiliary datum for IPC-D-356, even when useauxorigin
    # is false for the Gerbers. Set it on a plotting copy of the native board.
    if board.resolve() == output.resolve():
        raise ValueError("Electrical test output must have its own path")
    native = board.read_bytes()
    datum = rb"(?m)^(\s*)\(aux_axis_origin\s+[-+.\d]+\s+[-+.\d]+\)[ \t]*$"
    if len(re.findall(datum, native)) > 1:
        raise ValueError("Multiple auxiliary origins in native PCB")
    if re.search(rb"(?m)^\s*\(aux_axis_origin\b", native) and not re.search(datum, native):
        raise ValueError("Unrecognized auxiliary origin in native PCB")
    with TemporaryDirectory() as tmp:
        derived = Path(tmp) / board.name
        derived.write_bytes(re.sub(datum, rb"\1(aux_axis_origin 0 0)", native))
        # Publish a result only after a successful native export and format check.
        candidate = Path(tmp) / "electrical-test.d356"
        subprocess.run([kicad_cli, "pcb", "export", "ipcd356", "-o", candidate, derived], check=True)
        result = candidate.read_bytes()
        records = result.splitlines()
        if not records or records[-1].rstrip(b" ") != b"999" or not any(row.rstrip(b" ") == b"P  UNITS CUST 0" for row in records):
            raise ValueError("Incomplete or unsupported KiCad IPC-D-356 export")
        if not any(row.startswith((b"317", b"327")) for row in records):
            raise ValueError("No electrical test points in the export")
        with TemporaryDirectory(dir=output.parent) as staging:
            ready = Path(staging) / "ready.d356"
            ready.write_bytes(result)
            ready.replace(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("board", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--kicad-cli", default="kicad-cli")
    args = parser.parse_args()
    export(args.board, args.output, args.kicad_cli)
