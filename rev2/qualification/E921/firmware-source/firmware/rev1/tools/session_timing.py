"""Bounded-memory cadence statistics for accepted binary-session records."""
import datetime
from collections import deque


class Intervals:
    def __init__(self):
        self.count = 0
        self.total = 0
        self.low = self.high = None

    def add(self, value):
        self.count += 1
        self.total += value
        self.low = value if self.low is None else min(self.low, value)
        self.high = value if self.high is None else max(self.high, value)

    def result(self):
        return dict(count=self.count, min_us=self.low, max_us=self.high,
                    mean_us=self.total / self.count if self.count else None,
                    mean_rate_hz=1_000_000 * self.count / self.total if self.total else None)


class FlexTiming:
    """Report complete rising-to-rising cycles at the comparator output."""
    def __init__(self):
        self.edges = self.generation_runs = self.drops = self.broken_pairs = 0
        self.trailing_drops = self.stopped_loss_reports = 0
        self.periods = Intervals()
        self.high = Intervals()
        self.low = Intervals()
        self.previous = None
        self.high_width = None

    def observe(self, row):
        self.edges += 1
        self.drops += row["prior_queue_drops_at_least"]
        previous = self.previous
        self.previous = row
        if previous is None or row["generation"] != previous["generation"]:
            self.generation_runs += 1
            self.high_width = None
            return
        elapsed = row["mono_us"] - previous["mono_us"]
        consecutive = (row["edge_ordinal"] - previous["edge_ordinal"]) & 0xffffffff
        if (consecutive != 1 or row["prior_queue_drops_at_least"] or
                row["gpio_level"] == previous["gpio_level"] or
                elapsed <= 0 or elapsed != row["previous_edge_us"]):
            self.broken_pairs += 1
            self.high_width = None
            return
        if previous["gpio_level"]:
            self.high_width = elapsed
        elif self.high_width is not None:
            self.periods.add(self.high_width + elapsed)
            self.high.add(self.high_width)
            self.low.add(elapsed)
            self.high_width = None

    def observe_stopped_loss(self, row):
        self.stopped_loss_reports += 1
        self.trailing_drops += row["trailing_queue_drops_at_least"]
        self.previous = self.high_width = None

    def result(self):
        def widths(intervals):
            return {k: v for k, v in intervals.result().items() if k != "mean_rate_hz"}
        return dict(edges=self.edges, observed_generation_runs=self.generation_runs,
                    reported_queue_drops_at_least=self.drops + self.trailing_drops,
                    stopped_loss_reports=self.stopped_loss_reports, trailing_queue_drops_at_least=self.trailing_drops,
                    discontinuous_edge_pairs=self.broken_pairs,
                    rising_period=self.periods.result(), high_pulse=widths(self.high), low_pulse=widths(self.low),
                    duty_high_percent=100 * self.high.total / self.periods.total if self.periods.total else None)


