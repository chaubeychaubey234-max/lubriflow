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
- **File scanning** requires a working clamscan installation and current signatures on the API host in production. A failed or unavailable scan prevents storage. Local development and tests require SCAN_UPLOADS=true to exercise the external scanner. The stock application container does not provision signatures. Validate with an approved scanner before enabling commercial uploads.

## Implementation boundaries

- Company membership and existing read permissions still apply. Custom roles restrict workspace actions. Standalone automation and administration writes are denied to restricted profiles. Department-only profiles restrict the team directory and document follow-ups. Other ERP views still use standard company permissions. Branch and warehouse assignments are directory metadata. Broader field-level read controls and separate export policies remain open.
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
