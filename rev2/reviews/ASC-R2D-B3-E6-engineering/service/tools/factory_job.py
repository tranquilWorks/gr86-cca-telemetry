"""Keep the original erased-flash evidence and the authoritative state on the fixture."""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
import fcntl
import json
import os
import secrets
import tempfile


def need(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return sha256(data).hexdigest()


def durable(path, data):
    fd, name = tempfile.mkstemp(prefix=".update-", dir=path.parent)
    try:
        with os.fdopen(fd, "w") as out:
            json.dump(data, out, indent=2)
            out.flush()
            os.fsync(out.fileno())
        os.replace(name, path)
        fd = os.open(path.parent, os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    finally:
        Path(name).unlink(missing_ok=True)


@contextmanager
def station_lock(directory, mac):
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / (mac.replace(":", "") + ".lock")).open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError("Another station operation is active on this ROM MAC")
        yield


def paths(directory, mac):
    prefix = directory / mac.replace(":", "")
    return prefix.with_suffix(".factory-state.json"), prefix.with_suffix(".commissioned.json")


class FactoryJob:
    def __init__(self, directory, identity, flash, image, nvs, resume):
        self.path, self.commissioned = paths(directory, identity["mac"])
        self.image = image
        self.nvs = nvs
        need(not self.commissioned.exists(), "This unit has already been commissioned")
        erased = b"\xff" * len(image)
        identity = dict(identity, merged_sha256=digest(image), erased_sha256=digest(erased),
                        flash_bytes=len(image))
        if resume is None:
            need(not self.path.exists(), "Unfinished factory job. Use its original receipt.")
            need(flash == erased, "Factory full image would erase previously used flash")
            token = secrets.token_hex(16)
            self.ticket = directory / (identity["serial"] + "-" + token + ".factory-recovery.json")
            self.state = dict(identity, token=token, receipt=self.ticket.name, phase="program", writes=0)
            durable(self.ticket, dict(identity, token=token, stage="erased_before_programming"))
            durable(self.path, self.state)
        else:
            need(self.path.exists(), "No active factory job for this ROM MAC")
            self.state = json.loads(self.path.read_text())
            self.ticket = directory / self.state["receipt"]
            need(Path(resume).resolve()==self.ticket.resolve(), "Use the original receipt in this fixture's traveler directory")
            ticket = json.loads(self.ticket.read_text())
            need(all(self.state.get(k)==v and ticket.get(k)==v for k,v in identity.items())
                 and ticket.get("stage")=="erased_before_programming"
                 and ticket.get("token")==self.state.get("token"), "Factory receipt identity or image mismatch")
        self.check(flash)

    def check(self, flash):
        need(len(flash) == len(self.image), "Incomplete physical flash readback")
        start, length = self.nvs
        stage = self.state["phase"]
        if stage == "program":
            # A bounded interrupted transfer can leave a correct prefix and erased suffix.
            # Refuse a stale image, holes, or any bits that could belong to another job.
            length_used = len(flash.rstrip(b"\xff"))
            need(flash[:length_used] == self.image[:length_used],
                 "Flash disagrees with the interrupted factory job. Preserve it for bench rework.")
        else:
            need(stage in ("calibration","calibrated"), "Factory receipt is closed")
            need(flash[:start]==self.image[:start] and flash[start+length:]==self.image[start+length:],
                 "Flash outside calibration storage changed. Preserve it for bench rework.")

    def begin_write(self):
        need(self.state["phase"]=="program" and self.state["writes"]<3,
             "Factory write retry limit reached. Preserve the board for bench rework.")
        self.state["writes"]+=1
        durable(self.path,self.state)

    def move(self, stage, **values):
        self.state.update(phase=stage,**values)
        durable(self.path,self.state)

    def finish(self):
        need(self.state["phase"]=="calibrated","Factory calibration has not been verified")
        # Independent permanent record also rejects a restored or copied old receipt.
        durable(self.commissioned, dict(self.state,phase="commissioned"))
        self.move("commissioned")

