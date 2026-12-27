# Team centre and supplier desk

Use a disposable UAE trading company with fictional records. Apply migrations through 0022 to the test database before starting the API and worker. Sign in using separate browser profiles for each participant.

## Review in sequence

1. As administrator, open **Team centre → Departments**. Add a parent and a purchasing department. Assign existing employees under **Directory**, set their titles, locations and reporting managers, then check **Hierarchy**. Cycles are rejected. Use the existing company access screen for account creation and membership changes.
2. Under **Roles**, choose a standard role and select the workspace actions to retain. Assign the custom role under **Directory**. A blank set denies workspace actions. A blank role selection restores standard access after review. Test with a buyer limited to comments and confirm the server denies new supplier creation.
3. Optional manager review restricts manual requisition decisions to the selected manager. Choose an eligible approver or administrator. A personal ceiling applies to manual PO approvals in base currency. Existing approval rules still apply. Review outstanding routes before changing managers or removing staff.
4. Open an order, requisition, receipt or invoice and select **Assign follow-up**. Choose a colleague and due date, mention other eligible people and write instructions. Check **Inbox** in a second session. Reply, snooze, mark read, complete or reassign the work. Closing a task leaves the underlying voucher unchanged. Overdue items appear for eligible supervisors. Revoking membership or disabling a local employee returns open follow-ups in that company to the administrator.
5. As a supplier, inspect posted invoices, outstanding amounts and recorded payment history. Submit a proposed delivery date, onboarding question or dispute. Attach PDF, PNG or JPEG evidence to a submitted invoice. A staff reviewer answers through **Supplier requests**. An administrator can share and withdraw a supplier-specific public contract summary. Only the explicitly entered text is published. No bank details, payment release or receipt are changed by this exchange.
6. Under **Agents**, inspect worker liveness and job status, launch an available workflow through its preview, or assign a review. Administrators can see the company queue and cancel pending work with a reason. Cancellation preserves committed steps. The reviewer gains no additional execution permissions.

## Additional controls

- **Reviews** holds proposed role and profile changes for 48 hours. A different administrator must approve or reject with a reason. The maker can withdraw. Approval checks the original record again. Production requires two active administrators. A single administrator in a development or test environment can still configure a fixture directly. Membership creation and account revocation remain separate controls.
- **Vacation cover** lasts up to 90 days. Choose a colleague with the same department, role and workspace permissions. Save any role change first. Coverage grants follow-up access only. Open overdue tasks escalate in the inbox to the first, second and third reporting levels on overdue days 1, 3 and 5 respectively, subject to access. The operational date is UTC. Priority mode limits unread alerts to mentions and overdue work.
- **Bank change verification** records a callback request, then a verification and a second independent review by finance or administration. Use an existing trusted contact channel outside this system. Record only a case identifier such as CASE-123. No account change is executed. This is a review record and cannot establish the identity of the caller.
- **Agent recovery** starts a fresh review for supported job types. Always reselect and check the current records. No previous confirmation is reused. Unknown job types reopen the general planner.
- **File scanning** requires a working clamscan installation and current signatures on the API host in production. A failed or unavailable scan prevents storage. Local development and tests require SCAN_UPLOADS=true to exercise the external scanner. The production Compose overlay runs FreshClam and mounts signatures read-only in the API container. Check the signature service health before accepting uploads. Validate with an approved scanner before enabling commercial uploads.

## Implementation boundaries

- Company membership and existing read permissions still apply. Custom roles restrict workspace actions. Standard custom roles may opt into confirmed routines. Other standalone automation and administration writes remain denied. Department-only profiles restrict the team directory and document follow-ups. Directory assignments do not set visibility by themselves. Select a private scope to enforce it. Collection and financial CSV permissions are independent of on-screen access.
- PostgreSQL notifies API listeners about committed changes using an opaque company ID. Browsers receive refresh signals without record contents. A six-second clock check covers other processes. Overview refreshes when safe. Editors and other pages receive a refresh prompt. Team writes use a shared company revision. Busy companies can see unrelated stale-edit warnings. Supplier service requests have separate per-supplier revisions.
- The team inbox covers eligible work and operational notices. Badge preferences apply to team tasks. Channel schedules remain open. Supplier threads show a refresh prompt after changes. Real identity verification, external delivery and bank integration need provider acceptance.
- The agent panel surfaces the existing supported actions and 50 delegated jobs per page, active first. A heartbeat means a worker recently ran its loop. It does not prove each provider is available. Automatic recovery across every module, complete multilingual coverage and load testing of historical queues remain open.
- Validate concurrent updates at realistic scale, recovery, roles across multiple companies, accessibility, Arabic, and finance with independent reviewers before rollout.

## Reproduce the review

Use the installed project environment, PostgreSQL tools, Chrome and frontend dependencies. Keep ports 3324 and 58326 free. These checks use disposable databases.

