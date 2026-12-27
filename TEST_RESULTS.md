# Verification record for the review branch

All runs used synthetic data. Baseline f88cfe5 passed 320 backend and six frontend tests. The reviewed tree passed 734 backend tests in 39.40 seconds, six Node tests, Ruff, TypeScript and the production frontend build. The backend count includes 352 parameterized deterministic instructions. It is not a count of independent product features.

## Browser

Chrome with the production Next.js build and local FastAPI. All eight sign-ins passed. The navigation runner activated 234 entries, repeated across roles, and checked the active link and document width at 1366 and 390 CSS pixels. Counts were admin 35, buyer 28, approver 28, finance 34, stores 27, sales 28, quality 27 and requester 27. One run found an eight-pixel overflow on admin settings. Wrapping list actions fixed it on rerun.

Financial books fit at 1366, 1280, 1093, 911, 683 and 390 CSS pixels for admin and finance in English and Arabic. The period-close button regained focus after Shift+Tab and Tab. A blocked job-history request recovered on retry. These checks do not establish device compatibility, accessible keyboard order across the whole application or native 200% zoom support.

The 12 existing browser acceptance checks passed.

1. Independent finance approval and payment recording
2. Invoice CSV preview, confirmation and persisted AED 210 total
3. Opening journal confirmation
4. Settlement import
5. Stock movement import
6. Five reconciled finance CSV downloads
7. Buyer, approver, stores and finance through closure
8. Bank matching with a single recorded payment
9. Inspection rejection, invoice exception, supplier credit and return
10. Arabic right-to-left payment preview
11. Arabic purchase order entry
12. Arabic printed invoice preview and AED 21 total

## Local replay

Use the documented project dependencies, PostgreSQL server and client binaries on PATH, Node, Chrome and the activated project Python environment. Run from this checkout with ports 3317 and 58321 free. The browser check needs a fresh standalone build with the specified API destination. Do not point the runner at a live service.

```sh
python scripts/check_database.py --upgrade-check
ruff check backend scripts/check_database.py scripts/review_browser.py scripts/source_index.py
node --test frontend/tests/*.test.mjs
npm --prefix frontend run typecheck
API_INTERNAL_URL=http://127.0.0.1:58321 npm --prefix frontend run build
python scripts/check_database.py --browser
python scripts/source_index.py --check
```

The database harness creates temporary socket-only PostgreSQL clusters, suppresses live messaging and mailbox monitoring, and stops the cluster on exit. Browser roles use disposable credentials. Inspect [audit findings](AUDIT_FINDINGS.md) for the evidence boundaries and [evaluation](AGENT_EVALUATION.md) for parser results.

## Overdue-order follow-up

The 734 total includes 12 delivery review tests. English and Arabic scenarios preview one synthetic overdue order, check no new communication before confirmation, confirm twice, verify a single queued reminder and reject stale follow-up context. Ten negative cases exercise invalid or conflicting selections. Chrome additionally opened the buyer review, checked that preview was disabled with nothing selected and cleared the review. No supplier was contacted.

## Finance and queue increment

The finance review adds 16 backend cases since b43c259. Coverage includes exact supplier instructions in English and Arabic, payments against reserved invoices, duplicate confirmation, partial credits, allocations, reversals, transaction-currency precision, restricted queue ownership, role restrictions, match evidence and a bank search that must stay manual. Separate JPY, AED and KWD scenarios validate CSV imports, manual statements and grouped totals. Single, grouped and split matches reject incompatible currencies without saving partial results.

The final isolated Chrome run passed all 12 existing workflows and six additional checks in the role runner. They covered buyer ownership, polling recovery, clearing an overdue review, restricted payment input and exiting a preview, a pending proposal after confirmation and reload, and invoice evidence plus the cash outlook in Assist. All eight roles completed the navigation checks. The finance screen was checked in English and Arabic. Browser coverage does not establish the correctness of every report row, print format or translated error. A stale admin tab correctly rejected a language update after finance saved a proposal. The test now refreshes that tab before changing company settings.

With another review site already running, build with API_INTERNAL_URL=http://127.0.0.1:58323 and run the browser harness with both --browser and --alternate. It binds the frontend to 127.0.0.1:3321. The ordinary commands above use the original port pair.

## Team operations review

Migration 0021, isolated PostgreSQL, existing tenant upgrade and fresh installation passed. The full API and domain run passed 740 tests. Six JavaScript tests, TypeScript, Ruff and the isolated production build passed. The Chrome run printed 21 passing checks including the concurrent administrator and buyer task exchange, phone-width task view, department hierarchy, role creation, supplier conversation, finance and purchasing workflows. The private preview also passed administrator, buyer and supplier sign-in checks and displayed a current worker heartbeat.

