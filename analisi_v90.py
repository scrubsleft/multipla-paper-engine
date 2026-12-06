"""MASTER V9.0 numerical primitives. No documentary certification or API calls."""
import math

TOL = 1e-9

def root_decreasing(fn, lo, hi):
    if fn(lo) < 0 or fn(hi) > 0:
        raise ValueError("Root not bracketed")
    for _ in range(200):
        mid = (lo + hi) / 2
        v = fn(mid)
        if abs(v) < 1e-13:
            return mid
        if v > 0:
            lo = mid
        else:
            hi = mid
    raise ValueError("Nonconvergence")

def devig(quotes):
    q = tuple(float(x) for x in quotes)
    if len(q) not in (2, 3) or any(not math.isfinite(x) or x <= 1 for x in q):
        raise ValueError("Invalid quotes")
    r = tuple(1/x for x in q)
    s = sum(r)
    if s <= 1:
        raise ValueError("Nonpositive overround")
    hi = 2.
    while sum(x**hi for x in r) > 1:
        hi *= 2
        if hi > 1e12:
            raise ValueError("Power not bracketed")
    k = root_decreasing(lambda k: sum(x**k for x in r)-1, 1., hi)
    def shin(z):
        return tuple(2*x*x/s/(math.sqrt(z*z+4*(1-z)*x*x/s)+z) for x in r)
    z = root_decreasing(lambda z: sum(shin(z))-1, 0., 1.-1e-15)
    out = {"power": tuple(x**k for x in r), "shin": shin(z),
           "proportional": tuple(x/s for x in r)}
    for p in out.values():
        if abs(sum(p)-1)>TOL or any(not 0<x<1 or x*y>=1 for x,y in zip(p,q)):
            raise ValueError("Numerical audit failed")
    return out

def double_chance(p):
    if len(p)!=3 or abs(sum(p)-1)>TOL:
        raise ValueError("Expected normalized 1X2")
    return (p[0]+p[1], p[0]+p[2], p[1]+p[2])
