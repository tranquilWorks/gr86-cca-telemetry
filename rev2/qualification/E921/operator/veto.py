"""Independent first-article proof of the retained card-only hardware veto."""

TRIGGERS={"card010":-5000000,"card030":-5000000,"gate":450000000}
CASES=[(khz,stim,"held")for khz in (10000,20000)for stim in TRIGGERS]
FIELDS=(
    "gate_active_uv gate_cp_low_uv gate_cp_high_uv gate_mr_low_uv gate_mr_high_uv "
    "gate_q_high_uv gate_q_low_uv gate_pg_uv gate_rail_delta_uv gate_shunt_uv "
    "gate_slew_uv_us gate_slew_err_uv_us gate_sink_dc_ua gate_sink_peak_ua gate_sink_err_ua "
    "gate_cp_low_ps gate_cp_high_ps gate_mr_low_ps gate_recovery_ps gate_d_setup_ps "
    "gate_d_hold_ps gate_edge_ps gate_skew_ps gate_ack_ps gate_clear_ps "
    "gate_set_ns gate_sink_ns gate_low_ns gate_stub_uv gate_park_ns "
    "gate_pg_return_ns gate_enable_ns gate_sync_ns gate_time_err_ns gate_span_ns "
    "gate_early gate_rebound gate_mask_errors gate_unresolved gate_reset gate_false_credit"
).split()


