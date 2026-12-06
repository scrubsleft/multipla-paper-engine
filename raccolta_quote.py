"""Raccolta quote OddsPapi -> CSV piccolo (PAPER_ONLY). Solo libreria standard.
La chiave viene chiesta all'avvio e non viene salvata ne' stampata."""
import csv, hashlib, json, os, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

BASE = "https://api.oddspapi.io/v4/"
CAMPIONATI = {("england", "premier-league"), ("spain", "laliga"), ("spain", "la-liga"),
              ("spain", "primera-division"), ("italy", "serie-a"),
              ("germany", "bundesliga"), ("france", "ligue-1")}
BERSAGLIO = "bet365"
CONSENSO = ["pinnacle", "1xbet", "betano", "sbobet", "bwin", "unibet", "888sport"]
MERCATI = {"101": ("1X2", {"101": "1", "102": "X", "103": "2"}),
           "1010": ("O/U 2,5", {"1010": "Over", "1011": "Under"}),
           "104": ("BTTS", {"104": "Si", "105": "No"}),
           "101902": ("Doppia chance", {"101902": "1X", "101903": "12", "101904": "X2"})}
COLONNE = ["event_id", "campionato", "casa", "trasferta", "calcio_inizio_utc", "mercato",
           "esito", "quota", "bookmaker", "ruolo", "attiva", "acquired_at_utc",
           "changed_at_utc", "bookmaker_changed_at", "sha256_risposta", "modo"]


def adesso():
    return datetime.now(timezone.utc)


def ora(testo):
    return datetime.fromisoformat(testo.replace("Z", "+00:00"))


def scarica(percorso, parametri, chiave, tentativi=4):
    url = BASE + percorso + "?" + urllib.parse.urlencode(dict(parametri, apiKey=chiave))
    richiesta = urllib.request.Request(url, headers={"User-Agent": "raccolta-quote/1.0"})
    for tentativo in range(tentativi):
        try:
            with urllib.request.urlopen(richiesta, timeout=90) as risposta:
                corpo = risposta.read()
            return json.loads(corpo), hashlib.sha256(corpo).hexdigest(), adesso()
        except urllib.error.HTTPError as errore:
            if errore.code == 429 and tentativo < tentativi - 1:
                time.sleep(10 * (tentativo + 1))
                continue
            raise RuntimeError("errore HTTP %s su %s" % (errore.code, percorso)) from None
        except (urllib.error.URLError, TimeoutError, ValueError) as errore:
            if tentativo < tentativi - 1:
                time.sleep(5)
                continue
            raise RuntimeError("connessione fallita su %s (%s)" % (percorso, type(errore).__name__)) from None


def estrai(partita, dati, impronta, acquisita, modo="RACCOLTA"):
    righe = []
    for book in [BERSAGLIO] + CONSENSO:
        b = dati.get("bookmakerOdds", {}).get(book)
        if not b:
            continue
        for mid, (mercato, esiti) in MERCATI.items():
            m = b.get("markets", {}).get(mid)
            if not m:
                continue
            for oid, esito in esiti.items():
                p = m.get("outcomes", {}).get(oid, {}).get("players", {}).get("0")
                if not p or p.get("price") is None:
                    continue
                attiva = bool(b.get("bookmakerIsActive") and not b.get("suspended")
                              and m.get("marketActive") and p.get("active"))
                righe.append({
                    "event_id": partita["fixtureId"], "campionato": partita.get("tournamentName"),
                    "casa": partita.get("participant1Name"), "trasferta": partita.get("participant2Name"),
                    "calcio_inizio_utc": partita["startTime"], "mercato": mercato, "esito": esito,
                    "quota": p["price"], "bookmaker": book,
                    "ruolo": "BERSAGLIO" if book == BERSAGLIO else "CONSENSO",
                    "attiva": "SI" if attiva else "NO",
                    "acquired_at_utc": acquisita.isoformat(),
                    "changed_at_utc": p.get("changedAt"),
                    "bookmaker_changed_at": p.get("bookmakerChangedAt"),
                    "sha256_risposta": impronta, "modo": modo})
    return righe


def scegli(partite, t, modo="RACCOLTA"):
    scelte = [p for p in partite
              if (p.get("categorySlug"), p.get("tournamentSlug")) in CAMPIONATI
              and p.get("statusId") == 0 and p.get("hasOdds")
              and (ora(p["startTime"]) - t >= timedelta(minutes=60) if modo == "RACCOLTA"
                   else timedelta(minutes=2) <= ora(p["startTime"]) - t <= timedelta(minutes=60))]
    return sorted(scelte, key=lambda p: (p["startTime"], p["fixtureId"]))


def main():
    chiave = input("Incolla la tua API key e premi Invio: ").strip()
    scelta = input("Modo: 1 = raccolta/ricontrollo, 2 = chiusura (partite entro 60 minuti) [1]: ").strip()
    modo = "CHIUSURA" if scelta == "2" else "RACCOLTA"
    t = adesso()
    # fino alla fine di domani, ora del dispositivo
    locale = datetime.now().astimezone()
    fine = (locale + timedelta(days=2)).replace(hour=0, minute=0, second=0, microsecond=0)
    formato = "%Y-%m-%dT%H:%M:%SZ"
    partite, _, _ = scarica("fixtures", {"sportId": 10, "from": t.strftime(formato),
                            "to": fine.astimezone(timezone.utc).strftime(formato)}, chiave)
    scelte = scegli(partite, t, modo)
    if not scelte:
        print("Nessuna partita trovata.")
        return
    for i, p in enumerate(scelte, 1):
        quando = ora(p["startTime"]).astimezone().strftime("%d/%m %H:%M")
        print(i, quando, p.get("tournamentName"), "-", p.get("participant1Name"), "-", p.get("participant2Name"))
    print("Campionati trovati:", sorted({p.get("tournamentName") for p in scelte}))
    solo = input("Numeri delle partite separati da virgola (Invio = passa oltre): ").strip()
    if solo:
        scelte = [scelte[int(x) - 1] for x in solo.split(",") if 0 < int(x) <= len(scelte)]
    risposta = input("Quante partite scaricare? (1 richiesta ciascuna; Invio = tutte, 0 = annulla): ").strip()
    n = len(scelte) if not risposta else int(risposta)
    righe, errori = [], []
    for p in scelte[:max(n, 0)]:
        time.sleep(3)
        try:
            dati, impronta, acquisita = scarica("odds", {"fixtureId": p["fixtureId"]}, chiave)
            if acquisita >= ora(p["startTime"]):
                raise RuntimeError("partita gia' iniziata")
            nuove = estrai(p, dati, impronta, acquisita, modo)
            righe += nuove
            print("OK", p.get("participant1Name"), "-", p.get("participant2Name"), len(nuove), "righe")
        except RuntimeError as errore:
            errori.append(str(errore))
            print("ERRORE", p.get("participant1Name"), "-", errore)
    if not righe:
        print("Nessun dato salvato.")
        return
    cartella = "/storage/emulated/0/Download"
    if not (os.path.isdir(cartella) and os.access(cartella, os.W_OK)):
        cartella = os.getcwd()
    nome = os.path.join(cartella, "quote_%s_%s.csv" % (modo.lower(), t.strftime("%Y%m%dT%H%M%SZ")))
    with open(nome, "x", newline="", encoding="utf-8-sig") as f:
        scrittore = csv.DictWriter(f, fieldnames=COLONNE, delimiter=";")
        scrittore.writeheader()
        scrittore.writerows(righe)
    print("\nFile salvato:", nome)
    print("Righe:", len(righe), "| errori:", len(errori))


if __name__ == "__main__":
    main()