```sh
.venv/bin/python scripts/check_database.py --upgrade-check
node --test frontend/tests/*.test.mjs
TEAM_REVIEW=1 API_INTERNAL_URL=http://127.0.0.1:58326 npm --prefix frontend run build
.venv/bin/python scripts/check_database.py --browser --team
```

The optional review build uses a separate output directory. Next.js may update local generated type references to that directory. The default deployment still uses the normal Next.js build path.

## Review a workflow

Open the assistant and expand **Multi-step workflows and saved routines**. In a test company, leave one existing draft order and approve two new requests with supplier-linked items. Enter:

    Draft purchase orders then submit them for approval

Review the proposed records. Confirm once and check the resulting order history. The existing draft should remain untouched. To narrow the command, use an exact supplier name or ID in double quotes, for example:

    Draft purchase orders for supplier "Dune Packaging" then submit them

Substitute an actual supplier in the test company. Mixed-supplier requests need manual review in this mode. **Submit draft orders** explicitly selects eligible existing drafts. **Submit them** refers only to the previous conversion. A changed workspace, expired preview or changed permissions may require a fresh preview.

Save a personal routine and enable **Check daily**. The worker checks eligibility once per Dubai date. Review the count and preview again before confirming. A paused workflow, invalid configuration or lost access can prevent a simulation. Saving or scheduling a routine never authorizes execution.

The parser accepts supported English and Arabic phrases, up to eight clauses and 25 actions. It can draft orders and RFQs, submit orders for approval, check invoices, reconcile exact bank matches, propose payments and prepare stock requests. Unsupported instructions require rephrasing or manual work. Payment release, physical receiving and filing are outside this command set.

## Configure private record access

In **Team centre → Roles**, choose a base role. Standard access keeps its read permissions. Private views use a separate server response containing only selected records and fields. Base-role restrictions on financial records, documents, communications and personal drafts apply first.

| Scope | Records included |
| --- | --- |
| Own | Records attributed to the signed-in employee |
| Department | Own records plus those of active colleagues in the same current department. Without a department only the employee's records appear. |
| Company | Selected collections across the current company within base-role limits |
| Branch or warehouse | Records with an exact matching branch or warehouse ID on the record. Untagged records are excluded. |

Choose the collections and optional field groups. In **Hide fields for individual record types**, disable amounts for orders while allowing item prices, for example. Check with a separate account after assigning the role under **Directory**. The server filters scalar fields, line items and journal entries. IDs, dates, due dates and status may remain visible, and requisition entry includes the active item catalogue. The private desk supports requisition entry, decisions and the narrow changes below. Approvers need quantities and amounts. Self-approval is prohibited.

**Manual-only actions** allows staff to do a task manually while excluding it from the routine planner. For example, allow order creation, conversion and submission. Mark submission manual-only. The employee can confirm creation through the agent and submit manually. Select standard visibility and explicitly allow confirmed workflows to use this feature. Private views exclude workflow execution. Sensitive role changes in production require another administrator.

## Examples for reviewers

Use the assistant's append option to combine tasks. Replace example IDs with active records. Check the displayed changes before confirming.

| Instruction | Expected behavior |
| --- | --- |
| Count pending requisitions | Count only visible records with that status. Also available in the private search box. |
| Draft RFQs then queue those invitations | Prepare invitations only for newly drafted RFQs. Missing consent blocks the transaction. |
| Queue supplier reminders for supplier "Dune Packaging" | Only eligible messages for the named supplier. The messaging service still controls delivery. |
| Convert sales quote SQ-000001 | Create a sales order from a valid open quote. Both permissions are required. |
| Release production order PROD-000001 | Release a draft without recording physical consumption or output. |
| Release reservation RES-000001 because "Customer cancelled" | Release a specific active reservation. |
| Close RFQ RFQ-000001 because "Bidding ended" | Close an open RFQ. |
| Cancel payment proposal PP-000001 because "Replacement requested" | Cancel an active proposal. This does not reverse a payment. |

The examples use supported phrases. Unknown conditions can require manual entry. Confirmation is separate from approval, and queuing a message does not guarantee delivery. Record counts describe the current workspace snapshot, not historical totals.

## Changes with a reason

Use the change form above the document table or preview a command under **Multi-step workflows and saved routines**. Substitute the actual IDs, quantities and dates. The action must be enabled in the role. A private desk can also preview and confirm explicitly granted field changes through Edit records. The agent uses the same checks and records the reason, actor, date and before and after values.

| Instruction | Conditions |
| --- | --- |
| Change PR-000001 ITM-000001 quantity to 8 because "Updated forecast" | The requester owns the pending document. The line uses the base unit. |
| Reschedule PO-000001 to 2030-05-15 because "Supplier ETA" | The order is a draft without downstream activity. |
| Change due date for BILL-000001 to 2030-06-30 because "Revised terms" then match BILL-000001 | The bill awaits matching. This operation preserves invoice amounts. |

