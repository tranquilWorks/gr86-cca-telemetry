"""Use the same controlled releases with C185 added to the local observers."""
import keeper
from keeper import CHECK,h
import basis as p
import plate as cap
from plate import m,t,ac,ig,r,profiles

common=keeper.reuse('responses')
sets=common.sets
deck=common.deck
corners=common.corners
exercise=common.exercise
launches=common.launches
reduction=common.reduction
motion=common.motion
spectrum=common.spectrum
obs=common.obs
prior=obs.assess


def assess(row):
    prior(row)
    row['local_min_mV']=min(row['local_min_mV'],1000*(row['C185_lo']-3.255))
    row['local_max_mV']=min(row['local_max_mV'],1000*(3.455-row['C185_hi']))
    row['logic_ok']=bool(row['logic_ok'] and min(row['local_min_mV'],row['local_max_mV'])>0.)
    row['power_ok']=row['logic_ok']and row['socket_ok']


obs.assess=assess


def resistors(data):
    options=sets(data)
    for row in common.resistors(data):
        b=options[row['test']]
        load=next(l for l in t.LOSSES if l.label==row['profile'])
        z=cap.package(data,b,load,None,row['band'])
        CHECK(all(z[:,3]==z[:,17 if keeper.cfg.DUAL else 15]),'equal material losses')
        yield row|dict(R185_mOhm=1.e3*z[0,17],L185_nH=1.e3*z[1,17],
                       R216_mOhm=1.e3*z[0,15],L216_nH=1.e3*z[1,15])


# The cold 10 kHz substitution combines high ESR and a sub-nH trim.
# A 12.5 ns RK4 step lies outside the resistive decay region there.
# Keep every physical input unchanged and refine only that pressure.
prior_commands=obs.step_cmd


def low_frequency(data,b,loss,kind,places,band,spacing=.005):
    CHECK(kind=='selected' and band=='lf','low-frequency deck')
    return [ig.pack(data,b,loss,x,places,band)
            for x in profiles.cases(b.t,step=spacing)]


def commands(data,b,loss,kind,places,band):
    choice=low_frequency if band=='lf' else prior_commands
    return choice(data,b,loss,kind,places,band)


obs.step_cmd=commands

