# Team centre and supplier desk

Use a disposable UAE trading company with fictional records. Apply migration 0021 to the test database before starting the API and worker. Sign in using separate browser profiles for each participant.

## Review in sequence

1. As administrator, open **Team centre → Departments**. Add a parent and a purchasing department. Assign existing employees under **Directory**, set their titles, locations and reporting managers, then check **Hierarchy**. Cycles are rejected. Use the existing company access screen for account creation and membership changes.
2. Under **Roles**, choose a standard role and select the workspace actions to retain. Assign the custom role under **Directory**. A blank set denies workspace actions. A blank role selection restores standard access. Test with a buyer limited to comments and confirm the server denies new supplier creation.
3. Optional manager review restricts manual requisition decisions to the selected manager. Choose an eligible approver or administrator. A personal ceiling applies to manual PO approvals in base currency. Existing approval rules still apply. Review outstanding routes before changing managers or removing staff.
4. Open an order, requisition, receipt or invoice and select **Assign follow-up**. Choose a colleague and due date, mention other eligible people and write instructions. Check **Inbox** in a second session. Reply, snooze, mark read, complete or reassign the work. Closing a task leaves the underlying voucher unchanged. Overdue items appear for eligible supervisors. Revoking membership or disabling a local employee returns open follow-ups in that company to the administrator.
5. As a supplier, inspect posted invoices, outstanding amounts and recorded payment history. Submit a proposed delivery date, onboarding question or dispute. Attach PDF, PNG or JPEG evidence to a submitted invoice. A staff reviewer answers through **Supplier requests**. An administrator can share and withdraw a supplier-specific public contract summary. Only the explicitly entered text is published. No bank details, payment release or receipt are changed by this exchange.
6. Under **Agents**, inspect worker liveness and job status, launch an available workflow through its preview, or assign a review. Administrators can see the company queue and cancel pending work with a reason. Cancellation preserves committed steps. The reviewer gains no additional execution permissions.

## Implementation boundaries

- Company membership and existing read permissions still apply. Custom roles restrict workspace actions. Standalone automation and administration writes are denied to restricted profiles. Branch and warehouse assignments are directory metadata. Field-level controls, independent export permissions, department-wide data isolation and two-person approval of role changes remain open.
- Per-process server events signal committed changes without carrying document data. A six-second clock check covers other processes. Overview refreshes when safe. Editors and other pages receive a refresh prompt. Team writes use a shared company revision. Busy companies can see unrelated stale-edit warnings. Supplier service requests have separate per-supplier revisions.
- The team inbox covers eligible work and operational notices. Badge preferences apply to team tasks. Per-channel notification schedules, vacation coverage and automatic escalation chains remain open. Supplier threads require refresh. Supplier verification, external delivery acceptance, file scanning and secure bank-change workflows require additional work.
- The agent panel surfaces the existing supported actions and up to 100 delegated jobs, active first. A heartbeat means a worker recently ran its loop. It does not prove each provider is available. Automatic recovery across every module, complete multilingual coverage and full job pagination remain open.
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
