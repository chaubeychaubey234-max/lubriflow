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

## Finance inspection

Use Finance or Admin in the synthetic company.

1. Open Assist and type **Show cash forecast**. Filter by currency, supplier or customer, invoice and due dates. Each bucket shows expected collections, payables and the difference. Expand an invoice to see the gross amount and settlement activity. Compare the CSV with its source invoices. This is based on current open invoices, excluding unallocated advances, future sales and opening cash.
2. Under Financial books, open **Review cash outlook**. Choose a bank and proposed payment date. Select eligible bills manually or select the earliest 25 within the filters. Preview the proposal. Confirming saves it for independent approval. Use a different authorized reviewer for the decision. Never record an external release that did not occur.
3. Before another proposal reserves the same invoices, try **Prepare payments for Dune Packaging** or **جهز دفعات المورد Dune Packaging** in Assist's task search. You can append **due by YYYY-MM-DD in AED** or **حتى YYYY-MM-DD بعملة AED**, with a real date today or later. This uses the default bank only. If the name is ambiguous, specify the exact supplier ID. Multiple currencies, existing reservations and over 25 results require narrower scope or manual selection. Inspect the proposed date, supplier, invoice references, net amounts and account before confirming.
4. Ask **Explain invoice differences** or **شرح فروقات الفواتير**. Expand a flagged bill. Review net price, quantities, credited quantities, accepted receipts, tax, freight and tolerance. The updated matching preview only changes matching status when confirmed. An invoice must still pass the existing posting checks.
5. In bank reconciliation check currency, amount, date distance, candidate references and warnings. A similar reference does not qualify for automatic matching. Review ambiguous and limited searches manually.
6. In the overview daily queue expand an unassigned notice. Take ownership. Use Assigned to me to find it again. Release or escalate it with a reason. Admin can assign eligible active staff. Follow-up responsibility grants no new permissions. An escalation appears in the admin queue and sends no external message.
