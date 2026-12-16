"""Independent tests of probe zero, switch evidence and load separation."""


def check_isolation(trial):
    def peak(**changes):
        rows=trial.rows('power_peaks')
        rows[0].update(changes)
        return rows

    for value,reason in [('.1',''),('-.1',''),('5',''),('-5',''),('5.000001','boot isolation'),('-5.000001','boot isolation')]:
        trial(f'Q2 isolated {value} +/- 5 mA at 80 mA bulk',reason,dict(power_peaks=peak(sd_mA=value)))
    for value,reason in [('10.100001',''),('10.1','overlaps'),('10.099999','overlaps')]:
        rows=peak(sd_mA='.1')
        rows[27].update(sd_mA=value)
        trial(f'Q2 loaded {value} +/- 5 mA versus off upper 5.1',reason,dict(power_peaks=rows))
    for value,reason in [('0','unresolved load'),('8','overlaps'),('10.1','overlaps'),('10.100001','')]:
        rows=peak(sd_mA='.1')
        assert rows[11]['t_us']=='10000'
        rows[11].update(sd_mA=value,sd_traffic=1)
        trial(f'Q2 additional traffic {value} +/- 5 mA outside trigger bracket',reason,dict(power_peaks=rows))
    for name,update in [('switch evidence missing',dict(sd_enabled='')),
                        ('enabled',dict(sd_enabled='1')),('activity',dict(sd_traffic='1'))]:
        trial('Q2 ramp '+name,'boot isolation',dict(power_peaks=peak(**update)))
    for update in [dict(enabled='1'),dict(traffic='write',bytes=512),dict(enabled='')]:
        activity=trial.rows('sd_activity')
        activity[0].update(update)
        trial('Q2 conflicting boot '+str(update),'boot isolation',dict(sd_activity=activity))
    for label,change in [('drift',dict(offset_mA='3.001')),('zero uncertainty',dict(offset_u='0')),
                         ('unbudgeted',dict(offset_mA='2.1')),('wrong clock',dict(clock='other')),
                         ('clip',dict(clipped='1')),('missing offset',dict(offset_mA='')),
                         ('late first zero',dict(t_us='0'))]:
        rows=trial.rows('probe_zero')
        rows[0].update(change)
        trial('Q2 probe '+label,'probe zero',dict(probe_zero=rows))
    for value,reason in [('.5',''),('.500001','renewed charging')]:
        rows=peak(sd_mA='.1')
        rows[27].update(charge_upper_mA=value,bulk_upper_mA='4')
        trial('Q2 traffic charge '+value+' mA at 4 mA total',reason,dict(power_peaks=rows))
    rows=peak(sd_mA='.1')
    rows[27].update(sd_traffic='0')
    trial('Q2 no bracketed decoded activity','unresolved load',dict(power_peaks=rows))
