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

EXPECTED = {"1X2": ("1","X","2"), "O/U 2,5": ("Over","Under"),
            "BTTS": ("Si","No"), "Doppia chance": ("1X","12","X2")}

def numerical_vector(rows):
    """Validate one response group; documentary admission is deliberately separate."""
    if not rows:
        raise ValueError("EMPTY")
    keys = ("event_id","mercato","bookmaker","sha256_risposta")
    if any(not rows[0].get(k) for k in keys):
        raise ValueError("IDENTITY")
    if any(any(r.get(k)!=rows[0][k] for k in keys) for r in rows):
        raise ValueError("PAIRING")
    expected = EXPECTED.get(rows[0]["mercato"])
    if expected is None:
        raise ValueError("MARKET")
    unique = {}
    for row in rows:
        e = row["esito"]
        if e in unique and unique[e] != row:
            raise ValueError("PARKED_DUPLICATE")
        unique[e] = row
    if set(unique) != set(expected):
        raise ValueError("PAIRING")
    if any(r["attiva"] != "SI" for r in unique.values()):
        raise ValueError("ATTIVO")
    q = tuple(float(unique[e]["quota"]) for e in expected)
    if any(not math.isfinite(x) or x<=1 for x in q):
        raise ValueError("QUOTA")
    return expected, q, None if rows[0]["mercato"]=="Doppia chance" else devig(q)

CONSENSUS_BOOKS = frozenset(("pinnacle","1xbet","betano","sbobet","bwin","unibet","888sport"))

def consensus_summary(vectors, event_id, market, response_hash):
    """Summarize certified probability vectors; never certify input evidence."""
    books = {}
    expected = EXPECTED[market]
    for v in vectors:
        if (v["event_id"], v["market"], v["response_hash"]) != (event_id, market, response_hash):
            continue
        if v["state"] != "VERIFIED" or v["bookmaker"] not in CONSENSUS_BOOKS:
            continue
        p = tuple(v["power"])
        total = 2 if market == "Doppia chance" else 1
        if len(p)!=len(expected) or any(not math.isfinite(x) or not 0<x<1 for x in p) or abs(sum(p)-total)>TOL:
            raise ValueError("Invalid certified probability vector")
        if v["bookmaker"] in books and books[v["bookmaker"]] != p:
            raise ValueError("Conflicting certified bookmaker vectors")
        books[v["bookmaker"]] = p
    if len(books)<5:
        return None
    values = tuple(books[b] for b in sorted(books))
    def mean(ps):
        m = tuple(math.fsum(col)/len(ps) for col in zip(*ps))
        return tuple(x/sum(m) for x in m) if market != "Doppia chance" else m
    center = mean(values)
    loo = tuple(mean(values[:i]+values[i+1:]) for i in range(len(values)))
    return {"n_book":len(values), "outcomes":expected, "mean":center,
            "min":tuple(map(min,zip(*values))), "max":tuple(map(max,zip(*values))),
            "loo_min":tuple(map(min,zip(*loo))), "loo_max":tuple(map(max,zip(*loo))),
            "sincronia_tipo":"RISPOSTA_UNICA"}

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

def utc_timestamp(value):
    dt = datetime.fromisoformat(value.replace("Z","+00:00")) if isinstance(value,str) else value
    if not isinstance(dt,datetime) or dt.utcoffset() is None:
        raise ValueError("TIMEZONE_REQUIRED")
    return dt.astimezone(timezone.utc)

def temporal_checks(row, t0, final_at=None):
    """Return temporal exclusions and diagnostic labels; no documentary certification."""
    t0 = utc_timestamp(t0)
    acquired = utc_timestamp(row["acquired_at_utc"])
    kickoff = utc_timestamp(row["calcio_inizio_utc"])
    reasons, labels = [], []
    if acquired > t0:
        reasons.append("FUTURE_SNAPSHOT")
    elif t0-acquired > timedelta(minutes=60):
        reasons.append("QUOTA_VECCHIA")
    if kickoff <= max(t0, acquired):
        reasons.append("PREMATCH")
    rome = ZoneInfo("Europe/Rome")
    if (kickoff.astimezone(rome).date()-t0.astimezone(rome).date()).days not in (0,1):
        reasons.append("CALENDAR_WINDOW")
    if row.get("changed_at_utc"):
        changed = utc_timestamp(row["changed_at_utc"])
        if changed > acquired:
            reasons.append("FUTURE_PRICE_CHANGE")
        elif acquired-changed > timedelta(hours=48):
            labels.append("PREZZO_FERMO")
    if final_at is not None:
        final = utc_timestamp(final_at)
        if final < t0:
            raise ValueError("FINAL_BEFORE_T0")
        if kickoff-final < timedelta(minutes=30):
            reasons.append("FINAL_MARGIN")
    return reasons, labels
