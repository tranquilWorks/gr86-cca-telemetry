"""235 uF secondary charge and logic overlap on the extracted circuit."""
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
import csv
import shutil
import sys

from inlet import HERE,require,write


def trials(label):
    for fs,sec,style in product((.44,.56),(570.,1090.),('lower','upper','quarter')):
        job=('1V8',True,.5 if fs==.44 else 0.,16.,sec,'resonant',3.,25.,'none')
        yield job,style,235.,0,fs,376.,.08,.0013


def inspect(rows):
    import physical
    from input_native import service
    eligible=[]
    require(len(rows)==12,'charge cases')
    for row,trial in zip(rows,trials(None)):
        settings,style,cap,late,fs,bulk,esr,extra=trial
        val=lambda k:float(row[k])
        require(val('cap3_high_uF')==cap and val('late')==late and val('primary_kHz')==1000.*fs
              and val('pwm')==settings[4] and val('additional_3V3_mA')==1000.*extra
              and row['style']==style and abs(930.-1000.*val('inclusive128_A')-val('shunt_spare_mA'))<2.e-5,
              'secondary identity')
        if style!='quarter':
            require(physical.decision(row),'power challenge failed')
            eligible.append(row)
    service('burden',eligible)
    require(len(eligible)==8 and any(r['conditional_screen']=='False' for r in rows),
            'startup adversity')
    return eligible


def main(update):
    import input_tps as t
    import input_socket as slot
    sys.path.insert(0,str(HERE.parent/'thermal'))
    import artwork
    artwork.toolcheck()
    saved=t.STYLES
    try:
        t.STYLES=dict(saved)
        for k,a,b in (('lower',.30,.55),('upper',.40,.68)):
            t.STYLES[k]=(*saved['hot'][:6],a/.79,b/.79,4.352)
        for width in ('80',''):
            with TemporaryDirectory() as tmp:
                base=Path(tmp)
                for k in ('native','terminals','returns'):
                    shutil.copyfile(HERE/('pwm'+width+'-'+k+'-HOLD.csv'),base/('pwm-'+k+'-HOLD.csv'))
                runs=slot.solve(base,base/'work','hot',trials,False)
                name='pwm'+width+'-burden-HOLD.csv'
                write(base/name,runs)
                with (base/name).open() as f:
                    passed=inspect(list(csv.DictReader(f)))
                if update:shutil.copyfile(base/name,HERE/name)
                require((base/name).read_bytes()==(HERE/name).read_bytes(),'burden stale')
                print(name,len(passed),min(float(x['shunt_spare_mA'])for x in passed),flush=True)
    finally:
        t.STYLES=saved


if __name__=='__main__':
    require(sys.argv[1:] in ([],['--write']),'options')
    main(bool(sys.argv[1:]))
