# Agent and workflow catalog

One bounded procurement planner and worker share the ERP's command rules. The optional language service can suggest a rewrite. It cannot execute a command. The operations centre is a new supervision surface, not a separate autonomous model. No new independent AI agents were introduced.

| Area | Existing capability and changes on this branch | Operator and decision boundary |
|---|---|---|
| Procurement | Improved bilingual draft, submit and conditional send delegation. Try “Draft POs for PR-000001”. | Buyer confirms exact scope. Approval follows company rules. |
| RFQs | Improved quotation inbox, reminders and award interpretation. “اعتمد عرض السعر وأرسل للموافقة” needs one RFQ ID. | Buyer reviews offer. IMAP required for monitoring. |
| Inventory | Improved threshold batches and separate forecast previews. “Handle shortages” or “Forecast reorders”. | Buyer confirms requisitions. Stores verifies physical stock. |
| Approval | Improved waiting visibility, cancellation and rejection handling. | Authorized reviewer decides. Cancellation cannot undo earlier changes. |
| Supplier | Qualification expiry notices and contact revalidation. | Buyer or admin reviews. No bank changes by agent. |
| Stores | Incoming and overdue order notices. | Stores records actual receipt. |
| Quality | Hold and rejection notices. | Quality role inspects actual goods. |
| Payables | Exception and due notices alongside matching and proposal previews. | Finance reviews, separate approval as configured. |
| Bank | Unmatched notices and existing matching previews. | Finance verifies imported references. No live transfer. |
| Accounting and VAT | Existing journals, reports and tax workpapers, scheduled finance pause. | Finance checks postings. No filing agent. |
| Sales | Open order notices and existing manual sales documents. | Sales validates delivery and customer records. |
| Manufacturing | Draft and released production notices when enabled. | Production and stores validate consumption and output. |
| Communications | Improved outbox pause, monitoring and duplicate checks. | Authorized channel, supplier consent and provider required. |
| Management | New role queues and delegated-job metrics. | Admin sees company aggregate, others see own job metrics. No inferred savings. |

Use [permissions](ROLE_PERMISSION_MATRIX.md) and [workflows](BUSINESS_WORKFLOWS.md) together. A notice is a link to work and never an authorization. The five pause controls govern delegated procurement, scheduled routines, quotation polling, delivery and scheduled finance. Channel availability also depends on configuration and credentials. Pausing cannot withdraw a provider request already in flight.

### Scoped delivery follow-ups

The procurement planner also handles “Show overdue orders”, “Only from [supplier]” and “Remind them” within one review. The user selects up to ten current orders. The final turn invokes the existing delivery-chase planner, which checks outstanding quantity, qualification, consent, initial delivery and reminder intervals. The user must confirm before the worker runs. See [buyer walkthrough](BUSINESS_WORKFLOWS.md).

### Finance review

Assist now supports an invoice-based cash outlook, payment proposal preparation for a named supplier and a read-only invoice discrepancy review. Source records, calculations and preview controls are available in English and Arabic. These actions use deterministic services with existing authentication, revision and confirmation checks. They add no external model, bank service or authority to transfer funds. See the [worked examples](BUSINESS_WORKFLOWS.md).
