"""Characterize recorded Classical CAN1 traffic at the Gen2 ASC tap."""
from collections import Counter
from session_timing import Intervals

# Minimum bytes actually consumed by each Gen2 wired decoder. CAN1 IDs are
# observations, including physically present frames which have a short DLC.
WIRED = {0x040: {"rpm": 4}, 0x138: {"steering": 4}, 0x139: {"brake_raw": 6},
         0x345: {"oil_temperature": 4, "coolant_temperature": 5}}


class Identifier:
    def __init__(self):
        self.dlc = Counter()
        self.previous = None
        self.intervals = Intervals()
        self.nonincreasing = 0

    def observe(self, dlc, stamp, epoch):
        self.dlc[dlc] += 1
        if self.previous and self.previous[1] == epoch:
            elapsed = stamp - self.previous[0]
            if elapsed > 0:
                self.intervals.add(elapsed)
            else:
                self.nonincreasing += 1
        self.previous = stamp, epoch

    def result(self):
        return dict(frames=sum(self.dlc.values()), dlc=dict(sorted(self.dlc.items())),
                    uninterrupted_arrivals=self.intervals.result(), nonincreasing_arrivals=self.nonincreasing)


class AscReport:
    def __init__(self):
        self.header = None
        self.sequence_gaps = 0
        self.health_epoch = 0
        self.diagnostics = {}
        self.standard = {}
        self.can1_frames = self.remote = self.extended = 0
        self.first_us = self.last_us = None

    def observe(self, row):
        if row["kind"] == "header":
            self.header = row
        if row["kind"] == "can1_diagnostic":
            total = row["boot_total"]
            name = row["counter"]
            previous = self.diagnostics.get(name)
            if previous != total:
                self.health_epoch += 1
            self.diagnostics[name] = total
        if row["kind"] != "can1":
            return
        stamp = row["mono_us"]
        if self.first_us is None:
            self.first_us = stamp
        self.last_us = stamp
        self.can1_frames += 1
        self.extended += row["extended"]
        self.remote += row["rtr"]
        if row["extended"] or row["rtr"]:
            return
        can_id = int(row["can_id"], 16)
        if can_id not in self.standard:
            self.standard[can_id] = Identifier()
        self.standard[can_id].observe(row["dlc"], stamp, (self.sequence_gaps, self.health_epoch))

    def result(self, clean):
        channels = {}
        for can_id, fields in WIRED.items():
            dlc = self.standard[can_id].dlc if can_id in self.standard else {}
            for field, minimum in fields.items():
                channels[field] = dict(can_id=f"0x{can_id:03X}", min_dlc=minimum,
                                       usable_length_frames=sum(n for d, n in dlc.items() if d >= minimum),
                                       short_frames=sum(n for d, n in dlc.items() if d < minimum))
        return dict(complete_visible_prefix=clean, header=self.header, sequence_gap_events=self.sequence_gaps,
                    last_reported_boot_counters=self.diagnostics, can1_frames=self.can1_frames,
                    extended_frames=self.extended, remote_frames=self.remote,
                    first_can1_us=self.first_us, last_can1_us=self.last_us,
                    standard_data={f"0x{i:03X}": self.standard[i].result() for i in sorted(self.standard)},
                    gen2_wired_inputs=channels, wheel_speed_0x13a_data_frames=sum(
                        self.standard[0x13a].dlc.values()) if 0x13a in self.standard else 0)
