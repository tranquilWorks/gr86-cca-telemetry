"""UTC instants shared by the station, installed phase and traveler."""
import datetime as dt
import re


def now():
    return dt.datetime.now(dt.timezone.utc)


def stamp(value):
    if value.tzinfo is None or value.utcoffset()!=dt.timedelta():
        raise ValueError('aware UTC instant required')
    return value.isoformat(timespec='microseconds').replace('+00:00','Z')


def parse(raw):
    if not isinstance(raw,str) or not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?Z',raw):
        raise ValueError('invalid UTC timestamp')
    return dt.datetime.fromisoformat(raw[:-1]+'+00:00')


def observed(raw):
    value=parse(raw)
    if value>now():
        raise ValueError('future UTC timestamp')
    return value


def end(raw):
    """Conservative end, exclusive, for the delivered precision."""
    precision=len(raw.partition('.')[2].rstrip('Z'))
    return observed(raw)+dt.timedelta(microseconds=10**(6-precision))
