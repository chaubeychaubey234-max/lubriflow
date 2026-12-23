# Business review paths

Use an isolated company. Preserve separate requester, approver and finance identities. Watch the underlying document status after each action.

1. Select an active item in Assist, or review threshold shortages. Check base unit, supplier, price and quantity. Confirm only the selected rows. A new requisition awaits review. Refresh eligibility before continuing the next batch.
2. Approve the request independently. Choose quotation sourcing or direct purchase. For two different requests, try “Draft POs for PR-000001, then create RFQs for PR-000002” with real fixture IDs. Confirm once, review both resulting links and verify that neither document was sent.
3. In monitored replies inspect the oldest invitation, compare the sender and prices and review the digest-bound preview. Reject or archive unsuitable replies with reasons. A reply is never authority to award. Use the quote ID explicitly to propose an award.
4. For conditional sending, review each recipient before delegation. A waiting job can be cancelled. If the supplier changes or the approver rejects, inspect the recovery reason and refresh the source documents. Never replay a batch blindly. An outbox entry is evidence of queuing only.
5. Stores records actual quantities. Inspect held stock before acceptance. Check partial quantities, invoice mismatch, correction or return, supplier credit and the resulting balances. Do not manufacture a receipt to clear an exception.
6. Finance previews matching and confirms eligible postings. Independently review payment proposals, record synthetic settlements and reconcile the bank line once. Compare exported totals against the ledger and outstanding amounts. No money moves in these tests.
7. In Overview, mark a notice read and verify the document remains open. Search by ID and resolve the underlying work in the relevant module. Admin changes to workflow pauses require a reason and current company revision.

Browser evidence covers selected paths in [test results](TEST_RESULTS.md). These review instructions also include paths requiring human acceptance.

## Buyer walkthrough for overdue orders

1. Open Assist and select **Review overdue deliveries**, or type “Which orders are late?” / “اعرض أوامر الشراء المتأخرة”.
2. To filter the list, enter “Only from Atlas” / “فقط من Atlas” using an exact supplier name or ID from the list. Filtering clears prior selections. If names coincide, use the ID.
3. Check one to ten orders. Choose **Preview reminders** or type “Remind them” / “ذكرهم”. Review the order IDs and recipients. If any order is ineligible, correct the selection before continuing.
4. Confirm only after checking the preview. The existing worker rechecks permissions and document state before queuing any messages. An outbox entry does not establish delivery.
5. Use **Clear delivery review** to start another task. After a company revision change, start a fresh review. This context is local to the open buyer panel. It does not carry over to another company.
