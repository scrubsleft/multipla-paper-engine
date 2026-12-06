"""Confronto PAPER_ONLY delle selezioni bloccate, prima del primo incontro."""
import csv
import hashlib
import io
import json
import math
import os
import subprocess
import time
from collections import defaultdict
from datetime import timedelta
from pathlib import Path

import raccolta_quote as rq

OUTPUT = Path("data/prematch")
USO = Path("data/uso.csv")
HEADER = ["ora_utc", "modo", "chiave", "richieste"]


def rows(raw):
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig")), delimiter=";"))


def timestamp(value):
    dt = rq.ora(value)
    if dt.tzinfo is None:
        raise ValueError("orario senza fuso")
    return dt


def locked_pairs(registry, calendar, now):
    run = registry.stem.removeprefix("registro_v91_")
    lock_path = registry.with_name(f"lock_{run}.csv")
    if not lock_path.is_file():
        return
    locks = rows(lock_path.read_bytes())
    if len(locks) != 1 or locks[0]["run_id"] != run:
        return
    lock = locks[0]
    elapsed = now - timestamp(lock["lock_at"])
    if not timedelta(0) <= elapsed <= timedelta(days=3):
        return
    raw = registry.read_bytes()
    if hashlib.sha256(raw).hexdigest() != lock["sha256_registro"]:
        raise ValueError("hash registro diverso")
    groups = defaultdict(list)
    for row in rows(raw):
        label = row["candidata"].strip().upper()
        if label in ("A", "B", "C") and row["bookmaker"].lower() == "bet365":
            groups[label].append(row)
    for label, legs in groups.items():
        if len(legs) != 2 or legs[0]["event_id"] == legs[1]["event_id"]:
            continue
        fixtures = [calendar.get(row["event_id"], {}) for row in legs]
        if not all(f.get("fixtureId") == r["event_id"] and
                   timestamp(f["startTime"]) == timestamp(r["calcio_inizio"]) and
                   r["run_id"] == run and r["sha256_input"] == lock["sha256_input"]
                   for f, r in zip(fixtures, legs)):
            continue
        first = min(timestamp(f["startTime"]) for f in fixtures)
        if timedelta(minutes=45) <= first - now <= timedelta(minutes=70):
            yield run, label, legs, fixtures, first


def allocate(keys, now, cap):
    # Usa la stessa numerazione degli slot non vuoti del raccoglitore V9.1.
    counts = [0] * len(keys)
    with USO.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, delimiter=";")
        if reader.fieldnames != HEADER:
            raise ValueError("registro consumi non valido")
        for r in reader:
            slot, n = int(r["chiave"]), int(r["richieste"])
            if slot not in range(1, 4) or n < 0:
                raise ValueError("registro consumi non valido")
            if timestamp(r["ora_utc"]).strftime("%Y-%m") == now.strftime("%Y-%m") and slot <= len(keys):
                counts[slot - 1] += n
    slots = []
    for i, used in enumerate(counts):
        slots.extend([i] * min(2 - len(slots), max(0, cap - used)))
    return slots


def write_json(path, value):
    with path.open("x", encoding="utf-8") as f:
        json.dump(value, f, ensure_ascii=False, indent=2)
        f.write("\n")


def publish(paths, message):
    subprocess.run(["git", "add", "--", *paths], check=True)
    subprocess.run(["git", "commit", "-m", message, "--", *paths], check=True)
    subprocess.run(["git", "push", "origin", "HEAD:refs/heads/main"], check=True)


def collect(pair, keys, cap):
    run, label, legs, fixtures, first = pair
    OUTPUT.mkdir(parents=True, exist_ok=True)
    result = OUTPUT / f"{run}_{label}.json"
    claim = OUTPUT / f"{run}_{label}.reservation.json"
    if result.exists() or claim.exists():
        return
    now = rq.adesso()
    if not timedelta(minutes=45) <= first - now <= timedelta(minutes=70):
        return
    slots = allocate(keys, now, cap)
    report = dict(run_id=run, candidata=label, primo_calcio_inizio=first.isoformat(), selezioni=[])
    if len(slots) < 2:
        report["stato"] = "BUDGET_INSUFFICIENTE"
    else:
        write_json(claim, {"run_id": run, "candidata": label, "ora_utc": now.isoformat()})
        with USO.open("a", encoding="utf-8", newline="") as f:
            writer = csv.writer(f, delimiter=";")
            for slot in slots:
                writer.writerow([now.strftime("%Y-%m-%dT%H:%M:%SZ"), "prematch", slot + 1, 1])
        # Pubblica entrambe le prenotazioni prima della prima richiesta.
        publish([claim, USO], "Prenota confronto prematch " + label)
        for leg, fixture, slot in zip(legs, fixtures, slots):
            info = {k: leg[k] for k in ("event_id", "mercato", "esito", "quota", "snapshot_at")}
            info["stato"] = "NON_DISPONIBILE"
            report["selezioni"].append(info)
            time.sleep(3)
            if first - rq.adesso() < timedelta(minutes=30):
                continue
            try:
                payload, digest, at = rq.scarica("odds", {"fixtureId": fixture["fixtureId"]},
                                                  keys[slot], tentativi=1)
                fresh = rq.estrai(fixture, payload, digest, at, "PREMATCH")
                for row in fresh:
                    if (row["bookmaker"] == "bet365" and row["mercato"] == leg["mercato"]
                            and row["esito"] == leg["esito"] and row["attiva"] == "SI"
                            and first - at >= timedelta(minutes=30)
                            and math.isfinite(float(row["quota"])) and float(row["quota"]) > 1):
                        info.update(stato="ATTIVA", quota_aggiornata=row["quota"],
                                    acquired_at_utc=at.isoformat(), sha256_risposta=digest)
                        break
            except (RuntimeError, ValueError, TypeError, KeyError, AttributeError):
                continue
        report["stato"] = ("COMPLETO" if all(r["stato"] == "ATTIVA" for r in report["selezioni"])
                           else "INCOMPLETO")
    write_json(result, report)
    publish([result], "Salva confronto prematch " + label)


def main():
    if os.environ.get("GITHUB_REF") != "refs/heads/main":
        return
    registries = sorted(Path("registri").glob("registro_v91_*.csv"))
    if not registries:
        return
    calendar = json.loads(Path("data/calendario.json").read_text(encoding="utf-8"))
    keys = [k for name in ("ODDSPAPI_KEY", "ODDSPAPI_KEY_2", "ODDSPAPI_KEY_3")
            if (k := os.getenv(name, "").strip())]
    for registry in registries:
        try:
            pairs = list(locked_pairs(registry, calendar, rq.adesso()))
        except (ValueError, KeyError, TypeError, csv.Error):
            print("Registro non utilizzabile:", registry.name)
            continue
        for pair in pairs:
            collect(pair, keys, int(os.environ["CAP_RICHIESTE"]))


if __name__ == "__main__":
    main()
