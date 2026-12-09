"""Import first-article records only when the cited evidence bytes match this issue."""
from pathlib import Path
import hashlib
import json
import shutil


def import_records(directory, root, out, register, checks, observations):
    if directory is None:
        return
    directory=directory.resolve()
    index=json.loads((directory/"records.json").read_text())
    def digest(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()
    board=root/"cad/GR86_Rev1.kicad_pcb"
    firmware=json.loads((root/"firmware/build-identity.json").read_text())
    if index["board_sha256"]!=digest(board) or index["app_sha256"]!=firmware["products"]["cca_telemetry.ino.bin"]:
        raise ValueError("Record bundle identifies a different board or firmware")
    by_id={row["id"]:row for row in checks}
    seen=set()
    receipts={}
    for entry in index["artifacts"]:
        name=entry["name"];src=(directory/name).resolve()
        if name in receipts or not src.is_relative_to(directory) or Path(name).is_absolute() or ".." in Path(name).parts:
            raise ValueError("Evidence filename escapes its bundle or is duplicated")
        if digest(src)!=entry["sha256"]:raise ValueError(f"Evidence digest mismatch for {name}")
        role=entry["role"]
        if role not in ("source","requirement","analysis_input","profile"):raise ValueError("Invalid evidence role")
        target=out/"qualification"/name;target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(src,target);receipts[name]=(register(target,role),role,entry["sha256"])
    for row in index["criteria"]:
        key=row["id"]
        if key in seen or key not in by_id:raise ValueError(f"Unexpected or repeated criterion {key}")
        seen.add(key)
        approval,role,_=receipts[row["approval"]]
        if role not in ("requirement","source") or not row["approver"].strip():
            raise ValueError(f"Missing attributable approval for {key}")
        criterion=by_id[key]
        criterion.update(approval="APPROVED",approval_record=approval,required_methods=row["methods"],check=row["check"])
        if "observation" in row:
            ob=dict(row["observation"]);raw=ob.pop("files")
            if not raw or ob["method"] not in row["methods"]:raise ValueError(f"Missing or wrong type of observation for {key}")
            if ob["method"]=="measurement" and not all(row.get(v) for v in ("serial","instrument","operator","date")):
                raise ValueError("A measured result needs serial, operator, instrument and acquisition date")
            ob["dependency_hashes"]={receipts[name][0]:receipts[name][2] for name in raw}
            obs_key=criterion["check"]["observation_key"]
            if not obs_key or obs_key in observations:raise ValueError("Missing or duplicate observation key")
            observations[obs_key]=ob

