def checks(lo,hi,period,tmin,tmax,ripple,dt,edge,rail_mv,fb_mv,cycles):
    bad=[]
    u=2*(dt+edge)
    if lo-rail_mv*.001<4.90 or hi+rail_mv*.001>5.10:bad.append("rail")
    if cycles<3:bad.append("no-CCM")
    else:
        if period-u<1000:bad.append("frequency")
        if tmin-u<50 or tmax+u>10000:bad.append("on-time")
        if ripple-2*fb_mv<12:bad.append("ripple")
    return bad
