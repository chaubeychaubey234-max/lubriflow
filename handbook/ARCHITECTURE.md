# Architecture and code map

[Home](../README.md) · [Review scenarios](REVIEW.md) · [Source index](FILES.md)

## Follow a purchase

1. [The workspace](../frontend/app/page.tsx) loads company state and chooses a screen. [Form definitions](../frontend/app/forms.ts) describe inputs. [Navigation](../frontend/app/navigation.mjs) hides irrelevant links. The server must authorize each request independently.
2. [API routes](../backend/lubriflow/api.py) accept requests. [Authentication](../backend/lubriflow/auth.py) resolves the session and [company access](../backend/lubriflow/company_access.py) resolves the role for the selected tenant.
3. [Repository operations](../backend/lubriflow/repository.py) load the company state. Look for `tenant_lock`, `load`, `execute` and `save` when tracing a write. Inspect [SQLAlchemy models](../backend/lubriflow/models.py) and [schema migrations](../backend/migrations/versions) together. Records include JSON payloads. Before changing a field, check readers, older records, exports and migrations.
4. [Domain actions](../backend/lubriflow/domain.py) check permissions and business conditions. Trace `act` to the action branch, then follow any module call. Inspect `received`, `billed`, `match` and `balance` when a supplier invoice is held.
5. Reload the saved record, inspect stock and ledger consequences and verify the action history. UI feedback alone cannot establish persistence.

## Module responsibilities

All Python paths below are relative to [backend/lubriflow](../backend/lubriflow). Web components live in [frontend/app](../frontend/app).

| Area | Python entry points | Browser entry points |
| --- | --- | --- |
| Setup and identity | cli, company_defaults, companies, company_access, auth, security, mfa, sso | company-setup, security |
| Procurement | domain, procurement_analysis, approval_policy | procurement-dashboard, forms, overview |
| Supplier and document intake | messaging, message_delivery, agent_mail, storage, ocr | page, assist-panel |
| Warehouse and planning | inventory, material_planning, manufacturing | material-planner, forms |
| Sales | sales, domain | page, forms |
| Books and payments | accounting, accounting_reports, finance, finance_scheduler, currency_precision | accounting-workbench, voucher |
| Statements and imports | bank_import, foreign_banking, history | bank-split, accounting-workbench |
| UAE tax | uae_vat, uae_tax_api, uae_compliance, uae_compliance_api | accounting-workbench, company-setup |
| Operations | readiness, backup, disaster_recovery, worker | overview, page |

## Confirmed work

- [Assist panel](../frontend/app/assist-panel.tsx) captures intent and shows the proposed effects. [Examples](../frontend/app/agent-examples.ts) are prompts. [Order history](../frontend/app/use-order-history.ts) refreshes queued work and keeps responses scoped to the selected company context.
- [Language parsing](../backend/lubriflow/agent_language.py) separates instructions. [Goals](../backend/lubriflow/agent_goals.py) resolve supported actions and records. [Model suggestions](../backend/lubriflow/agent_model.py) require configuration and company opt-in.
- [Assist routes](../backend/lubriflow/assist.py) own previews, confirmation, delegation, cancellation and receipts. [Workflow steps](../backend/lubriflow/workflow_steps.py) apply domain actions and describe effects. Read `store_preview`, `delegate`, `run_order_job` and `order_once` in that order.
- [Worker](../backend/lubriflow/worker.py) processes jobs outside the browser. A purchase waiting for approval can resume later. Check current permissions and changed records before assuming an old preview is still executable. Review newly received prices separately.
- [Scheduled automation](../backend/lubriflow/automation.py) uses a separate LangGraph execution path. Review both paths when changing policy. Mailbox polling uses one background thread per worker and a PostgreSQL advisory lock. The configured company, current invitation and supplier contact constrain intake. A matching address alone does not establish the sender's identity.

## Boundaries to preserve

Keep state-changing rules on the server. Preserve separation of duties, approval limits, closed-period checks, currency precision and tenant scope. Avoid direct edits to posted records. Review changes to financial behavior with a qualified reviewer. Keep provider calls separate from the database commit and reconcile uncertain delivery before retrying.
