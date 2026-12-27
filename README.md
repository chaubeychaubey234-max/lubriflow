# LubriFlow

For the UAE development review, start with the [implementation tracker](IMPLEMENTATION_STATUS.md), [audit evidence](AUDIT_FINDINGS.md), [workflow walkthrough](BUSINESS_WORKFLOWS.md) and [local test instructions](TEST_RESULTS.md). Apply [migrations through 0022](DATABASE_MIGRATIONS.md) before running this revision. Use synthetic data until the [release gates](PRODUCTION_READINESS.md) are met.

LubriFlow connects purchasing, receiving, inventory and accounting for UAE trading and service companies. A buyer can prepare an order manually or review a proposed sequence of actions. The same business rules apply when the worker executes confirmed tasks.

**Release status** • Engineering review. Use synthetic data. Independent accounting, tax, security, recovery and business acceptance are still required before live use.

| I want to… | Start here |
| --- | --- |
| Configure purchasing access and run a saved workflow | [Team and agent guide](TEAM_OPERATIONS.md) |
| Check editable fields, roles and automation eligibility | [Edit permissions](EDIT_MATRIX.md) |
| Inspect the product one section at a time | [Walkthrough and expected results](handbook/REVIEW.md) |
| Trace a transaction through the code | [Architecture and module responsibilities](handbook/ARCHITECTURE.md) |
| Locate a particular file | [Source index](handbook/FILES.md) |
| Understand the checks and their limits | [Verification record](handbook/VERIFICATION.md) |
| Change the product or investigate a defect | [Contributor guide](CONTRIBUTING.md) |
| Configure access, integrations or recovery | [Operations and security](SECURITY.md) |

## Team operations

See [Team centre and supplier desk](TEAM_OPERATIONS.md) for the review workflow, permission boundaries and test commands.

## Start a local company

Install Docker with Compose v2. Run the following commands from this directory in a **new checkout**. Keep any existing environment file and database credentials when upgrading an existing installation.

1. Create a private local configuration. The template contains placeholders. Replace the PostgreSQL password with a unique URL-safe random value before starting. Compose builds its internal database URL from that password.

   ```sh
   cp -n .env.example .env
   chmod 600 .env
   openssl rand -hex 32
   ```

2. Put the generated value in `POSTGRES_PASSWORD` in `.env`. Leave delivery, mailbox monitoring and external model access off during review. Start the application and check the API through the web server.

   ```sh
   docker compose config --quiet
   docker compose up --build -d
   docker compose ps --all
   curl --fail http://localhost:3000/api/health
   ```

   The migration service should exit successfully. If startup is still in progress, inspect `docker compose logs --tail=60 migrate api web` before retrying.

3. For a new company, create the first administrator once. Each successful invocation creates a separate company.

   ```sh
   docker compose exec api uv run --no-sync python -m lubriflow.cli
   ```

4. Open [LubriFlow](http://localhost:3000) with that account. Choose trading or services during provisioning. New companies start in AED, Dubai time, manual mode and pending tax setup. Complete the company settings and create separate reviewer accounts before testing approvals.

Use `docker compose stop` to pause and `docker compose start` to resume. The database and documents use named volumes. Removing those volumes destroys the stored records.

## How it fits together

| Process | Main responsibility | Entry point |
| --- | --- | --- |
| Next.js and React | Workspace, forms, dashboards and plan review | [page.tsx](frontend/app/page.tsx) |
| FastAPI | Sessions, company access, validation and HTTP routing | [api.py](backend/lubriflow/api.py) |
| Domain services | Purchase rules, inventory movements and journal entries | [domain.py](backend/lubriflow/domain.py) |
| SQLAlchemy and PostgreSQL | Company records, transaction boundaries and history | [repository.py](backend/lubriflow/repository.py) |
| Worker and LangGraph | Delegated actions, scheduled routines and delivery | [worker.py](backend/lubriflow/worker.py) |

The [interactive API](http://localhost:3000/api/docs) and [OpenAPI schema](http://localhost:3000/api/openapi.json) are available when the services are running. Browsing a route does not grant permission to execute it.

## First automation review

Open **Assist me → Procurement agent** as a buyer. With an approved requisition, try “Create RFQs for PR-000001, then send those RFQs”. Substitute the actual reference. Inspect the selected supplier, items, quantities and messages before confirming. No eligible records, missing permissions or missing supplier consent can prevent execution. Confirm once and inspect delegated work after refresh.

The built-in interpreter supports a bounded set of instructions. External model suggestions are optional. An outbox entry records a queued message. Verify delivery separately. Approval, physical receipt, payment release and filing remain distinct business decisions.

## Development

Use Python 3.13, uv, Node.js 22 and PostgreSQL server and client tools on PATH. See [local development](CONTRIBUTING.md) for prerequisites and troubleshooting.

```sh
uv sync --frozen --python 3.13
npm --prefix frontend ci
bash scripts/check.sh
```

The checks use an isolated, short-lived PostgreSQL cluster. They do not require an existing company database. Browser acceptance is a separate check.

## Scope and sample data

The [release register](RELEASE_BACKLOG.md) records earlier measurements and outstanding work. The [legacy sample pack](sample_data/erp_sample_pack/README.md) is fictional India/INR migration material. Use the UAE fixtures in [browser acceptance](scripts/browser_acceptance.py) for the current launch scenario. Do not combine those two datasets.

## Author

[Ankush Chaubey](https://github.com/chaubeychaubey234-max)
