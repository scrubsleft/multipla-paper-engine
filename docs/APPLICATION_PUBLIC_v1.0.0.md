# Application overview — PAPER LIVE
Documentation version 1.0.0 · 25 December 2026

This public repository is an execution and source-code surface for a PAPER_ONLY sports research project. It is not a betting platform. It does not publish private sports data, decisions, credentials or full internal operational documentation.

## Repository boundary
- Public: sanitized source and authorized execution workflows.
- Private: provider responses, experimental records, results, full documentation, integrity manifests and operational audits.
- The acquisition service and durable storage are distinct from the public runner. No private payloads, access tokens, database exports or full internal configuration belong here.

## Security and change control
- Keep the existing default-branch history protection against deletion and non-fast-forward changes.
- Use minimal workflow permissions; preserve explicit authorization, exact input validation and authenticated repository boundaries.
- Keep secrets in the designated secret managers, never in code, logs, public artifacts or caches.
- Review workflow changes before activation. Do not start new acquisition schedules, deploy services, upgrade plans or alter retention policies merely by editing documentation.
- Preserve documented temporary data retention and recovery behavior. Do not delete permanent evidence.
- Full security procedures and incident/rollback documentation remain in the private documentation baseline. Account-level security settings must be verified by the authorized owner.

## Documentation release policy
This is the public, deliberately limited overview. The complete private manual is versioned independently. Do not replace a historical release in place: create a new version, review its change record, and verify integrity. The version label alone does not enforce immutability.

This document changes no runtime, workflow, application rules or live acquisition authorization.
