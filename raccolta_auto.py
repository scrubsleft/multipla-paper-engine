"""Raccolta automatica per GitHub Actions (PAPER_ONLY). Solo libreria standard.
La chiave arriva solo dalla variabile ODDSPAPI_KEY e non viene mai stampata.
Uso: python raccolta_auto.py raccolta | auto
Chiavi: ODDSPAPI_KEY, ODDSPAPI_KEY_2, ODDSPAPI_KEY_3 (usate in ordine).
Variabili facoltative: MAX_PARTITE (12), CAP_RICHIESTE (230 al mese per chiave), MAX_SEGNALI (4, chiusure per run),
RICONTROLLO (0 = spento, 1 = acceso)."""
import csv, glob, json, os, sys, time, subprocess
from datetime import timedelta
from zoneinfo import ZoneInfo
import raccolta_quote as rq

CAL = "data/calendario.json"
USO = "data/uso.csv"


class Contatore:
    """Conta le richieste del mese (UTC) per ciascuna chiave (solo per numero 1, 2, 3: la chiave non si scrive).
    Usa le chiavi in ordine; passa alla successiva al tetto o se l'API risponde 429."""
    def __init__(self, cap, chiavi):
        self.cap, self.chiavi, self.mese = cap, chiavi, rq.adesso().strftime("%Y-%m")
        self.usate = {i: 0 for i in range(len(chiavi))}
        self.n = {i: 0 for i in range(len(chiavi))}
        self.esaurite = set()
        try:
            with open(USO, encoding="utf-8") as f:
                reader = csv.DictReader(f, delimiter=";")
                if reader.fieldnames != ["ora_utc", "modo", "chiave", "richieste"]:
                    raise ValueError("Invalid usage ledger header")
                for r in reader:
                    i = int(r["chiave"]) - 1
                    n = int(r["richieste"])
                    stamp = rq.ora(r["ora_utc"])
                    if i not in range(3) or n < 0 or stamp.tzinfo is None or None in r:
                        raise ValueError("Invalid usage ledger entry")
                    if stamp.astimezone(rq.timezone.utc).strftime("%Y-%m") == self.mese and i in self.usate:
                        self.usate[i] += n
        except FileNotFoundError:
            if os.path.exists(CAL):
                raise RuntimeError("Registro consumi mancante: richieste bloccate")
        except Exception as exc:
            raise RuntimeError("Registro consumi illeggibile: richieste bloccate") from exc

    def totale(self):
        return sum(self.usate.values()) + sum(self.n.values())

    def scarica(self, percorso, parametri, _ignorato=None):
        for i, chiave in enumerate(self.chiavi):
            if i in self.esaurite or self.usate[i] + self.n[i] >= self.cap:
                continue
            self.prenota(i)
            self.n[i] += 1
            try:
                return rq.scarica(percorso, parametri, chiave)
            except RuntimeError as e:
                if "HTTP 429" in str(e) or "HTTP 401" in str(e) or "HTTP 403" in str(e):
                    print("chiave %d non utilizzabile (%s): passo alla successiva" % (i + 1, str(e)[:40]))
                    self.esaurite.add(i)
                    continue
                raise
        raise SystemExit("TETTO RICHIESTE RAGGIUNTO su tutte le chiavi: mi fermo")

    def prenota(self, i):
        if os.environ.get("GITHUB_ACTIONS") == "true" and os.environ.get("GITHUB_REF") != "refs/heads/main":
            raise RuntimeError("API requests disabled outside main workflow")
        if rq.adesso().strftime("%Y-%m") != self.mese:
            raise RuntimeError("Month changed: restart collection")
        os.makedirs("data", exist_ok=True)
        nuovo = not os.path.exists(USO)
        with open(USO, "a", newline="", encoding="utf-8") as f:
            w = csv.writer(f, delimiter=";")
            if nuovo:
                w.writerow(["ora_utc", "modo", "chiave", "richieste"])
            w.writerow([rq.adesso().strftime("%Y-%m-%dT%H:%M:%SZ"), "prenotazione", i + 1, 1])
            f.flush()
            os.fsync(f.fileno())
        if os.environ.get("GITHUB_ACTIONS") == "true":
            subprocess.run(["git", "add", "--", USO], check=True)
            subprocess.run(["git", "-c", "user.name=raccolta-bot", "-c",
                            "user.email=raccolta-bot@users.noreply.github.com",
                            "commit", "-m", "Reserve API request", "--", USO], check=True)
            subprocess.run(["git", "push", "origin", "HEAD:refs/heads/main"], check=True)

    def salva(self, modo):
        print("richieste prenotate:", sum(self.n.values()), "| mese:", self.totale())


