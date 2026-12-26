"""Guard default-speed SD pin timing on raw A01 and A08 captures.

All distances are in picoseconds. Compare the independent extrema in
integer arithmetic. Treat skew and both edge errors as adverse, even
when an instrument happens to use one time origin for both channels.
"""
FIELDS=("link_period_min_ps link_period_max_ps link_high_ps link_low_ps "
        "link_rise_ps link_fall_ps link_setup_ps link_hold_ps "
        "link_tod_min_ps link_tod_max_ps link_rx_setup_ps link_rx_hold_ps "
        "link_sample_ps link_threshold_ps link_quant_ps link_skew_ps link_ppm "
        "link_level_uv link_error_uv link_card_ff link_total_ff link_err_ff "
        "link_tx_edges link_rx_edges link_unresolved").split()
RESPONSE=("link_tod_min_ps","link_tod_max_ps","link_rx_setup_ps","link_rx_hold_ps")
SCALE=1000000


def verify(d,khz,check,reply=True):
    check(type(d) is dict and d.keys()==set(FIELDS) and all(
          type(x) is int and 0<=x<=10**12 for x in d.values()),"SD link fields")
    check(type(khz) is int and khz in (320,10000,20000),"SD link rate")
    check(not d["link_unresolved"] and d["link_tx_edges"]>0,"SD link coverage")
    # Include sample bracketing, vertical uncertainty projected onto the
    # local slope, endpoint rounding and relative interchannel deskew.
    sample,level,quant,skew,ppm=(d[k] for k in
        ("link_sample_ps","link_threshold_ps","link_quant_ps","link_skew_ps","link_ppm"))
    check(min(sample,level,quant,skew,ppm)>0 and ppm<SCALE,"SD link uncertainty")
    guard=2*(sample+level+quant)+skew
    def lower(v):
        return (v-guard)*(SCALE-ppm)

    def upper(v):
        return (v+guard)*(SCALE+ppm)
    short,long=(d[k] for k in ("link_period_min_ps","link_period_max_ps"))
    check(short<=long and 199*khz*upper(long)<=200*10**9*SCALE<=201*khz*lower(short),
          "SD link period")
    lo,hi,rise,fall=(d[k] for k in ("link_low_ps","link_high_ps","link_rise_ps","link_fall_ps"))
    check(lower(min(lo,hi))>=10000*SCALE and lo+hi<=short and
          lower(min(rise,fall))>0 and upper(max(rise,fall))<=10000*SCALE,"SD link clock")
    tx,hold=d["link_setup_ps"],d["link_hold_ps"]
    check(lower(min(tx,hold))>=5000*SCALE and tx+hold<=long,"SD link card timing")
    check(d["link_level_uv"]>d["link_error_uv"]>0,"SD link threshold")
    load=d["link_err_ff"]
    check(0<load<d["link_card_ff"]<=10000-load and
          d["link_card_ff"]+2*load<=d["link_total_ff"]<=40000-load,"SD link load")
    if not d["link_rx_edges"]:
        check(not reply and not any(d[k] for k in RESPONSE),"SD link missing response")
        return guard
    first,last,setup,hold=(d[k]for k in RESPONSE)
    # The input window is referred to the calibrated S3 sampling
    # aperture, not an assumed sample at an unshifted clock edge.
    check(first<=last and lower(first)>=0 and
          upper(last)<=(50000 if khz==320 else 14000)*SCALE,"SD link response delay")
    check(lower(min(setup,hold))>0 and setup+hold<=long,"SD link host aperture")
    return guard
