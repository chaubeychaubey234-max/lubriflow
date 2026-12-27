# Permissions and operational review

The domain command allowlist, company membership, API role checks, document state and configured separation rules all apply. Navigation is for discovery. A visible link cannot grant permission.

| Synthetic role | First work group | Approval boundary |
|---|---|---|
| Admin | Overview, automation, audit, settings | Can pause a channel with a reason. Privileged authentication policy still applies. |
| Buyer | Requests, RFQs, quotes, orders, messages | Can delegate purchasing, cannot approve as an approver. |
| Approver | Orders and requests | Can decide within the applicable route. Cannot record a supplier payment. |
| Finance | Books, invoices, payments and bank | Financial actions require separate validation. No delegated buyer authority. |
| Stores | Inbound orders, receipts and stock | Can record physical movements. Cannot approve a PO. |
| Quality | Inspection queue | Inspection decisions do not grant posting rights. |
| Sales | Quotes, orders, delivery and receivables | Sales operations alone grant no purchasing delegation. |
| Requester | Own request notices | Creates requisitions. Cannot approve them as requester. |

Review the full action sets in backend/lubriflow/domain.py and accounting.py, then endpoint guards in auth.py, assist.py and control.py. Production, supplier, viewer and system identities are outside this eight-role walkthrough. Granular department and project policy testing remains open.

## Assignment and payment boundaries

Only finance and admins can view the cash outlook, request matching evidence or prepare scoped payment proposals. Confirmation creates a pending proposal. Existing approval and payment recording commands remain separate.

An employee can claim a visible unassigned notice, release their own task or escalate it. An admin can assign another eligible company member or release assigned work. Explicit company access takes precedence over a home-company role, including revocation. An escalation is reserved for administrator triage. Notes are visible to authorized viewers of the notice. A changed assignment rejects an outdated handoff. Acknowledgement cannot close or modify the underlying document.

## Custom role boundaries

See the [configuration guide](TEAM_OPERATIONS.md). Standard custom roles retain base visibility and narrow workspace actions. The routines permission also requires every underlying action, including order creation for conversion or award. Manual-only actions stay unavailable to the workflow planner. Private roles receive a server-filtered response across selected collections and can opt into confirmed workflows for individually permitted field edits only. Location scopes match explicit record tags. Directory labels alone do not grant access.

See the [field-level matrix](EDIT_MATRIX.md) for the individual grants. The separate requestCorrection permission allows requests on visible records only. Standard operational staff have this permission by default. Viewers, suppliers and system accounts cannot submit them. Custom roles must explicitly include it. Only a different company administrator can resolve or decline.
