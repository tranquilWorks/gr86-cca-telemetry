"""Inspect independently captured J801 startup edges on the cycle clock.

This module is staged alongside sd_start.py for first articles and routine
units. Its synthetic captures live only in the staged test fixture.
"""
from decimal import Decimal
from sd_link import verify as verify_link


def verify(rows, history, observations, tick, check, worker, synced, closed):
    """Require a real ramp and 74 full clock periods for EVERY accessed card."""
    tick=Decimal(tick)
    pair=2*tick
    fields=set("attempt off_us off_max_mv t10_us v05_us t90_us stable_us through_us min_mv max_mv error_mv cmd_us idle_end_us if_cond_us id_last_us cmd_index cmd_arg edge_error_ns rising_ns cmd_high monotone link park_ns parked_mv socket_idle_mv stray_clk".split())
    check(type(rows) is list and len(rows)==sum(a["access"] is not None for a in history),
          "SD J801 access coverage")
    n=0
    prior=None
    coverage=None
    for index,a in enumerate(history,1):
        last=prior
        if a["enable"] is not None:
            prior=a.get("abort")
        if a["access"] is None:
            continue
        row=rows[n]
        n+=1
        check(type(row) is dict and set(row)==fields and
              all(type(row[k]) is int for k in fields-{"rising_ns","monotone","cmd_high","link"}) and
              row["attempt"]==index and row["monotone"] is True and row["cmd_high"] is True,
              "SD J801 fields or order")
        off,on=row["off_us"],a["enable"]
        err=row["error_mv"]
        check(err>0 and 0<=row["off_max_mv"]<=300-err and worker+pair<=off and on-off>=1000+pair and
              (last is None or last+pair<=off<=last+140000-pair),
              "SD J801 discharge")
        # The previous powered window cannot still promise 2.7 V when
        # this independently sampled off interval already promises 0.30 V.
        check(coverage is None or coverage+pair<=off,"SD J801 overlapping discharge")
        coverage=row["through_us"]
        if a.get("abort") is not None:
            check(coverage+2*pair<=a["abort"]+140000,"SD J801 impossible shutdown")
        lo,half,hi,stable=(row[k] for k in ("t10_us","v05_us","t90_us","stable_us"))
        check(on+pair<=lo and lo+pair<=half and half+pair<=hi and hi+pair<=stable,
              "SD J801 ramp order")
        check(100+pair<=stable-half<=35000-pair,"SD J801 ramp duration")
        check(2700+err<=row["min_mv"]<=row["max_mv"]<=3600-err and
              closed-pair>=row["through_us"]>=(max(a["sync"],synced) if a["sync"] else a["abort"])+pair,"SD J801 VDD coverage")
        edges=row["rising_ns"]
        de=row["edge_error_ns"]
        check(type(edges) is list and len(edges)==75 and all(type(t) is int for t in edges)
              and de>0 and all(2500+2*de<=y-x<=10000-2*de for x,y in zip(edges,edges[1:])),
              "SD J801 clock periods")
        # Preserve the broad startup range. Separately match the fitted
        # 320 kHz selector, including ±0.5% and the error on both edges.
        # Integer cross-products avoid rounding a failing rate into range.
        def supported(span,periods):
            return (318400*(span+2*de)<=1_000_000_000*periods<=321600*(span-2*de))
        check(supported(edges[-1]-edges[0],74),"SD J801 selector average")
        check(all(supported(y-x,1) for x,y in zip(edges,edges[1:])),"SD J801 selector period")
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

        # Pin-low confirmation is a measured interval before the actual
        # enable, on the same relative timebase as the captured edges.
        check(2*de<row["park_ns"]<=(on-off-pair)*1000 and
              0<=row["parked_mv"]<=300-err and
              0<=row["socket_idle_mv"]<=300-err and row["stray_clk"]==0,
              "SD J801 clock parking")
        link=row["link"]
        reserve=verify_link(link,320,check,reply=bool(a["mount"]))
        identification(row,a,pair,check)
        # Independent high-resolution summaries and the retained first
        # 74 periods must overlap even when separately rounded.
        low=link["link_period_min_ps"]-reserve
        high=link["link_period_max_ps"]+reserve
        ppm=link["link_ppm"]
        check(all((y-x-2*de)*10**9<=high*(1000000+ppm) and
                  low*(1000000-ppm)<=(y-x+2*de)*10**9
                  for x,y in zip(edges,edges[1:])),"SD J801 pulse mismatch")


def identification(row,attempt,pair,check):
    """Count only CMD and DAT0 transfer bits at the actual 320 kHz rate.

    The clocks before each command, bus turnaround and an identification
    timeout are not transferred bits. A native command occupies all 48 CMD
    edges. Observe an interrupted attempt only through the prefix reached.
    """
    first,idle,cond,last=(row[k] for k in ("cmd_us","idle_end_us","if_cond_us","id_last_us"))
    link=row["link"]
    tx,rx=(link[k] for k in ("link_tx_edges","link_rx_edges"))
    mounted=attempt["mount"] is not None
    limit=attempt["mount"] if mounted else attempt["abort"]
    check(first<=last<=limit-pair and idle>=0 and cond>=0 and
          (not idle or first+pair<=idle<=last) and
          (not cond or idle>0 and idle+pair<=cond<=last),"SD J801 identification order")

    def places(span):
        # A sampling window with N bits takes at least N-1 periods.
        # Allow both timestamp errors when disproving impossible counts.
        return 1+int((span+pair)*321600//1000000)

    # Before clock selection the host sends commands on CMD only. Give
    # an interrupted capture both lines for RX and every instant between
    # endpoints, except the observed quiet interval, if already reached.
    available=places(idle-first)+places(last-cond) if cond else places(last-first)
    check(tx<=available and tx+rx<=2*available,"SD J801 identification capacity")
    if idle:
        # The logger's CMD0, the driver's CMD52 and then its own CMD0.
        check(tx>=3*48 and (idle-first-pair)*321600>=143*1000000,
              "SD J801 driver idle")
    if cond:
        # Successful native CMD0 waits 20 ticks before CMD8. A first
        # partial tick costs one, then take 250 ppm off the remaining
        # 19 ms. Require this measured gap. This is a commissioning
        # criterion, not a wall-time guarantee under delayed tick service.
        check(1000000*(cond-idle-pair)>=19000*999750,"SD J801 idle interval")
    if not mounted:
        return
    # Mandatory SD-memory subset including IF_COND, CMD5, one ACMD41
    # pair, CID, RCA, CSD, SELECT and one SCR pair and the first CMD13 status. Allow a failed SDIO
    # probe and no CMD8 reply. CID/CSD are R2. SCR is 8 bytes plus start,
    # CRC16 and end on DAT0. Ignore other responses in the lower bound.
    check(idle and cond,"SD J801 missing driver chronology")
    check(tx>=14*48 and tx%48==0 and rx>=7*48+2*136+82,
          "SD J801 identification frames")
    # CMD is half-duplex. Even granting the earliest possible retry
    # before the quiet gap, at least these responses must fit after it.
    before=places(idle-first)//48
    commands=max(11*48,tx-before*48)
    check((last-cond-pair)*321600 >= (commands+7*48+2*136-1)*1000000,
          "SD J801 response interval")
