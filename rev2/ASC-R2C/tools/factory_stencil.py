"""Create the ASC-R2 factory film set with the owner-installed U401 pads left dry."""
from copy import copy
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from zipfile import ZipFile

TOP_PASTE = "GR86_Rev1-F_Paste.gtp"


def remove_u401_paste(film):
    """Accept only KiCad's reviewed positive, absolute-mm Rev2 U401 flash group."""
    headers = (b"%TF.FileFunction,Paste,Top*%", b"%TF.FilePolarity,Positive*%",
               b"%FSLAX46Y46*%", b"%MOMM*%")
    lines = film.splitlines()
    if not all(header in lines for header in headers):
        raise ValueError("Unexpected top paste Gerber format")
    marker = b"%TO.C,U401*%"
    if film.count(marker) != 1:
        raise ValueError("Expected one U401 component attribute on top paste")
    start = film.index(marker)
    end = film.find(b"%TD*%", start)
    if end < 0:
        raise ValueError("Missing U401 Gerber attribute reset")

    # Keep graphics state, component attribute/reset and all other bytes intact.
    # These absolute flash centers are the two 10-pad rows on the issued layout.
    row_y = range(-2_250_000, -15_750_001, -1_500_000)
    expected = {f"X{x}Y{y}D03*".encode() for x in (46_700_000, 62_300_000) for y in row_y}
    group = film[start:end].splitlines(keepends=True)
    flashes = [line.rstrip(b"\r\n") for line in group[1:]]
    if group[0].rstrip(b"\r\n") != marker or len(flashes) != 20 or set(flashes) != expected:
        raise ValueError("U401 top paste differs from its two reviewed rows of ten flashes")

    before = film[:start].splitlines()
    aperture = re.fullmatch(rb"D([0-9]+)\*", before[-1])
    shape = (b"RoundRect,0.150000X-0.850000X-0.350000X0.850000X-0.350000"
             b"X0.850000X0.350000X-0.850000X0.350000X0*%")
    if not aperture or b"%ADD" + aperture[1] + shape not in before:
        raise ValueError("The selected U401 paste aperture is not the reviewed 2 x 1 mm land")
    if any(film.count(flash + b"\n") + film.count(flash + b"\r\n") != 1 for flash in expected):
        raise ValueError("Unexpected additional flashes at the U401 pad centers")
    # The rest of the file must resume with a fresh absolute drawing position.
    suffix = film[end:]
    first_draw = re.search(rb"(?m)^[^%G\r\n]*D0[123]\*\r?$", suffix)
    if first_draw and not re.fullmatch(rb"X-?\d+Y-?\d+D0[23]\*\r?", first_draw[0]):
        raise ValueError("Gerber resumes using a position inherited from U401")
    return film[:start] + group[0] + suffix


def build_factory_films(source, target):
    source, target = Path(source), Path(target)
    if source.resolve() == target.resolve():
        raise ValueError("Preserve the native film archive")
    with ZipFile(source) as original, TemporaryDirectory(dir=target.parent) as tmp:
        names = original.namelist()
        if len(names) != len(set(names)) or [n for n in names if n.endswith(".gtp")] != [TOP_PASTE]:
            raise ValueError("Expected unique Gerber members and one named top paste film")
        new_paste = remove_u401_paste(original.read(TOP_PASTE))
        pending = Path(tmp) / target.name
        with ZipFile(pending, "w") as output:
            for entry in original.infolist():
                data = new_paste if entry.filename == TOP_PASTE else original.read(entry)
                output.writestr(copy(entry), data)
        with ZipFile(pending) as check:
            if check.namelist() != names or check.read(TOP_PASTE) != new_paste:
                raise ValueError("Factory film archive verification failed")
            for name in names:
                if name != TOP_PASTE and check.read(name) != original.read(name):
                    raise ValueError(f"Unexpected factory film change: {name}")
        pending.replace(target)
