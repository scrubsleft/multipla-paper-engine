# Agent operating contract

## Scope and authority
This repository is a prospective football statistics experiment, PAPER_ONLY. No wagering or financial actions. The authoritative methodology is master/MASTER_V9.1_PAPER_ONLY.txt. Preserve it byte-for-byte; methodological changes require a new version and explicit approval. Keep V9.0 separate. Read the current master, README and docs/PROMPT_CHATGPT_AUTOMAZIONE_V9_1.txt before working.

## Architecture
Python 3.12 standard-library collection scripts, GitHub Actions, CSV/JSON evidence and immutable registries. raccolta_quote.py provides provider access; raccolta_auto.py handles collection and closing; prematch_doppie.py handles exploratory comparison of locked pairs. Read code, the versioned master, prompt and workflow runs from `scrubsleft/multipla-paper-engine`. Resolve every `data/` and `registri/` path in the master and prompt against `main` of `scrubsleft/multipla-paper-data`. Read and write evidence there, including the usage ledger and prematch observations. Report missing private access as blocked. Do not fall back to historical public copies or publish private files in public logs or artifacts. ChatGPT reads repository data, not the odds API. Preserve existing functionality and schemas.

## Security and budget
Never request, print or commit credentials. Only Actions uses ODDSPAPI_KEY and ODDSPAPI_KEY_2 through ODDSPAPI_KEY_5. Local cap 230 per slot per UTC month; 1150 theoretical only if quotas are independent. Preserve data/uso.csv and slot accounting. Audit retries, missing/corrupt ledgers and concurrent reservations before claiming a hard budget guarantee. Do not trigger live provider requests for tests.

## Operations
Europe/Rome: collection 09:00, single ChatGPT task T1 09:15 (09:30 if confirmed delay), T3 23:30, T4 08:00. FULL PROVA creates no official lock; FULL only after authorized transition. RICONTROLLO off. Prematch comparison is exploratory, only for FULL COMPLETE locked pairs, approximately 60 minutes before first kickoff; same selections, fresh active quotes for both legs, no recalculation or changes to official statistics. Missing evidence is reported, not invented. Preserve closing and results rules in the master.

## Integrity and change control
Never overwrite registries, locks or historical evidence. Verify hashes on original bytes. Preserve existing changes. Do not commit, push, merge, deploy, alter secrets or schedules without explicit authorization. Use focused changes. Run offline tests with mocked provider responses; report actual results, untested paths and blockers. Document affected files and architectural impact. Do not claim end-to-end success before observing it.
