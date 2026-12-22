"""Mixed reads and writes across isolated local companies, with distinct sessions."""

import asyncio
from contextlib import AsyncExitStack
import json
import os
from pathlib import Path
from time import perf_counter
from uuid import uuid4
import httpx
from performance_check import seed, test_settings, settings


async def main():
    base, count = test_settings()
    companies = int(os.getenv("PERF_COMPANIES", "5"))
    if not 2 <= companies <= 20:
        raise SystemExit("Use 2 to 20 synthetic companies.")
    measurements = {"fresh": [], "repeat": [], "write": []}
    async with AsyncExitStack() as stack:
        sessions = []
        for _ in range(companies):
            marker = str(uuid4())
            client = await stack.enter_async_context(
                httpx.AsyncClient(
                    base_url=base,
                    timeout=90,
                    trust_env=False,
                    headers={"Origin": settings().app_origin, "X-Lubriflow-Request": "1"},
                )
            )
            (await client.post("/api/auth/login", json=seed(count, marker))).raise_for_status()
            sessions.append((client, marker))

        async def step(client, marker, kind, revision=None):
            start = perf_counter()
            if kind == "write":
                response = await client.post(
                    "/api/workspace",
                    json=dict(
                        action="supplier",
                        data={"name": marker + "-" + str(revision)},
                        revision=revision,
                        requestId=str(uuid4()),
                    ),
                )
            else:
                response = await client.get("/api/workspace")
            measurements[kind].append((perf_counter() - start) * 1000)
            response.raise_for_status()
            return response

        await asyncio.gather(*(c.get("/api/workspace") for c, _ in sessions))
        for _ in range(4):
            revisions = [None] * companies
            for kind in ("repeat", "repeat", "write", "fresh"):
                responses = await asyncio.gather(
                    *(step(c, m, kind, rev) for (c, m), rev in zip(sessions, revisions, strict=True))
                )
                for i, response in enumerate(responses):
                    data = response.json()
                    marker = sessions[i][1]
                    suppliers = data["state"]["suppliers"]
                    if not suppliers or any(not s["name"].startswith(marker) for s in suppliers):
                        raise RuntimeError("Company mismatch")
                    if revisions[i] is not None and data["revision"] != revisions[i] + int(kind == "write"):
                        raise RuntimeError("Revision mismatch")
                    revisions[i] = data["revision"]
        for client, _ in sessions:
            (await client.post("/api/auth/logout", json={})).raise_for_status()
    result = dict(
        companies=companies,
        itemsPerCompany=count,
        sessionsPerCompany=1,
        scope="Local concurrent waves per operation, including HTTP transfer, excluding client JSON decoding",
    )
    for key, values in measurements.items():
        result[key] = dict(
            requests=len(values), p95_ms=round(sorted(values)[(95 * len(values) - 1) // 100], 2)
        )
    report = json.dumps(result, indent=2)
    Path(f"docs/company-load-{companies}-{count}.json").write_text(report + "\n")
    print(report)


if __name__ == "__main__":
    asyncio.run(main())
