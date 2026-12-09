"""Reconstruct a sealed assurance run using identical files already issued in the project."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import tarfile

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "verification/assurance/sealed-run.tar.xz"
FOLDERS = ("cad", "assembly", "manufacturing", "drawings", "firmware", "production", "verification")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def add_file(archive, name, data):
    entry = tarfile.TarInfo(name)
    entry.size = len(data)
    entry.mode = 0o644
    archive.addfile(entry, io.BytesIO(data))


def pack(audit):
    project = {}
    for folder in FOLDERS:
        for file in sorted((ROOT / folder).rglob("*")):
            if file.is_file() and not file.is_relative_to(ROOT/"verification/assurance"):
                project.setdefault(digest(file.read_bytes()), file.relative_to(ROOT).as_posix())
    index = []
    stored = set()
    with tarfile.open(ARCHIVE, "x:xz") as archive:
        for file in sorted(audit.rglob("*")):
            if file.is_symlink():
                raise ValueError(f"Unexpected symlink in sealed input {file}")
            if file.is_file():
                data = file.read_bytes()
                sha = digest(data)
                index.append([file.relative_to(audit).as_posix(), sha, project.get(sha)])
                if sha not in project and sha not in stored:
                    add_file(archive, sha, data)
                    stored.add(sha)
        add_file(archive, "index.json", json.dumps(index).encode())


def child(base, name):
    path = (base / name).resolve()
    if not path.is_relative_to(base) or path == base:
        raise ValueError(f"Invalid archive path {name}")
    return path


def unpack(directory):
    directory.mkdir(parents=True, exist_ok=False)
    with tarfile.open(ARCHIVE) as archive:
        index = json.load(archive.extractfile("index.json"))
        for name, sha, source in index:
            file = child(directory, name)
            data = child(ROOT, source).read_bytes() if source else archive.extractfile(sha).read()
            if digest(data) != sha:
                raise ValueError(f"Evidence content mismatch at {name}")
            file.parent.mkdir(exist_ok=True, parents=True)
            with file.open("xb") as stream:
                stream.write(data)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("operation", choices=["pack", "unpack"])
    cli.add_argument("directory", type=Path)
    cli.add_argument("--archive",type=Path,default=ARCHIVE)
    options = cli.parse_args()
    ARCHIVE=options.archive.resolve()
    path = options.directory.resolve()
    if path.is_relative_to(ROOT):
        cli.error("Use an assessment directory outside the project")
    if options.operation == "pack":
        if not (path / "evidence-manifest.json").is_file():
            cli.error("Select the sealed run directory")
        pack(path)
    else:
        unpack(path)
