"""Decode records without silently discarding contradictory fields."""
import csv
import json


def unique(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError('duplicate JSON key '+key)
        result[key] = value
    return result


def invalid(value):
    raise ValueError('nonfinite JSON number '+value)


def loads(data):
    return json.loads(data, object_pairs_hook=unique, parse_constant=invalid)


def records(stream):
    reader = csv.DictReader(stream, strict=True)
    keys = reader.fieldnames
    if not keys or len(set(keys))!=len(keys) or any(not k or k.strip()!=k for k in keys):
        raise ValueError('ambiguous CSV headers')
    for row in reader:
        if None in row or None in row.values():
            raise ValueError('CSV row width at line '+str(reader.line_num))
        yield row
