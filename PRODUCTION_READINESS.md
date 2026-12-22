# Release decision

**Hold for synthetic testing.** These changes have local regression evidence. No deployment, real supplier communication, payment initiation, filing, production data change or change to MFA policy was made.

| Gate | Required evidence before release |
|---|---|
| Reproducibility | Deploy the reviewed hash in isolated UAE staging. Confirm the build identifier, login, privileged MFA and role revocation. Keep provider traffic disabled. |
| Integrity | Reconcile signed opening balances, AP, AR, journals, stock valuation, FX, taxes and reversals using independent expectations. Block release on unexplained differences. |
| Access | Independently assess tenant, role, branch, secrets and attachment isolation. Exercise stale membership, session revocation, approval separation and emergency stop. |
| Recovery | Restore a representative encrypted backup into an empty target. Reconcile database and documents. Measure recovery time and data loss. Rehearse rollback with workers stopped. |
| Reliability | Measure latency under agreed load, repeated callbacks, worker interruptions and ambiguous delivery. No duplicate sending or payment recording. |
| Business | Obtain procurement, stores, quality, finance, sales and admin acceptance in both languages. Document remaining exceptions and assigned owners. |

Keep consequential operations behind human approval. An approved provider sandbox and a separate decision are required before any live integration. No assurance of regulatory compliance or parity with Zoho or Tally is implied.