The agent shows proposed changes before confirmation. A stale preview must be replaced. Branch and warehouse views allow granted field changes and correction requests on matching records. Editing posted documents or changing another person's requisition is outside these permissions.

## Reports and CSV exports

Go to **Team centre → Roles → Reports and CSV exports**. A custom role starts without CSV grants. Enable individual collections and, for a standard finance role, choose from trial balance, ledger, ageing, reconciliation, budget, cash movements and open invoices. The report blocks cover finance, purchasing insights, inventory and traceability, UAE tax checks and cash outlook. They do not remove the underlying standard workspace records. Use private visibility to restrict those.

A CSV export reads the current company and workspace version again. Private exports contain only permitted scalar columns across all visible rows in the selected collection, regardless of the search filter. Nested lines are excluded. The financial report date range is applied on the server. CSV permissions cannot prevent someone from copying information they can already read.

## Edit records and request corrections

Use the pencil in the header. Select a record type, field and matching record. For a line change choose the item as well. Enter a reason and check the old and new values. Use manual review for one change, or queue up to eight eligible changes and confirm the combined preview. If the record, role or company changes, refresh and check the proposal again.

In Team centre, grant only the actions required for each custom role. Private roles also need the matching collection and visibility groups in the [edit matrix](EDIT_MATRIX.md). Enable confirmed workflows separately. Manual-only settings override workflow access. Branch and warehouse scopes exclude untagged rows. A private workflow cannot create unrelated records.

Examples for the workflow box, using sample IDs that must exist in the active company

- `Request 2 ITM-000001 and 4 "Cartons"` creates a pending requisition after confirmation. Use exact active item names, SKUs in quotes or IDs. The proposal uses base units and catalogue prices.
- `اطلب 3 ITM-000001` requests three base units.
- `Set item category on ITM-000001 to "Packaging" because "Catalogue cleanup" then change item lead days on ITM-000001 to 10 because "New supplier terms"` previews two changes together.
- `Change order quantity on PO-000001 item ITM-000001 to 3 because "Revised demand"` requires a manual draft and an unambiguous line.

Use **Correction requests** for a protected or posted record. Select a visible record with an ID and describe the issue without including secrets. The requester can withdraw an open ticket. A different administrator can record the resolution or decline with an explanation. Use the original accounting, inventory or purchasing workflow for credit notes, reversals, adjustments or replacement documents. Closing the ticket leaves the transaction untouched. Refresh requests to see new decisions.

## Conversational edits and personal routines

Open the assistant, describe the task and press Enter. Review the affected IDs, amounts, dates and values before confirming. If a single field change lacks a reason, the search box asks for one. Use the exact item name, SKU or internal ID. Put names containing punctuation or command words in double quotes. Use IDs in private views.

| Example | What to expect |
|---|---|
| We need 4 Cartons and 2 Labels | One pending requisition, if both names uniquely identify active items. |
| Could you please change the category of ITM-000001 to Packaging because audit then change its item lead time to 9 days because new terms? | Two field previews for the same item. One confirmation applies both. |
| Change the delivery date of PO-000001 to tomorrow because traffic | A draft order date in Dubai local time. Inspect the absolute date in the preview. |
| Convert PR-000001 into a purchase order then send it for approval | Only orders generated from the named approved request proceed to submission. Approval is separate. |
| نحتاج ٣ صناديق و٢ ملصقات | Request three boxes and two labels using matching Arabic catalogue names. |

This interpreter supports bounded English and Arabic instructions. It does not infer arbitrary conditions or resolve pronouns across separate messages. Split complex requests into explicit steps. Recheck all targets and constraints in the preview. No external language service is required for these examples.

Under **Multi-step workflows and saved routines**, use **Edit routine** to change a personal routine's name or instructions. Saving a revision pauses daily checks and clears the prior eligibility count. Preview the new version before enabling checks again. Daily checks simulate eligibility only. A stale edit is rejected.

## Editing protected records

The correction dialog has two entry types. A **Personal note** is visible only to its author in the dialog. It is stored on the company server and should never contain secrets. A **Request administrator review** entry is shared with administrators. Open requests can be revised or withdrawn by their author. Reviewers can inspect earlier versions. Refresh after a conflicting edit. Each entry supports up to 50 revisions.

Access requires the requestCorrection grant, a visible collection and a visible string record ID. Posted journals, payment history, audit entries and immutable BOM versions remain intact. Notes and correction requests do not perform a reversal or change a balance.

Run `python scripts/edit_matrix.py --check` to verify that the [permission matrix](EDIT_MATRIX.md) reflects the current field registry.
