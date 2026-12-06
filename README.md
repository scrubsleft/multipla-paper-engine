# multipla-paper-engine
Esperimento statistico PAPER_ONLY su quote di calcio. Nessuna giocata, nessun consiglio di puntata.
- master/: regole del Master V9.1 e archivio V9.0
- raccolta_quote.py: raccolta manuale interattiva (non usata da GitHub)
- raccolta_auto.py + .github/workflows/raccolta.yml: raccolta, ricontrolli e chiusure automatiche
- `scrubsleft/multipla-paper-data`, branch `main`, cartella `data/`: quote, calendario, chiusure, ricontrolli, confronti prematch e conteggio richieste (`uso.csv`, da conservare).
- `registri/` nello stesso archivio privato: registri, lock ed esiti del Master. Aggiungere i nuovi file e verificare gli hash rileggendo i byte salvati.
- docs/: istruzioni per ChatGPT
Le API key stanno solo nei secret di GitHub.
Versione corrente: Master V9.1 (master/MASTER_V9.1_PAPER_ONLY.txt, docs/PROMPT_CHATGPT_AUTOMAZIONE_V9_1.txt). Le istruzioni V9.0 sono archiviate.

La rotazione operativa supporta fino a cinque secret GitHub Actions: `ODDSPAPI_KEY`, `ODDSPAPI_KEY_2`, `ODDSPAPI_KEY_3`, `ODDSPAPI_KEY_4` e `ODDSPAPI_KEY_5`. Gli ultimi due sono facoltativi. Il tetto locale è di 230 richieste al mese per chiave.

## Operatività
- Raccolta alle 09:00 Europe/Rome; task unico alle 09:15 (eventuale 09:30), 23:30 e 08:00.
- `prematch_doppie.py`: confronto esplorativo delle quote delle coppie bloccate circa 60 minuti prima del primo incontro, senza cambiare selezioni o probabilità. Output in `data/prematch/`.
- Capacità locale teorica: 1.150 richieste/mese con cinque quote indipendenti. Non equivale a una garanzia del provider.
- Consultare `AGENTS.md` prima di intervenire. Il collaudo end-to-end e la verifica dei consumi restano necessari.

## Archivio privato

Il workflow `raccolta-quote` gira nel repository pubblico, legge il codice da questo progetto ed esegue gli script nella copia di lavoro privata di `scrubsleft/multipla-paper-data`. Per scrivere usa il secret Actions `PAPER_DATA_TOKEN`. Le copie pubbliche precedenti alla migrazione restano nello storico.

Il task unico legge il Master e il prompt da questo repository. Per ogni percorso `data/` o `registri/` indicato nelle istruzioni V9.1 usa `main` dell’archivio privato, anche per il controllo consumi e i confronti prematch. Se il privato è inaccessibile, segnala il blocco. Per verificare una raccolta controlla il run Actions nel pubblico e il nuovo CSV con il relativo commit nel privato.

Il branch principale dell’archivio blocca cancellazione e force push. I salvataggi ordinari possono avvenire direttamente su `main`.
