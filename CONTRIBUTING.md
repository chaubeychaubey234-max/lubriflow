# Contributor guide

Start with the [code map](handbook/ARCHITECTURE.md). Use a short branch for one behavior change. Preserve migrations and existing user data. Keep broad formatting changes separate from business logic.

## Native development

Use macOS or Linux, Python 3.13, uv, Node.js 22, npm and PostgreSQL with client and server binaries on PATH. Use an unprivileged local account. For the first installation run the commands below from the repository root.

```sh
uv sync --frozen --python 3.13
npm --prefix frontend ci
cp -n .env.example .env
chmod 600 .env
```

Create a dedicated empty local database with a role that owns it. Set `DATABASE_URL` to the SQLAlchemy URL for that database, using the `postgresql+psycopg` driver. Native startup reads this URL directly. Docker Compose constructs its own URL from `POSTGRES_PASSWORD`. Use one launch method at a time.

```sh
export PYTHONPATH="$PWD/backend"
uv run --frozen alembic upgrade head
uv run --frozen python -m lubriflow.cli
bash scripts/dev.sh
```

Skip the administrator command on subsequent starts. Open the exact origin configured in `APP_ORIGIN`. A mismatch between localhost and the numeric loopback address can reject writes. Keep both web and API ports free. The worker runs alongside the API.

## Checks before review

```sh
bash scripts/check.sh
```

The script runs Python lint, migrations, backend tests, frontend unit tests, TypeScript and a Next.js build. The PostgreSQL cluster uses a private temporary directory and a local socket. The runner starts with a restricted environment and runs outside the checkout so developer dotenv files are not loaded by the backend. Check for available disk space and local PostgreSQL tools before starting. Run the frontend build outside a running development checkout.

To investigate individual layers, use the following commands.

```sh
uv run --frozen ruff check backend scripts/check_database.py
uv run --frozen python scripts/check_database.py
node --test frontend/tests/*.test.mjs
npm --prefix frontend run typecheck
npm --prefix frontend run build
```

For direct pytest or browser runs use an isolated PostgreSQL database named `lubriflow_test`, environment `test`, localhost origin, disabled delivery, disabled mailbox polling and no provider credentials. The recovery test creates and drops its own restore database. Never grant that privilege to the deployed API for testing. The [CI workflow](.github/workflows/verify.yml) shows how to start the API and web build for [Chrome acceptance](scripts/browser_acceptance.py). Use Google Chrome with the pinned Playwright client.

## Change checklist

- Add an example of the desired behavior and a failure case. Use fictional names and documents.
- For accounting or inventory changes, assert persisted balances, partial quantities, precision, reversal and duplicate handling.
- For role changes, exercise both permitted access and rejection across companies. Keep authorization in server code.
- For a schema change, add an Alembic revision. Test from empty and from a representative prior schema. Rehearse restoring a backup before an upgrade.
- For agent work, test preview, cancellation, confirmation, changed data, retry and the resulting audit or job record.
- For browser changes, check keyboard access, narrow screens, English and Arabic. Use role-based selectors scoped to the relevant dialog.
- Record the command, result, limitations and rollback instructions in the change description. Update the handbook. Run `python3 scripts/source_index.py --check` after changing the file layout.
