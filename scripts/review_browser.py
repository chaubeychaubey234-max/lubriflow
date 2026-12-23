"""Run the local production build against a temporary company and synthetic roles."""

import subprocess
import sys
import urllib.request
import time
import shutil
from pathlib import Path

root = Path(__file__).resolve().parents[1]
web = root / "frontend/.next/standalone"


def browser(directory, env):
    alternate = "--alternate" in sys.argv
    web_port, api_port = ("3321", "58323") if alternate else ("3317", "58321")
    origin = "http://127.0.0.1:" + web_port
    env.update(
        APP_ORIGIN=origin,
        PYTHONPATH=str(root / "backend") + ":" + str(root / "backend/tests"),
        HOSTNAME="127.0.0.1",
        PORT=web_port,
    )
    shutil.copytree(root / "frontend/.next/static", web / ".next/static", dirs_exist_ok=True)
    processes = []
    try:
        for cmd, url in [
            (
                [
                    sys.executable,
                    "-m",
                    "uvicorn",
                    "lubriflow.api:app",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    api_port,
                ],
                f"http://127.0.0.1:{api_port}/api/health",
            ),
            (["node", str(web / "server.js")], origin + "/api/health"),
        ]:
            p = subprocess.Popen(cmd, env=env, cwd=directory)
            processes.append(p)
            for _ in range(80):
                if p.poll() is not None:
                    raise RuntimeError("service exited")
                try:
                    urllib.request.urlopen(url, timeout=2).close()
                    time.sleep(0.5)
                    assert p.poll() is None
                    break
                except OSError:
                    time.sleep(0.2)
            else:
                raise RuntimeError("startup failed")
        Path(directory, "var").mkdir(exist_ok=True)
        path = subprocess.check_output(
            [sys.executable, root / "scripts/preview_company.py"], cwd=directory, env=env, text=True
        ).strip()
        subprocess.run(
            ["node", root / "frontend/tests/roles.cjs", str(Path(directory) / path)],
            env=env,
            cwd=directory,
            check=True,
        )
        subprocess.run(
            [sys.executable, root / "scripts/browser_acceptance.py"], cwd=directory, env=env, check=True
        )
    finally:
        for p in processes:
            p.terminate()
        for p in processes:
            p.wait()
