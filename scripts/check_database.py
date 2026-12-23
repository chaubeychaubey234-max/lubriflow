"""Run migrations and tests in a disposable, socket-only PostgreSQL cluster."""

import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]


def main():
    for tool in ("initdb", "pg_ctl", "createdb", "pg_dump", "pg_restore"):
        if not shutil.which(tool):
            raise SystemExit(f"Add PostgreSQL server and client binaries to PATH. Missing {tool}.")
    # Short socket paths work on macOS too. The parent directory is private to this user.
    with TemporaryDirectory(prefix="lf-test-", dir="/tmp") as directory:
        data = Path(directory) / "data"
        env = {key: os.environ[key] for key in ("PATH", "HOME", "LANG") if key in os.environ}
        env.update(
            PGHOST=directory,
            PGUSER="review",
            PGPORT="55482",
            DATABASE_URL=f"postgresql+psycopg://review@/lubriflow_test?host={directory}&port=55482",
            ENVIRONMENT="test",
            APP_ORIGIN="http://localhost:3000",
            PYTHONPATH=str(ROOT / "backend"),
            DOCUMENT_ROOT=f"{directory}/documents",
            MESSAGING_LIVE="false",
            QUOTE_MAIL_MONITOR="false",
        )

        def run(*command):
            subprocess.run(command, cwd=directory, env=env, check=True)

        run("initdb", "-D", data, "-U", "review", "--auth-local=trust", "--auth-host=reject")
        run(
            "pg_ctl",
            "-D",
            data,
            "-l",
            f"{directory}/postgres.log",
            "-o",
            f"-h '' -k {directory} -p 55482",
            "start",
        )
        try:
            run("createdb", "lubriflow_test")
            # Keep dotenv discovery outside the developer checkout.
            (Path(directory) / "backend").symlink_to(ROOT / "backend", target_is_directory=True)
            if "--upgrade-check" in sys.argv:
                import psycopg

                run("createdb", "existing_test")
                old_env = dict(
                    env, DATABASE_URL=env["DATABASE_URL"].replace("lubriflow_test", "existing_test")
                )

                def upgrade(version):
                    subprocess.run(
                        [sys.executable, "-m", "alembic", "-c", ROOT / "alembic.ini", "upgrade", version],
                        cwd=directory,
                        env=old_env,
                        check=True,
                    )

                upgrade("0018")
                url = old_env["DATABASE_URL"].replace("+psycopg", "")
                with psycopg.connect(url) as connection:
                    connection.execute("""INSERT INTO tenants(id,name,revision,settings,series,next_run)
                    VALUES ('upgrade-test','Sample',17,'{"language":"ar"}','{}',now())""")
                upgrade("0019")
                with psycopg.connect(url) as connection:
                    connection.execute("""INSERT INTO users(id,tenant_id,email,name,password_hash,role,active)
                        VALUES ('reviewer','upgrade-test','user@example.invalid','Reviewer','inactive','admin',false)""")
                    connection.execute("""INSERT INTO review_events(id,tenant_id,user_id,reference,action,note,created_at)
                        VALUES ('notice','upgrade-test','reviewer','sample','ack','',now())""")
                upgrade("head")
                with psycopg.connect(url) as connection:
                    row = connection.execute(
                        "SELECT revision,settings FROM tenants WHERE id='upgrade-test'"
                    ).fetchone()
                    if row != (17, {"language": "ar"}):
                        raise RuntimeError("Existing tenant changed during migration")
                    if connection.execute(
                        "SELECT action,assignee_id FROM review_events WHERE id='notice'"
                    ).fetchone() != ("ack", None):
                        raise RuntimeError("Existing review event changed during migration")
                print("PASS existing tenant preserved across upgrade", flush=True)
            run(sys.executable, "-m", "alembic", "-c", ROOT / "alembic.ini", "upgrade", "head")
            if "--browser" in sys.argv:
                from review_browser import browser

                browser(directory, env)
                return
            run(sys.executable, "-m", "pytest", ROOT / "backend/tests", "-q", "--tb=short", "-ra")
        finally:
            run("pg_ctl", "-D", data, "-m", "fast", "stop")


if __name__ == "__main__":
    main()
