# UAE launch engineering register

Updated 2026-12-17. The approved product scope remains UAE procurement, inventory, AP, accounting and basic sales. Full competitor parity is a later milestone.

## 2026-12-17 product review

This historical review used a separate local preview. Follow the [current setup guide](README.md) for a new installation. The Harbour Trading company is fictional. Use only synthetic information. The preview does not run the outbound worker. A queued message is not evidence of delivery.

| Area | Available now | Limit |
| --- | --- | --- |
| Operations overview | Review delayed deliveries, holds, low stock, approaching expiries and pending approvals. Open a record, switch the chart period or filter the queue. | Open commitments show document totals by currency for orders outside Closed and Cancelled. They do not represent the unpaid ledger balance. |
| Assist me | Press Command K or Control K. Search actions and records, ask a supported question, create a form or inspect a batch. Try “buy 20 units of Cartons”, “show late orders” and “match invoices and reconcile bank”. | Built-in matching and prefilling operate with supported phrases. Optional on-device model planning requires a ready browser model. It was unavailable in the review browser. |
| Routines | Preview the daily routine or choose up to four compatible tasks under Customize my routine. Selections are saved by user, company and role on this browser. Remove individual actions and refresh the preview before confirming. | Six candidates per task per routine, 25 for a single batch. Confirmation is still required. No approvals, physical receipts, statutory submissions or money transfers through the routine. |
| Purchasing | Forecast replenishment, prepare RFQs from approved single-supplier requisitions, compare offers, draft orders, submit for approval, queue eligible RFQs or POs and follow up. | RFQ preparation uses the assigned qualified supplier and a seven-day response window. Split sourcing needs buyer review. Provider acceptance remains open. |
| Accounting | Finance workflow shortcuts, ledger drilldown, corrected cash opening with perpetual inventory, three-decimal open balances, CSV exports and statement matching. | Statutory and accounting judgments still require independent validation. |
| History | Preview and confirm AED settlements, grouped allocations, historical stock transfers and issues with quantity and cost checks. | These require existing invoice IDs and inventory. Original receipt history, arbitrary source mappings and independently approved migration totals remain open. |
| Language | Arabic sign-in, transaction labels, action controls, RTL dashboard and print layouts. | Specialist screens and error messages still contain English. Arabic and statutory review remain open. |

Before the dashboard rebuild, 299 backend and six frontend checks passed. Chrome exercised separate buyer, approver, stores and finance logins, five CSV downloads, stock and payment history and the Arabic invoice layout. After the dashboard rebuild, backend lint, frontend production build and a short Chrome walkthrough covered the dashboard, six-action preview and order form prefilling. The earlier suite was not repeated against the final interface.

The revised four-process load measurement in docs/company-load-5-10000.json had p95 of 375.54 ms for fresh reads and 835.63 ms for writes. A separate 20-company run used one session and 500 items per company with p95 of 215.75 ms and 424.19 ms respectively. These supersede the earlier timings below for the measured configurations only. The planned 400 concurrent users remain unverified.

## 2026-12-16 local verification

- Applied migrations to a new isolated PostgreSQL database. The full backend suite passed 294 tests. Backend lint, three navigation tests and the Next.js production build passed.
- Built local Docker images and started PostgreSQL 17, migration, API and Next.js. The four-process API reported healthy through the frontend, the homepage returned 200 and anonymous workspace access returned 401. The production overlay resolved seven services. Proxy, backup and background delivery were not run against cloud services.
- Five independent company sessions with 10,000 items each caught an 84.09-second p95 first-write problem. After initializing empty positions on creation and skipping unnecessary line deletes, p95 was 1784 ms with one API process and 1061 ms with four. Four-process fresh reads took 388 ms and repeated reads 35 ms at p95. Supplier ownership and revision checks passed. Four processes still missed the write target. See docs/company-load-5-10000-single-worker.json and docs/company-load-5-10000.json. API_WORKERS defaults to one. Budget database connections and memory for each process before increasing it.
- Headless Chrome with a synthetic UAE trading company and seeded partial receipts confirmed invoice matching (AED 31.50), a proposal pending independent review (AED 21) and a quotation converted to a draft PO (AED 50). Reloading and requesting the same work returned no eligible actions. The OCR empty state and dialog overflow check passed at 390 × 844.
- Fixed an observed failure saving payment allocations as item lines. Added an API regression covering persistence, retries, finance visibility and denied replay after a role change.
- A LangGraph test paused a scheduled reorder, confirmed the shortage through the assistant and resumed the job. The obsolete command went to review and only one requisition existed.
- Chrome also created a PO manually and completed dispatch, receiving, matching, posting, payment recording and closure. Reload confirmed the paid invoice, closed order and two extra stock units. This fixture allows one admin to process the order. A separate proposal case used a second finance login for approval and simulated external payment recording. No bank transfer occurred.
- Rejected inspection left zero available inspected units and an invoice exception. A separate AED 10.50 credit and two-unit return left eight units after reload. The Arabic payment preview was checked in RTL. Arabic language quality and complete translated documents still need review.
- CSV confirmation created one AED 210 service invoice and an AED 800 journal. Payment allocations survived the backup preview. UAE VAT register differences are visible for review. Testing does not authorize filing.
- A local single-user HTTP test with 10,000 items returned p95 of 68.66 ms for ten concurrent warm reads, 207.41 ms for fresh reads after changes and 490.50 ms for sequential writes. One of five simultaneous writes with the same revision succeeded and four returned 409. See docs/performance-10000.json. This measures loopback HTTP excluding browser rendering.

