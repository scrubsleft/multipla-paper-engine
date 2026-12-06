"""Documentary evidence gate. Missing evidence never implies certification."""
from analisi_v90 import utc_timestamp
from urllib.parse import urlsplit

def valid_url(value):
    try:
        u=urlsplit(value)
        return u.scheme=="https" and bool(u.hostname) and not u.username and not u.password
    except (ValueError,TypeError):
        return False

def documentary_gate(row, calendar, settlement, t0):
    """Check reviewed evidence records; does not fetch or authenticate sources."""
    reasons=[]
    c=calendar.get(row["event_id"],{})
    try:
        calendar_ok=(c.get("review_status")=="CONFIRMED"
            and valid_url(c.get("url",""))
            and c.get("home")==row["casa"] and c.get("away")==row["trasferta"]
            and c.get("league")==row["campionato"]
            and utc_timestamp(c["kickoff"])==utc_timestamp(row["calcio_inizio_utc"])
            and utc_timestamp(c["reviewed_at"])<=utc_timestamp(t0))
    except (KeyError,ValueError,TypeError,AttributeError):
        calendar_ok=False
    if not calendar_ok:
        reasons.append("CALENDAR_INCOMPLETE")
    s=settlement.get(row["mercato"],{})
    try:
        settlement_ok=(s.get("review_status")=="CONFIRMED"
            and s.get("bookmaker")=="bet365"
            and s.get("scope")=="REGULATION_TIME"
            and valid_url(s.get("url",""))
            and utc_timestamp(s["reviewed_at"])<=utc_timestamp(t0))
    except (KeyError,ValueError,TypeError,AttributeError):
        settlement_ok=False
    if not settlement_ok:
        reasons.append("SETTLEMENT_INCOMPLETE")
    return reasons
