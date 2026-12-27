"""Run the local production build against a temporary company and synthetic roles."""

import os
import subprocess
import sys
import urllib.request
import time
import shutil
from pathlib import Path

root = Path(__file__).resolve().parents[1]
web = root / (
    "frontend/.edit-build/standalone"
    if os.getenv("EDIT_REVIEW") == "1"
    else "frontend/.scope-build/standalone"
    if os.getenv("SCOPE_REVIEW") == "1"
    else "frontend/.ops-build/standalone"
    if "--ops" in sys.argv
    else "frontend/.team-build/standalone"
    if "--team" in sys.argv
    else "frontend/.next/standalone"
)


def browser(directory, env):
    alternate = "--alternate" in sys.argv
    web_port, api_port = ("3321", "58323") if alternate else ("3317", "58321")
    if "--team" in sys.argv:
        web_port, api_port = "3324", "58326"
    if os.getenv("SCOPE_REVIEW") == "1":
        web_port, api_port = "3327", "58329"
    if os.getenv("EDIT_REVIEW") == "1":
        web_port, api_port = "3331", "58331"
    origin = "http://127.0.0.1:" + web_port
    env.update(
        APP_ORIGIN=origin,
        PYTHONPATH=str(root / "backend") + ":" + str(root / "backend/tests"),
        HOSTNAME="127.0.0.1",
        PORT=web_port,
    )
    shutil.copytree(web.parent / "static", web / web.parent.name / "static", dirs_exist_ok=True)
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
        if "--ops" in sys.argv:
            extra = subprocess.check_output(
                [sys.executable, root / "scripts/preview_company.py"], cwd=directory, env=env, text=True
            ).strip()
            subprocess.run(
                ["node", root / "frontend/tests/workflows.cjs", str(Path(directory) / extra)],
                env=env,
                cwd=directory,
                check=True,
            )
        if "--team" in sys.argv or "--with-team" in sys.argv or "--ops" in sys.argv:
            subprocess.run(
                ["node", root / "frontend/tests/team.cjs", str(Path(directory) / path)],
                env=env,
                cwd=directory,
                check=True,
            )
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