## Reproduction

Chrome also added a bank statement line for the recorded supplier payment. The exact-match preview left it unreconciled. Confirmation linked it to the correct payment after reload without creating a second payment.

Run the workflow in .github/workflows/verify.yml on a disposable lubriflow_test PostgreSQL database. Use the same test environment and database for the migrated API and scripts, with live messaging disabled. The browser script creates synthetic accounts on each run. Keep the database isolated and discard it after testing.

| Evidence | Run from repository root | Scope |
| --- | --- | --- |
| Browser | .venv/bin/python scripts/browser_acceptance.py | Requires Chrome, Playwright Core, local web with API proxy, PYTHONPATH=backend:backend/tests and ENVIRONMENT=test |
| Local baseline | PERF_ITEMS=10000 .venv/bin/python scripts/performance_check.py | Set PERF_BASE_URL to local API and APP_ORIGIN to the configured frontend |
| Multiple sessions | PERF_COMPANIES=5 PERF_ITEMS=10000 .venv/bin/python scripts/company_load.py | Same environment, one session per company, validates supplier ownership and revision changes |

## Verified during this increment

- Initialized an isolated PostgreSQL 14 instance and applied Alembic migrations from an empty database.
- Found a release blocker: revision 0012 omitted the supplier column required by the shared business-record ORM. This caused 36 integration setup errors. Revision 0016 adds and backfills that column without deleting approval history.
- After the fix, all 276 existing backend tests passed with no skips or exclusions, including API purchasing, concurrent revisions, company isolation, MFA, SSO, messaging, worker checkpoints and local encrypted recovery.
- Added a regression test that queries every ORM table against the migrated database. That test and the independent recovery tests passed (4 tests total); backend lint passed.
- Repeated migrations against a second empty database, ran the recovery/schema tests first to verify independence, then ran the full expanded suite: 277 passed, zero skipped, zero excluded (23.50 seconds).
- Made the recovery test initialize its own checkpoint schema; it no longer relies on the worker test running first.
- Added PostgreSQL-backed GitHub Actions verification. Remote CI has not been executed; the workflow must be pushed to an authorized repository before remote evidence exists.
- Protected the SSO callback integration test with a dedicated-test-database requirement; default test runs must not write SSO state into a development or business database.

These results demonstrate the tested scenarios only. They are not a feature-completeness or production approval claim.

## Remaining engineering and acceptance work