def verify(d,stim,check):
    """Use positive timing and voltage errors, including on held levels."""
    g=lambda k:d['gate_'+k]
    u=d["level_err_uv"]
    e=d["edge_err_ns"]+d["skew_ns"]
    span=2*e
    # The observer on U808 has separate active and trigger level
    # requirements from U806 and from the two data channels.
    check(5*g("active_uv")>=9*u>0 and 5*g("active_uv")<=d["logic_max_uv"]+10*u and
          0<=g("cp_low_uv")<=900000-u and g("cp_high_uv")>=2000000+u and
          0<=g("mr_low_uv")<=900000-u and g("mr_high_uv")>=2000000+u and
          g("q_high_uv")>=2000000+u and 0<=g("q_low_uv")<=450000-u and
          max(g("cp_high_uv"),g("mr_high_uv"),g("q_high_uv"))<=d["logic_max_uv"]+2*u,
          "veto logic levels")
    check(0<=g("pg_uv")<=400000-u and 4*(g("pg_uv")+u)<=d["logic_min_uv"]-u and
          0<=g("shunt_uv")<=360000-u,"veto PG and shunt")
    # U809 is open-drain. Bound settled current and direct local
    # VOL together. Include displacement in the separate absolute peak.
    check(0<g("sink_err_ua")<g("sink_dc_ua")<=2700-g("sink_err_ua") and
          g("sink_dc_ua")<=g("sink_peak_ua")<=20000-g("sink_err_ua"),
          "veto shunt current")
    # Trigger on the comparator differential with sufficient uncertainty,
    # or force the logic drop independently with the card still healthy.
    nominal={"card010":10000,"card030":30000}.get(stim)
    v,du=g("slew_uv_us"),g("slew_err_uv_us")
    if nominal is not None:
        check(0<du<v and v-du>=nominal and v+du<=nominal+1000,
              "veto slew coverage")
        # Time the actual comparator differential, not the socket slope.
        # Under a steady reference, the fitted 40.7k / 10k divider passes
        # only ~0.197 of that fall. Use the lower measured floor whenever
        # movement or uncertainty leaves less than this conservative cap.
        check(d["slew_floor_uv_us"]<=nominal*19//100,"veto differential slew")
    elif stim=="open":
        # The actual loaded slew varies with Ceff and demand. The
        # supplemental checker independently binds its measured band.
        check(0<du<v and 100*d["slew_floor_uv_us"]<=19*(v-du),
              "veto differential slew")
    else:
        check(v==du==0 and abs(d["clock_sel_ns"])<=e+d["origin_err_ns"],"forced gate origin")
    check(0<=g("rail_delta_uv")<=300000-2*u and d["od15_ns"]==0 and
          max(abs(d["logic_min_uv"]-d["clock_supply_min_uv"]),
              abs(d["logic_max_uv"]-d["clock_supply_max_uv"]))<=g("rail_delta_uv")+2*u,
          "veto rail mismatch")
    # Direct differential CP/MR timing includes instrument skew at each end.
    t=g("skew_ps")
    check(t>0 and min(g("cp_low_ps"),g("cp_high_ps"))>=400+2*t and
          g("mr_low_ps")>=800+2*t and g("d_setup_ps")>=500+2*t and
          min(g("recovery_ps"),g("d_hold_ps"))>=2*t and
          2*t<g("edge_ps")<=3000-2*t,"veto capture aperture")
    check(2*t<=g("ack_ps")<=40000-2*t and 2*t<=g("clear_ps")<=40000-2*t,
          "veto clear timing")
    # A gate going LOW is sufficient evidence of the electrical veto
    # only with independent observation of the retained state and sink.
    sel=d["clock_sel_ns"]
    q,sink=g("set_ns"),g("sink_ns")
    check(d["arm_ns"]+span<q and max(q,sink)<=d["through_ns"]-span and
          q<=sel+40-span and sink<=sel+120-span and
          q+span<=sink and sink+span<=d["core_ns"] and
          max(d["core_ns"],d["clear_ns"])<=sel+400-span and d["on_ns"]<=sel+500-span,
          "veto latency")
    check(max(d[k] for k in ("clock_vil_ns","bus_open_ns","last_pass_ns","sel4_ns","sel10_ns"))+
          e+d["origin_err_ns"]<=800,"veto signal isolation")
    check(not any(g(k) for k in ("early","rebound","mask_errors","unresolved","reset","false_credit")),
          "veto mask or continuity")
    # GPIO42 must be withdrawn by the actual worker. Include both channel
    # errors to prove CLK was LOW before release and remains low through
    # the switch transition. A hardware stimulus may not stand in for it.
    req=1000*d["q_ns"]+d["gpio_offset_ps"]
    unc=1000*e+d["gpio_err_ps"]
    check(0<=g("stub_uv")<=300000-u and
          d["link_last_ns"]+span<g("low_ns") and
          1000*(g("low_ns")+e)<req-unc and
          1000*(g("park_ns")-e)>=req+unc+2200000 and
          g("park_ns")+span<=d["through_ns"],"veto MCU withdrawal")
    # An independent longer trace spans the restored PG and worker.
    # Require a complete socket discharge, a fresh request and a fresh
    # durable session. Keep the five-second bound on the loss clock.
    reboot=g("time_err_ns")
    ready,en,sync,covered=(g(k) for k in ("pg_return_ns","enable_ns","sync_ns","span_ns"))
    check(reboot>0 and 1000*(ready-reboot)>=req+unc and
          1000*(en-reboot-180000000)>=req+unc and
          en-ready>=30000000+2*reboot and
          sync-en>=110000000+2*reboot and
          sync+reboot+d["origin_err_ns"]<=5000000000 and covered-sync>=2*reboot,
          "veto automatic recovery")
    # Timing plausibility in the issued worker, in addition to all
    # independent measured minima above. One possible microsecond
    # lost at each esp_timer_get_time deadline and the full 250 ppm
    # correction. An early RTOS wake rechecks the same deadline.
    ps_us=999750
    dwell_ps=((152000-1)+(32000-1))*ps_us
    check(1000*(en+reboot)-(req-unc)>dwell_ps,"veto worker rearm")
    # writeSession starts its timer after the new segment header.
    # millis() can lose nearly one millisecond at the lower edge.
    # A full queue flushes writes, but does not commit this session.
    commit_us=999000
    # At least 74 periods precede the first command. Serialize the
    # mandatory native command frames on CMD, including the shorter
    # and R2 responses. No DAT0, turnaround or RTOS delay credit.
    cycles=74+14*48+7*48+2*136-1
    spare_ps=1000*(sync-en+2*reboot)-(112000-1+commit_us)*ps_us
    check(spare_ps*321600>cycles*10**12,"veto worker sync")
    # All three low intervals describe this interruption only. A fresh
    # durable sync requires an operating clock and a recharged socket.
    # Positive evidence ends before the new sync even after opposing
    # endpoint errors. There is no inferred first bit at enable.
    last=max(g("park_ns")+e,d["off_until_ns"]+e,
             d["switch_through_ns"]+d["switch_err_ns"])
    check(last<sync-reboot,"veto recovery overlap")
    check(1000*(sync-reboot-last)>commit_us*ps_us,"veto header timer")
