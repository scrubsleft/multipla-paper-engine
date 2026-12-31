# PIANO 006 — Chiusura definitiva HOLD (2026-12-31)

Stato: **HOLD DEFINITIVO** per la revisione di compatibilità del candidato `74742d8ff48cd018a4d3fe8425349659c6d3a888`.

## Evidenze autentiche conservate
- PASS storico TEST_ONLY: run `53043342285`, job `164247879609` (caricamento ESM storico e isolamento; non E2E).
- PASS consumer TEST_ONLY parziale: run `53044641043`, job `164252168369` (8 blob verificati, isolamento, READINESS comando 5/5 e tennis/volley 6/6; non generazione RISK_5D e non E2E).

## Vincolo irrisolto
Il candidato `minimal.mjs` non esporta `completionScopeIndex`, `selectCompletionScopes`, `readinessMarketBinding`, `readinessMarketScope`, `volleyballScope006`, `tennisScope006`, richiesti da `analyst-006.mjs`. Il candidato non contiene `market-routing.mjs`, richiesto da `assessment-006.mjs`. Il router storico richiede tre delle esportazioni mancanti. Le funzioni storiche hanno dipendenze transitive su validatori di ricevute, scope e profili READINESS; **chiusura transitiva completa ed equivalenza semantica non dimostrate**. Nessun recupero, shim, sostituzione o promozione autorizzato nel sottografo attuale.

## Disposizione
- Nessun ulteriore tentativo di estrazione/adattamento del sottografo attuale.
- RISK_5D originale e FULL TEST LIVE sul candidato: HOLD.
- Runtime operativo `6b16d0abe75f22cc3a7c1881c26c1412ccdcd278`, pin e manifest invariati.
- PAPER_ONLY. Nessuna Action avviata per questa chiusura.

## Alternative future, solo previa nuova autorizzazione
1. Mantenere il candidato archiviato in HOLD, continuando a utilizzare esclusivamente il runtime operativo autorizzato.
2. Aprire un progetto separato con nuovo candidato coerente, specifiche contrattuali complete e test E2E indipendenti; non riaprire l'estrazione attuale.
3. Valutare una futura procedura di promozione controllata solo dopo certificazione integrata e autorizzazione esplicita, senza aggirare `LIVE006_PIN_REQUIRED`.