| Priority | Deliverable | Required evidence | State |
| --- | --- | --- | --- |
| P0 | Reconcile older feature-status documents against code and screens | Each launch requirement mapped to implementation, browser path and tests | Pending; this is not yet an exhaustive feature audit |
| P0 | Complete financial scenario coverage and correct discovered gaps | Purchase/sales/stock/AP/AR/FX/reversal/closing fixtures reconcile; UAE accountant review | Partial implementation, review pending |
| P0 | Inspect and restrict role-level business-data exposure | Field/collection authorization matrix and negative API tests | Finance collections restricted in workspace responses. Wider audit pending |
| P0 | Browser purchase-to-payment acceptance | Goods/services, partial/rejected receipt, mismatch, credit, proposal and manual release workflows | Partial Chrome coverage documented above |
| P0 | Usable migration of opening balances and historical transactions | Preview, atomic/idempotent commit, validation and independent balance tie-outs | See December 17 scope above. Full source mapping and independent tie-outs remain |
| P1 | Complete English/Arabic operational UI | Reviewed copy/documents, keyboard and responsive tests | Partial |
| P1 | Provider-connected communications and OCR | Authorized sandbox delivery/extraction, failure/retry and reply handling | Adapters present; acceptance and remaining paths pending |
| P1 | Automation acceptance | Authorized execution, duplicate/retry protection, hold/reviewer workflow and tenant consent | Shared step verification, pause controls, proposal and award tests passed. Provider delivery and real policy acceptance pending |
| P1 | Scale and reporting usability | Pagination, representative concurrent workload, query budgets and reconciled report exports | Five-company baseline measured. Reduce full workspace transfers and verify 400 sessions on representative infrastructure |
| P1 | UAE staging deployment | Reviewed configuration, actual service startup, DNS/TLS, monitoring and alert delivery | Awaiting hosting account/region/domain; implementation review remains |
| P0 before launch | External recovery and independent security assessment | Restore on separate infrastructure, measured recovery, findings remediated | Local recovery passed; external checks pending |
| P0 before launch | Real-business pilot | Named procurement/warehouse/finance testers, approved balances and signed acceptance | Awaiting reviewers and dataset |
| Later | Competitor feature and usability comparison | Exact Zoho Books UAE/Inventory tiers and identical measured scenarios | Pending |

## Launch scope evidence index

Paths are relative to backend/lubriflow, frontend/app and backend/tests. Chrome evidence comes from frontend/tests/purchase.cjs. Each row identifies representative checks and the acceptance work still open.

| Workflow | Screen or action | Implementation and representative tests | Remaining check |
| --- | --- | --- | --- |
| Company setup and role isolation | Company & controls, company switch | company_access.py, company_defaults.py, test_company_memberships.py, test_workspace_refresh.py | Branch and warehouse access matrix, independent assessment |
| Supplier onboarding, requisitions, RFQs and POs | Procurement dashboard, Assist me, Purchase orders | domain.py, procurement_analysis.py, test_procurement_planning_api.py, test_approval_routing_api.py | Complete buyer and approver journey with separation enabled |
| Scheduled and confirmed actions | Assist me, automation | automation.py, workflow_steps.py, assist.py, test_assist.py, test_automation_controls.py | Verify policy limits against pilot scenarios and monitor retries |
| Supplier contact and invoices | Supplier messages, attachments, OCR | messaging.py, ocr.py, test_messaging.py, test_ocr_review.py | Authorized provider delivery, failures, extraction accuracy |
| Inventory, receipt and returns | Goods receipts, stock movements | inventory.py, test_operations.py, test_inventory_issue_method.py | Physical scanner, warehouse count and independent valuation |
| Approvals and payables | Purchase invoices, accounting workbench | accounting.py, test_payment_proposals.py, test_assist_finance.py | Live bank controls and independent close |
| Bank statements | Bank reconciliation, bank-split.tsx | bank_import.py, finance.py, test_bank_split.py, test_bank_group_reconciliation.py | Representative bank exports and unresolved differences |
| Sales and AR | Customer quotations, Sales orders, Sales invoices | sales.py, test_operations.py, test_accounting_extensions.py | Browser run through credit and refund |
| Ledger, FX and reports | Accounting workbench | accounting_reports.py, foreign_banking.py, test_currency_transactions.py, test_accounting_extensions.py | Accountant-approved fixtures and report export tie-outs |
| VAT and tax preparation | UAE reports | uae_vat.py, uae_compliance.py, test_uae_vat.py, test_uae_compliance.py | Effective-date review, statutory examples and independent sign-off |
| Historical imports | Company & controls, CSV preview | assist.py, test_invoice_import.py | Full migration rehearsal and signed control totals |
| Recovery | Readiness checks and backup job | readiness.py, disaster_recovery.py, test_disaster_recovery.py | Timed restore in independent environment and alert receipt |

## Next execution order

1. Preserve this database-backed verification in CI; run it for each accounting, persistence or authorization change.
2. Expand the evidence index into a field-level audit and include the redesigned assistant in the next acceptance cycle.
3. Prioritize financial reconciliation and authorization gaps, then migration and operational usability.
4. Integrate authorized provider sandboxes and deploy staging when access is available.
5. Obtain independent finance/security/business acceptance and operate a limited production pilot.

Required external inputs: cloud account/budget/domain, provider sandbox access, UAE accountant/tax and Arabic reviewers, security assessor, representative anonymized data with expected balances, named business testers, incident owner and agreed recovery/performance targets. Do not send passwords or production secrets in chat; use the deployment secret store.
