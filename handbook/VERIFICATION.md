# Historical verification record

For the latest local review, see [test results](../TEST_RESULTS.md).

[Home](../README.md) · [Review scenarios](REVIEW.md) · [Development](../CONTRIBUTING.md)

This record describes a local review of the source package on macOS. The browser used isolated, synthetic data. No credentials or runtime database are included.

| Check | Result | Scope |
| --- | --- | --- |
| Backend lint | Passed | Configured Ruff rules on backend code and new verification scripts |
| Fresh PostgreSQL database | Passed | Applied the Alembic chain through revision 0018 |
| Python tests | 320 passed | Includes company boundaries, delegated work, simulated mail, finance, stock and recovery drill |
| Frontend tests | 6 passed | Navigation, voucher calculations and dashboard summaries |
| TypeScript and Next.js | Passed | Production build using local dependencies |
| Chrome | 12 checkpoints passed | See scenarios below |
| Compose | Configuration parsed | Image builds and deployed services require separate verification |

## Browser evidence

The [browser suite](../frontend/tests/purchase.cjs) exercised separate roles and checked saved records. It verified finance approval and payment recording, invoice CSV import, an opening journal, historical settlements, stock movements, five report downloads, manual purchasing through closure, bank matching, rejected inspection and supplier credits, Arabic payment preview, Arabic order entry and the printed invoice total. A mobile-sized viewport was included. These checks ran on desktop Chrome.

## What changed in this review

- Fixed fixture imports that caused 16 lint failures. Added a test database guard and a disposable local runner.
- Separated worker scheduling from a single work cycle. Isolated company-scoped order history polling and moved translated example prompts out of the panel.
- Masked authenticator and recovery input fields. The tests now select actions inside the relevant dialog and follow the current action catalog.
- Added coverage for repeated quotation emails, changed message contents, mailbox failure and confirmed quote persistence using a simulated inbox.
- Separated the shared handbook from local evidence and expanded exclusions for environment files, backups and keys.

## Outstanding acceptance

The current build still needs live provider acceptance, independent finance and UAE tax review, wider Arabic and accessibility review, browser and device coverage, security assessment, realistic load testing and a restore rehearsal in the intended hosting environment. Verify mailbox monitoring and review in the browser separately. No external provider, remote CI run, production deployment or competitor parity is certified by this record.