def carica_cal():
    try:
        with open(CAL, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def salva_cal(cal):
    os.makedirs("data", exist_ok=True)
    with open(CAL, "w", encoding="utf-8") as f:
        json.dump(cal, f, ensure_ascii=False, indent=1)


def scrivi(cartella, nome, righe):
    os.makedirs(cartella, exist_ok=True)
    with open(os.path.join(cartella, nome), "x", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=rq.COLONNE, delimiter=";")
        w.writeheader()
        w.writerows(righe)
    print("scritto", os.path.join(cartella, nome), len(righe), "righe")


def raccolta(c, chiave, massimo):
    t = rq.adesso()
    roma = t.astimezone(ZoneInfo("Europe/Rome"))
    fine = (roma + timedelta(days=2)).replace(hour=0, minute=0, second=0, microsecond=0)
    f = "%Y-%m-%dT%H:%M:%SZ"
    partite, _, _ = c.scarica("fixtures", {"sportId": 10, "from": t.strftime(f),
                              "to": fine.astimezone(rq.timezone.utc).strftime(f)}, chiave)
    # criterio fisso e indipendente dalle quote: calcio d'inizio crescente, poi fixtureId
    scelte = rq.scegli(partite, t, "RACCOLTA")[:massimo]
    cal, righe = carica_cal(), []
    for p in scelte:
        time.sleep(3)
        try:
            dati, imp, acq = c.scarica("odds", {"fixtureId": p["fixtureId"]}, chiave)
            if acq >= rq.ora(p["startTime"]):
                raise RuntimeError("partita gia' iniziata")
            righe += rq.estrai(p, dati, imp, acq, "RACCOLTA")
            cal[p["fixtureId"]] = p
        except RuntimeError as e:
            print("ERRORE", p["fixtureId"], e)
    salva_cal(cal)
    if righe:
        scrivi("data/raccolta", "quote_raccolta_%s.csv" % t.strftime("%Y%m%dT%H%M%SZ"), righe)
    else:
        print("nessun dato")


def numero(testo):
    try:
        return float(str(testo).replace(",", "."))
    except ValueError:
        return float("-inf")


def segnali(massimo):
    """event_id -> lock_at: per ogni run i primi `massimo` eventi con SEGNALE, per ev_cons decrescente."""
    out = {}
    for lock in sorted(glob.glob("registri/lock_*.csv")):
        if os.path.basename(lock).startswith("lock_ricontrollo"):
            continue
        try:
            with open(lock, encoding="utf-8-sig") as f:
                riga = next(csv.DictReader(f, delimiter=";"))
            lock_at = rq.ora(riga["lock_at"])
            if lock_at.tzinfo is None:
                continue
            punti = {}
            with open("registri/registro_v90_%s.csv" % riga["run_id"], encoding="utf-8-sig") as f:
                for r in csv.DictReader(f, delimiter=";"):
                    if (r.get("stato_valutazione") or "").strip().upper() == "SEGNALE":
                        punti[r["event_id"]] = max(punti.get(r["event_id"], float("-inf")), numero(r.get("ev_cons")))
            for eid, _ in sorted(punti.items(), key=lambda x: (-x[1], x[0]))[:massimo]:
                out.setdefault(eid, lock_at)
        except Exception as e:
            print("registro ignorato", lock, type(e).__name__)
    return out


def auto(c, chiave, massimo, ricontrollo):
    t, cal, lavori = rq.adesso(), carica_cal(), []
    for fid, lock_at in segnali(massimo).items():
        p = cal.get(fid)
        if not p:
            print("evento non in calendario", fid)
            continue
        mancano = rq.ora(p["startTime"]) - t
        if not glob.glob("data/chiusure/*%s*" % fid) and timedelta(minutes=2) <= mancano <= timedelta(minutes=25):
            lavori.append((p, "CHIUSURA", "chiusura", "data/chiusure"))
        elif (ricontrollo and not glob.glob("data/ricontrolli/*%s*" % fid)
              and timedelta(minutes=30) <= t - lock_at <= timedelta(hours=6)
              and mancano >= timedelta(minutes=45)):
            lavori.append((p, "RACCOLTA", "ricontrollo", "data/ricontrolli"))
    if not lavori:
        print("nulla da fare")
        return
    for p, modo, etichetta, cartella in lavori:
        time.sleep(3)
        try:
            dati, imp, acq = c.scarica("odds", {"fixtureId": p["fixtureId"]}, chiave)
            if acq >= rq.ora(p["startTime"]):
                raise RuntimeError("partita gia' iniziata")
            righe = rq.estrai(p, dati, imp, acq, modo)
            scrivi(cartella, "quote_%s_%s_%s.csv" % (etichetta, acq.strftime("%Y%m%dT%H%M%SZ"), p["fixtureId"]), righe)
        except RuntimeError as e:
            print("ERRORE", p["fixtureId"], e)


if __name__ == "__main__":
    chiavi = [os.environ.get(n, "").strip() for n in ("ODDSPAPI_KEY", "ODDSPAPI_KEY_2", "ODDSPAPI_KEY_3")]
    chiavi = [k for k in chiavi if k]
    chiave = None
    if not chiavi or len(sys.argv) != 2 or sys.argv[1] not in ("raccolta", "auto"):
        sys.exit("uso: ODDSPAPI_KEY impostata; python raccolta_auto.py raccolta|auto")
    c = Contatore(int(os.environ.get("CAP_RICHIESTE", "230")), chiavi)
    try:
        if sys.argv[1] == "raccolta":
            raccolta(c, chiave, int(os.environ.get("MAX_PARTITE", "12")))
        else:
            auto(c, chiave, int(os.environ.get("MAX_SEGNALI", "4")), os.environ.get("RICONTROLLO", "0") == "1")
    finally:
        c.salva(sys.argv[1])
