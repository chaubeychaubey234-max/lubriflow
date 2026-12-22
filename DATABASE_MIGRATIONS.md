# Migration 0019

Parent 0018. Adds review_events with tenant and user foreign keys, event reference, action, reason and timestamp. Adds ix_review_scope on company, reference and creation time, and ix_assist_owner on company, owner and expiry. Existing order and ledger rows are untouched. Paused channels are optional company settings. Missing channel lists mean no per-channel pauses. Historical receipts can omit new timeline fields.

Run the isolated check with `python scripts/check_database.py --upgrade-check` using the project environment and PostgreSQL tools. It creates a disposable 0018 database, inserts a synthetic company with Arabic settings and revision 17, upgrades, checks those fields and reads the new table. A second database upgrades from empty and runs the suite. Both paths passed. This verifies a narrow upgrade fixture.

Before staging, capture and restore a backup in isolation, reconcile totals, stop workers and migrate the restored copy. Do not downgrade while workers are active. Downgrade drops review history and indexes. Preserve that history before any approved rollback. Older workers ignore new pause keys. Keep delivery disabled until a compatible worker and policy are verified.
