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
            run(sys.executable, "-m", "alembic", "-c", ROOT / "alembic.ini", "upgrade", "head")
            run(sys.executable, "-m", "pytest", ROOT / "backend/tests", "-q", "--tb=short", "-ra")
        finally:
            run("pg_ctl", "-D", data, "-m", "fast", "stop")


if __name__ == "__main__":
    main()
