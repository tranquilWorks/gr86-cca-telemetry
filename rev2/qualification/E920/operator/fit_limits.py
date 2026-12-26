"""Stage the E9.20 assembly calibration limit without changing E9 or the wire format."""
from hashlib import sha256


# The station rounds channel bounds upward to whole microvolts before any
# CAL VERIFY command. Compare that exact representation, independently of
# float formatting in the report and of the broader per-reading ratio test.
GUARD = '''
def installed_fit(bounds):
    microvolts=[]
    for channel in ("SIG","EXC"):
        value=bounds[channel]
        require(type(value) in (int,float) and .001<=value<=.025,"installed fit channel range")
        uv=round(value*1000000)
        require(uv/1000000==value,"installed fit channel resolution")
        microvolts.append(uv)
    signal,excitation=microvolts
    # (S + 0.94 E)/(4.90 - E) <= 0.00130, with S and E converted to uV.
    require(10000*signal+9413*excitation<=63700000,"installed fit ratio exceeds 0.00130")
'''


def station_text(original):
    if sha256(original.encode()).hexdigest() != "82bba373a7f88092de70bcec5862fb1a3df1c6169fc903ed643a8c31adc8ab23":
        raise ValueError("wrong E9 calibration source")
    changes = [
        ("def parse_final(raw,unit):", GUARD + "\ndef parse_final(raw,unit):"),
        ("    return parsed", """    installed_fit({k:parsed[k][-1] for k in ('SIG','EXC')})
    return parsed"""),
        ("        paired(0)", """        paired(0)
        installed_fit(bounds)"""),
        ("        report['calibrated']=sweep()", """        report['calibrated']=sweep()
        installed_fit(report['calibrated'])"""),
        ("        report['retest']=sweep()", """        report['retest']=sweep()
        installed_fit(report['retest'])""")
    ]
    for old, new in changes:
        if original.count(old) != 1:
            raise ValueError("unexpected station hook " + old)
        original = original.replace(old, new)
    return original
