# Migration 0019

Parent 0018. Adds review_events with tenant and user foreign keys, event reference, action, reason and timestamp. Adds ix_review_scope on company, reference and creation time, and ix_assist_owner on company, owner and expiry. Existing order and ledger rows are untouched. Paused channels are optional company settings. Missing channel lists mean no per-channel pauses. Historical receipts can omit new timeline fields.

Run the isolated check with `python scripts/check_database.py --upgrade-check` using the project environment and PostgreSQL tools. It creates a disposable 0018 database, inserts a synthetic company with Arabic settings and revision 17, upgrades, checks those fields and reads the new table. A second database upgrades from empty and runs the suite. Both paths passed. This verifies a narrow upgrade fixture.

Before staging, capture and restore a backup in isolation, reconcile totals, stop workers and migrate the restored copy. Do not downgrade while workers are active. Downgrade drops review history and indexes. Preserve that history before any approved rollback. Older workers ignore new pause keys. Keep delivery disabled until a compatible worker and policy are verified.

## Migration 0020

Adds a nullable assignee_id foreign key from review_events to users. The event author remains separate from the assigned reviewer. Existing events keep their original author and have no assigned reviewer. Read acknowledgements now include a fingerprint of selected source fields. Notices previously acknowledged under a bare document ID may reappear once. Identical recurring conditions can still share an acknowledgement.

The upgrade test populates a tenant at 0018, adds a disabled reviewer and acknowledgement at 0019 and verifies both the tenant and the unassigned historical event at head. Run the migration before starting the new API or worker. Downgrading removes assignment information. Preserve history and test recovery before any real rollout.

## Migration 0021

Adds company-scoped team entries and a worker heartbeat table. No existing company is opted into a custom role or manager gate. Update the API and workers together after migration. Earlier versions cannot enforce these restrictions. A downgrade removes profiles, permission rules, assignments, conversations, published summaries and event history. Preserve and test a full backup before changes to a populated environment.

## Migration 0022

Adds transaction-aware PostgreSQL notifications for workspace revisions, team changes and agent receipts. Each API process uses one listener connection. Use a direct or session-pooled connection for LISTEN. The clock endpoint continues to work during listener outages. Downgrading 0022 removes triggers and the notification function without deleting company records.
