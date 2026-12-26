"""Higher-C storage and centre-of-band differential-capacitance challenges."""
from itertools import product
import aperture as ap
import veto


def branches(data):
    import opening,mixed
    k=dict(opening.selected())['V11960']|dict(v=4.70)
    wire=ap.w.residual(17,None,k)
    # Keep the added resistance off the card, contact and switch paths.
    # The radial resistors are each twice the parallel equivalent.
    b=mixed.make(data,'minimum',temp=-55)
    for cap,direct,values in ((8.08,.312,(330.,680.)),
                              (8.08,3.432,(330.,680.)),
                              (15.74458478208,3.15468,(600.,640.,820.)),
                              (34.788,3.588,(820.,910.,1000.,1200.))):
        for channel,r in product(ap.CHANNELS,values):
            yield b,k,cap,channel+wire,r,direct,.005
    for channel in ap.CHANNELS:
        yield b,k,34.788,channel+wire,1000.,3.588,.0025
    # Outward 3.3 V bank capacitance and socket storage can coexist.
    b=mixed.make(data,'upper',delta=1.608)
    for channel in ap.CHANNELS:
        yield b,k,34.788,channel+wire,1000.,3.588,.005


def unload():
    # Neither exact endpoint has room for physical measurement error.
    # Place an additional trial at the midpoint including direct bypass.
    for direct,channel,r in ((.312,160.,330.),(.312,200.,330.),(3.432,200.,330.),
                             (.312,160.,680.),(3.432,200.,680.)):
        yield 8.08,direct,channel,r,.005,2.,.25
    # High capacitance, unsuppressed bypass and direct switch extremes.
    for channel in (90.,200.):
        yield 34.788,3.588,channel,1000.,.005,2.,.25


def high(data):
    yield from ap.output(18,data,branches,'P')


def opened(data):
    yield from veto.output(data,unload,'X')



def service(data):
    # Share the same temperature and manufacturer bias between the
    # switched bank and both direct banks, preserving the service corners.
    import supply
    from opening import selected
    k=dict(selected())['V11960']
    for name,t,scale,tol,channels in (('room',25,.78,1.,(90.,155.)),
                                       ('cold',-40,.542,1.1,(125.,200.)),
                                       ('hot',125,1.1,1.1,(160.,200.))):
        b=supply.common(data,17,t,name,tol)
        k1=k|dict(temp=t,copper=scale,v=4.7)
        wire=ap.w.residual(17,b,k1)
        small=b.t.cap[7]-2*b.unit
        ap.h.check(0.<small<.5,'ordinary socket bypass')
        for channel,r,media in product(channels,(0.,330.,470.,680.,1000.),(0.,3.12)):
            yield b,k1,b.t.cap[7]+media,channel+wire,r,small+media,.005


def correlated(data):
    yield from ap.output(18,data,service,'C')


def trade():
    # Repeat the rarefied support for upper switched capacitance at
    # the differential fixture midpoint. The high resistances are useful
    # only if they also leave the required real-time droop aperture.
    for direct,channel,r in ((.312,90.,1000.),(.312,200.,1000.),
                             (3.432,200.,1000.),(3.432,200.,1200.),
                             (.312,160.,470.),(3.432,200.,470.)):
        yield 8.08,direct,channel,r,.005,2.,.25


def crossings(data):
    yield from veto.output(data,trade,'T')

