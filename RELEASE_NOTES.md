# Development review since f88cfe5

- Buyer previews validate each clause and its scope. Bilingual quote awards stay together. Shortage planning supports narrower item selections and explicit batch totals.
- Waiting work stays above paginated history. Job receipts link individual documents, show actual lifecycle timestamps and explain common failures.
- Monitored quotation replies are available oldest first. Buyers can inspect, archive or reject a specific digest. The first poll of a legacy cursor can revisit earlier mail. Review results before acceptance.
- Daily navigation and company-scoped notices link users to underlying work. Administrators can pause five workflows with an audited reason. Job success refers to ERP processing, including queued messages, never proof of provider delivery.
- Books actions wrap at intermediate widths. Mobile list actions can wrap below long membership details.
- Apply migration 0019 before running this revision. Review [upgrade notes](DATABASE_MIGRATIONS.md) and [release gates](PRODUCTION_READINESS.md).

The full file inventory is in [the source index](handbook/FILES.md). For the exact change set run `git diff --name-status f88cfe5 HEAD` on the review branch.

## Follow-up since c22ea45

Buyers can review overdue orders, narrow the list by supplier and request reminders for checked orders in English or Arabic. The preview endpoint accepts optional delivery context. Requests without that context still use the existing planner. The review uses the ERP operational date and requires current company data. No additional database migration or live service is needed to preview eligible reminders.
