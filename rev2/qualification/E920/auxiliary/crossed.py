"""Ordered trial groups for deterministic parallel solvers."""
from itertools import islice

def batches(source,n):
    a=iter(source)
    while True:
        group=list(islice(a,n))
        if not group:return
        yield group