class TimingReport:
    def __init__(self):
        self.header = None
        self.pending_fix=None
        # PendingFix can confirm once. ConfirmedFixes can later void one
        # of its 16 entries, even after newer epochs or a file rollover.
        self.confirmed={}
        self.no_fix=deque(maxlen=64)
        self.uncertain=False
        self.withdrawn=0
        self.rmc = self.valid = self.duplicate_utc = self.backward_utc = 0
        self.epoch_gaps = self.nonincreasing_arrival = self.target_intervals = 0
        self.pps = self.coalesced = self.cadence_flags = self.edge_gaps = 0
        self.sequence_gaps = 0
        self.utc = Intervals()
        self.arrival = Intervals()
        self.pulse = Intervals()
        self.flex = FlexTiming()
        self.can1_counters = {}
        self.last_epoch = self.last_utc = self.last_arrival = self.last_edge = None

    def observe(self, row):
        if row["kind"] == "header":
            self.header = row
        elif row["kind"] == "can1_diagnostic":
            total = row["boot_total"]
            counter = self.can1_counters.setdefault(row["counter"], dict(reports=0, first_boot_total=total))
            counter.update(reports=counter["reports"] + 1, last_boot_total=total, last_observed_us=row["mono_us"])
        elif row["kind"] == "flex_gpio_stopped_loss":
            self.flex.observe_stopped_loss(row)
        elif row["kind"] == "flex_gpio_edge":
            self.flex.observe(row)
        elif row["kind"] == "pps":
            self.pps += 1
            self.cadence_flags += int(row["cadence_plausible"])
            count = row["edges_since_service"]
            self.coalesced += count - 1
            if self.last_edge is not None and (row["edge_count"] - self.last_edge) % (1 << 32) != count:
                self.edge_gaps += 1
            if row["interval_us"]:
                self.pulse.add(row["interval_us"])
            self.last_edge = row["edge_count"]
        elif row["kind"]=="gga" and not row["fix_quality"] and row["utc_ms_of_day"] is not None:
            time=row["utc_ms_of_day"]
            at=row["mono_us"]
            self.no_fix.append((time,at))
            for key, (arrival,decision,valid) in self.confirmed.items():
                if valid and key[2]==time and abs(at-arrival)<=500000:
                    self.confirmed[key]=(arrival,decision,False)
                    self.valid-=1
                    self.withdrawn+=1
        elif row["kind"]=="fix_disposition":
            key=(row["epoch_id"],row["date"],row["utc_ms_of_day"])
            at=row["mono_us"]
            if self.pending_fix and key==self.pending_fix[0]:
                _,arrival=self.pending_fix
                self.pending_fix=None
                if at<arrival or key in self.confirmed:
                    self.uncertain=True
                elif row["confirmed"]:
                    valid=not any(time==key[2] and abs(t-arrival)<=500000 for time,t in self.no_fix)
                    self.valid+=int(valid)
                    self.withdrawn+=int(not valid)
                    self.confirmed[key]=(arrival,at,valid)
                    if len(self.confirmed)>16:
                        del self.confirmed[next(iter(self.confirmed))]
                else:
                    self.withdrawn+=1
            elif key in self.confirmed and not row["confirmed"]:
                _,first,valid=self.confirmed.pop(key)
                self.valid-=int(valid)
                self.withdrawn+=int(valid)
                if not 0<=at-first<=500000: self.uncertain=True
            else:
                # Orphan, wrong date/key, or attempted reconfirmation.
                # Don't issue an exact count without the missing evidence.
                self.uncertain=True
        elif row["kind"] == "rmc_utc":
            self.rmc += 1
            self.pending_fix=None
            if row.get("provisional"):
                if row["fix_valid"]:
                    self.pending_fix=((row["epoch_id"],row["date"],row["utc_ms_of_day"]),row["mono_us"])
            else:self.valid+=int(row["fix_valid"])
            day = datetime.date.fromisoformat(row["date"]).toordinal()
            utc = day * 86400000 + row["utc_ms_of_day"]
            if self.last_epoch is not None:
                if (row["epoch_id"] - self.last_epoch) % (1 << 32) != 1:
                    self.epoch_gaps += 1
                else:
                    elapsed = utc - self.last_utc
                    if elapsed > 0:
                        self.utc.add(elapsed * 1000)
                        self.target_intervals += int(elapsed == 100)
                    elif elapsed == 0:
                        self.duplicate_utc += 1
                    else:
                        self.backward_utc += 1
                    delta = row["mono_us"] - self.last_arrival
                    if delta > 0:
                        self.arrival.add(delta)
                    else:
                        self.nonincreasing_arrival += 1
            self.last_epoch, self.last_utc, self.last_arrival = row["epoch_id"], utc, row["mono_us"]

    def result(self, clean):
        return dict(complete_visible_prefix=clean, header=self.header, sequence_gap_events=self.sequence_gaps,
                    can1_driver_counters=self.can1_counters, flex_gpio=self.flex.result(),
                    rmc=dict(records=self.rmc, valid_fix_epochs=None if self.uncertain else self.valid,
                             withdrawn=self.withdrawn, disposition_conflict=self.uncertain,
                             epoch_discontinuities=self.epoch_gaps,
                             duplicate_utc=self.duplicate_utc, backward_utc=self.backward_utc,
                             nonincreasing_arrival=self.nonincreasing_arrival, exact_100ms_intervals=self.target_intervals,
                             solution_intervals=self.utc.result(), parser_arrival_intervals=self.arrival.result()),
                    pps=dict(records=self.pps, cadence_plausible_records=self.cadence_flags,
                             additional_edges_coalesced=self.coalesced, counter_discontinuities=self.edge_gaps,
                             latest_measured_intervals=self.pulse.result()))
