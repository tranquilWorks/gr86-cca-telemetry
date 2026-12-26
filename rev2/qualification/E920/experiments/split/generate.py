"""Generate the two raw signed studies for an engineering review."""
import csv
from io import StringIO
import sys
from circuits import HERE, full


def encode(rows):
    out = StringIO()
    writer = csv.DictWriter(out, list(rows[0]), lineterminator='\n')
    writer.writeheader()
    for row in rows:
        writer.writerow({k:format(v,'.11g') if isinstance(v, float) else v for k,v in row.items()})
    return out.getvalue().encode()


def write(jobs):
    assert __debug__ and 1 <= jobs <= 4
    for name, rows in zip(('cuts','receive','held'),full(jobs),strict=True):
        print(name, len(rows))
        (HERE / (name+'-HOLD.csv')).write_bytes(encode(rows))


if __name__ == '__main__':
    write(int(sys.argv[1]))
