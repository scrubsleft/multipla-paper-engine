"""PAPER_ONLY diagnostic preflight; not a complete MASTER V9 FULL PROVA."""
import argparse
import csv
import hashlib
import io
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from analisi_v90 import numerical_vector, temporal_checks
from raccolta_quote import COLONNE
from evidence_v90 import documentary_gate

def preflight(path, t0, evidence=None):
    evidence = {} if evidence is None else evidence
    if not isinstance(evidence, dict) or any(not isinstance(evidence.get(k, {}), dict) for k in ('calendar','settlement')):
        raise ValueError('BLOCKED_INPUT: malformed evidence')
    document_counts = Counter()
    raw = Path(path).read_bytes()
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")), delimiter=";")
    if not reader.fieldnames or not set(COLONNE).issubset(reader.fieldnames):
        raise ValueError("BLOCKED_INPUT: missing columns")
    groups = defaultdict(list)
    for row in reader:
        if None in row or any(row.get(k) is None for k in COLONNE):
            raise ValueError("BLOCKED_INPUT: malformed row")
        groups[tuple(row[k] for k in ("event_id","mercato","bookmaker","sha256_risposta"))].append(row)
    counts = Counter()
    for rows in groups.values():
        try:
            if any(r["modo"] != "RACCOLTA" for r in rows):
                raise ValueError("MODE")
            numerical_vector(rows)
            reasons = set()
            for row in rows:
                errors, _ = temporal_checks(row,t0)
                reasons.update(errors)
            if reasons:
                counts["TEMPORAL_EXCLUDED"] += 1
            else:
                missing = set()
                for row in rows:
                    missing.update(documentary_gate(row, evidence.get("calendar",{}), evidence.get("settlement",{}), t0))
                document_counts.update(missing)
                counts["DOCUMENTARY_INCOMPLETE" if missing else "EVIDENCE_RECORD_MATCH"] += 1
        except (ValueError, TypeError, KeyError, OverflowError):
            counts["VECTOR_EXCLUDED"] += 1
    return {"mode":"PAPER_ONLY", "stage":"PREFLIGHT_ONLY", "full_status":"INCOMPLETE",
            "sha256_input":hashlib.sha256(raw).hexdigest(),"T0":t0.isoformat(),
            "vectors":len(groups),"counts":dict(counts),"documentary_reasons":dict(document_counts),"verified":0,"lock_created":False}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("csv")
    parser.add_argument("--evidence", help="JSON evidence records; diagnostic only")
    args=parser.parse_args()
    try:
        evidence = json.loads(Path(args.evidence).read_text(encoding="utf-8")) if args.evidence else None
        print(json.dumps(preflight(args.csv,datetime.now(timezone.utc),evidence),indent=2))
    except (OSError,ValueError,csv.Error) as exc:
        print(json.dumps({"mode":"PAPER_ONLY","full_status":"BLOCKED_INPUT","reason":type(exc).__name__}))
        return 2
    return 0

if __name__=="__main__":
    raise SystemExit(main())
