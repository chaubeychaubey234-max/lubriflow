# Section-by-section review

[Home](../README.md) · [Code map](ARCHITECTURE.md) · [Verification record](VERIFICATION.md)

Use a private development company. Use different users for buyer, approver, stores and finance. Keep external messaging disabled. Record the role, company, document IDs, expected outcome, observed outcome and any evidence for each row. Mark a blocked case as blocked.

## Worked example

Use a fictional supplier and a tracked item with zero opening quantity. Set a unit price of AED 5.00. Where a synthetic 5% tax treatment is configured, ten units give AED 50.00 before tax, AED 2.50 tax and AED 52.50 total. A first receipt of four units leaves six outstanding. The first four units alone give AED 21.00 including tax. This arithmetic fixture does not establish tax eligibility.

| Step | Try this | What to inspect |
| --- | --- | --- |
| 1. Setup | Provision trading and services companies. Switch between them. | Independent company settings, users, documents and dashboard totals. |
| 2. Permissions | Sign in as buyer, approver, stores and finance separately. | Access matches assigned duties. Confirm the buyer cannot approve their own restricted purchase. |
| 3. Suppliers | Create two fictional suppliers. Qualify one first. | An unqualified supplier should be held where qualification is required. Review changes to payment details separately. |
| 4. Catalog | Add the item, unit, warehouse and stock limits. | Check quantity precision and unit conversion. Repeat with a service that does not require stocked goods. |
| 5. Requisition | Request ten units and route for approval. | Review the approval owner, thresholds, comments and rejection path. |
| 6. Sourcing | Invite eligible suppliers, compare price, freight, validity and lead time. | Check identical baskets. Record the award decision. A queued invitation still needs delivery evidence. |
| 7. Order | Draft, submit, approve and issue the PO. | Correct supplier, currency, tax, approval trail and document reference after refresh. |
| 8. Receiving | Record four actual units. Test inspection hold on a separate receipt. | Six outstanding. Rejected stock must not become available. Check warehouse and traceability fields. |
| 9. Invoice | Attempt billing ten against four received. Then use a separate valid four-unit case. | Inspect the mismatch and its reason. Verify the correct invoice reaches matching and posting only once. |
| 10. Payables | Prepare a payment proposal. Have finance review it. | Confirm no bank transfer occurs on proposal creation. Compare allocations, open balance and journal references. |
| 11. Returns | Return part of an accepted delivery and record a linked supplier credit. | Stock, credit amount, tax adjustment and AP reflect the same transaction once. |
| 12. Accounting | Drill into journal, trial balance, P&L and balance sheet. | Debit equals credit. Follow source references. Compare AP with the supplier balance and explain differences. |
| 13. Banking | Preview a sample CSV. Test duplicates, splits and reversal. | Check date format, signed amounts, references, unmatched entries and balance after reversal. |
| 14. Tax and FX | Review tax registers and test one foreign invoice and settlement. | Record effective rate, rounding, recoverability and settlement differences. Do not file a return. |
| 15. Inventory | Transfer, count and reserve stock. Test a second warehouse. | Compare on-hand and available quantities, valuation and movement history. |
| 16. Sales | Trace a quote through order, delivery, invoicing, return and collection. | Reconcile receivables, sales credits and stock movements. |
| 17. Optional assembly | Enable manufacturing in a separate test company. Try a BOM and partial output. | Review component consumption, remaining work, finished stock and cost. |
| 18. Agent | Preview two linked tasks, cancel once, then repeat and confirm. | Verify the exact records before confirmation. Refresh and inspect the job receipt. Test stale, duplicate and unauthorized requests. |
| 19. Integrations | Inspect attachment handling, OCR review, email intake and delivery status. | Use synthetic documents. Check incorrect sender, duplicate reply, unsupported format and timeout behavior. |
| 20. Reporting | Compare dashboards, exports and underlying records across periods. | Keep currencies separate. Review Arabic layout, narrow screens, keyboard access and print output. |
| 21. Operations | Inspect migration, backup and restore evidence. | Restore into an isolated database. Compare key totals and attachments. Record elapsed time and data loss window. |

## Stop and investigate

Stop a release for cross-company visibility, unauthorized actions, unbalanced postings, duplicate payments, incorrect stock, lost records or a failed restore. Save redacted evidence with the source revision and reproduction steps. Never include passwords, authentication codes, confidential invoices or raw banking details.
