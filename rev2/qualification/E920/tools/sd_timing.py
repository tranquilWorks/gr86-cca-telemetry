"""Inspect independently captured J801 startup edges on the cycle clock.

This module is staged alongside sd_start.py for first articles and routine
units. Its synthetic captures live only in the staged test fixture.
"""
from decimal import Decimal


def verify(rows, history, observations, tick, check):
    """Require a real ramp and 74 full clock periods for EVERY accessed card."""
    tick=Decimal(tick)
    pair=2*tick
    fields=set("attempt off_us off_max_mv t10_us v05_us t90_us stable_us through_us min_mv max_mv error_mv cmd_us cmd_index cmd_arg edge_error_ns rising_ns cmd_high monotone".split())
    check(type(rows) is list and len(rows)==sum(a["access"] is not None for a in history),
          "SD J801 access coverage")
    n=0
    prior=None
    for index,a in enumerate(history,1):
        last=prior
        if a["enable"] is not None:
            prior=a.get("abort")
        if a["access"] is None:
            continue
        row=rows[n]
        n+=1
        check(type(row) is dict and set(row)==fields and
              all(type(row[k]) is int for k in fields-{"rising_ns","monotone","cmd_high"}) and
              row["attempt"]==index and row["monotone"] is True and row["cmd_high"] is True,
              "SD J801 fields or order")
        off,on=row["off_us"],a["enable"]
        err=row["error_mv"]
        check(err>0 and 0<=row["off_max_mv"]<=300-err and on-off>=1000+pair and
              (last is None or last+pair<=off<=last+140000-pair),
              "SD J801 discharge")
        lo,half,hi,stable=(row[k] for k in ("t10_us","v05_us","t90_us","stable_us"))
        check(on+pair<=lo and lo+pair<=half and half+pair<=hi and hi+pair<=stable,
              "SD J801 ramp order")
        check(100+pair<=stable-half<=35000-pair,"SD J801 ramp duration")
        check(2700+err<=row["min_mv"]<=row["max_mv"]<=3600-err and
              row["through_us"]>=(a["sync"] or a["abort"])+pair,"SD J801 VDD coverage")
        edges=row["rising_ns"]
        de=row["edge_error_ns"]
        check(type(edges) is list and len(edges)==75 and all(type(t) is int for t in edges)
              and de>0 and all(2500+2*de<=y-x<=10000-2*de for x,y in zip(edges,edges[1:])),
              "SD J801 clock periods")
        # Relative edge uncertainty guards each clock period. The common
        # edge time budget must also include the entire relative error.
        first=Decimal(edges[0])/1000
        check(de<=tick*1000 and first+pair>=a["access"] and
              abs(first-observations[index])<=pair,"SD J801 first activity")
        check(min(first,a["access"])-stable>=20000+pair and
              min(first,a["access"])-on>=110000+pair,"SD J801 uninterrupted dwell")
        check(row["cmd_index"]==row["cmd_arg"]==0,"SD J801 initial CMD0")
        check(Decimal(edges[-1])/1000+pair<=row["cmd_us"]<=(a["mount"] or a["abort"])-pair,
              "SD J801 command order")
