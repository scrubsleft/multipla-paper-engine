# multipla-paper-engine
Esperimento statistico PAPER_ONLY su quote di calcio. Nessuna giocata, nessun consiglio di puntata.
- master/: regole del Master V9.0
- raccolta_quote.py: raccolta manuale interattiva (non usata da GitHub)
- raccolta_auto.py + .github/workflows/raccolta.yml: raccolta, ricontrolli e chiusure automatiche
- data/: quote scaricate e conteggio richieste (uso.csv, non cancellare)
- registri/: registri e lock creati dal Master (non modificare mai i file esistenti)
- docs/: istruzioni per ChatGPT
Le API key stanno solo nei secret di GitHub.
Versione corrente: Master V9.1 (master/MASTER_V9.1_PAPER_ONLY.txt, docs/PROMPT_CHATGPT_AUTOMAZIONE_V9_1.txt). Le istruzioni V9.0 sono archiviate.

La rotazione operativa supporta fino a cinque secret GitHub Actions: `ODDSPAPI_KEY`, `ODDSPAPI_KEY_2`, `ODDSPAPI_KEY_3`, `ODDSPAPI_KEY_4` e `ODDSPAPI_KEY_5`. Gli ultimi due sono facoltativi. Il tetto locale è di 230 richieste al mese per chiave.