See [review instructions and boundaries](TEAM_OPERATIONS.md). The two-session check does not measure peak employee load. External provider acceptance and broad device, financial and security verification remain outstanding.

## Team review follow-up

Migration 0022 and the existing-company upgrade passed in the isolated PostgreSQL harness. 748 backend tests passed, including independent review, stale changes, time-bounded cover, department boundaries, three reporting levels, supplier callback decisions, missing scanner and a PostgreSQL notification received on a second connection. Six JavaScript tests, lint and the production build passed. Chrome printed 21 passing checks with the alternate local build and the team scenarios enabled.

Reproduce with the database command in TEAM_OPERATIONS.md, then build with API_INTERNAL_URL=http://127.0.0.1:58323 and run the database harness with --browser --alternate --with-team. The listener test does not establish multi-region failover or sustained load capacity. Actual antivirus, identity and bank provider acceptance remain outstanding.

## Scoped purchasing and confirmed routines

The disposable PostgreSQL upgrade preserved the previous company. The backend suite passed 753 tests including supplier selection, daily simulation without workspace writes, denied actions, stale previews and field filtering. Six frontend unit checks passed. The isolated production build passed 23 Chrome scenarios including a saved two-request conversion and submission, and a restricted requisition surviving refresh. Ruff and TypeScript passed. These counts include earlier functionality. This run covers synthetic fixtures on one browser and does not establish production scale or independent accounting acceptance.

## Cross-module access review

The disposable PostgreSQL suite passed 761 tests including upgrade checks, invitation consent, confirmed quote conversion and production release, manual-only submission and channel pauses. The projection test uses synthetic sentinel records in all 62 collections. It checks both branch and warehouse exclusion, amount suppression and filtering of nested data. It does not exercise each real record lifecycle. Six Node tests, TypeScript, Ruff and the Next.js build passed. The 24 Chrome checks include a field override with the price absent from the API response, a visible status count and two concurrent staff sessions.

To use the separate local browser build, run the following from the repository root with PostgreSQL, Chrome and project dependencies available.

```sh
SCOPE_REVIEW=1 API_INTERNAL_URL=http://127.0.0.1:58329 npm --prefix frontend run build
SCOPE_REVIEW=1 .venv/bin/python scripts/check_database.py --browser --ops
```

## Document changes and export permissions

The PostgreSQL upgrade check and 766 backend tests passed. The checks include changing an unmatched bill before matching, denying subsequent edits, confirming a request and order change together, replaying confirmation safely, rejecting stale exports and separating report access from downloads. Six frontend unit checks, TypeScript, Ruff, production compilation and 25 Chrome scenarios passed. Browser coverage includes restricted quantity amendment, an authorized download, five finance CSV comparisons and an Arabic invoice preview. Tests use fictional data.

The production Compose configuration validated and the backend image built locally. FreshClam downloaded the databases in a disposable container. ClamAV 1.4.6 scanned a clean sample, and the application gate accepted a clean fixture and rejected a marked fixture in a separate offline test. The updater recommended 1.4.7. Verify a patched image before production. The temporary native preview runs separately from Docker and has no local scanner. File uploads there fail closed.

## Shared editor and correction queue

The disposable PostgreSQL run preserved an existing tenant through upgrade and passed 774 tests. Eight focused cases cover combined edits and replay, private role limits, record locks, English and Arabic requisitions, draft line totals, RFQ and production changes and correction review. Six frontend unit tests, type checking, Ruff and the Next.js production build passed.

The local Chrome run logged 28 PASS checkpoints, including correction submission and withdrawal, confirmed edits, a private note change, role controls and financial workflows. The final backend changes narrowed line selection and enabled location-scoped correction requests. The browser run used an administrator for corrections. Location-scoped corrections were verified through the API.

On a temporary public preview, Chrome signed in with five synthetic accounts (buyer, administrator, reviewer, finance and supplier). The administrator previewed a requisition without executing it. Live external delivery, payment release, scanner integration, exhaustive role combinations and real-company acceptance were outside this run.

## Conversational editing and revisions

On the updated branch, 781 backend tests passed on a disposable PostgreSQL cluster with the upgrade preservation check. A test left a scheduled routine enabled, interfering with a later worker test. After adding cleanup, the full suite passed. One parser test loops over the 50 workflow fields in both languages. It checks recognition, not 100 completed business transactions.

The production frontend build, type check, six Node tests, Ruff and 30 Chrome checkpoints passed. Chrome verified personal note creation and editing, correction revisions, a conversational two-field preview and persistence after confirmation. The temporary public preview returned successful logins for five demo roles and a successful administrator workflow preview. That public check did not commit an edit. No external model, real payment, live message delivery or production deployment was validated.
