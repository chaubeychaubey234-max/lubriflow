"""Post-commit invalidation only. A clock check covers other API processes and workers."""

import asyncio
import logging
from contextlib import asynccontextmanager, suppress
import psycopg
from collections import defaultdict
from fastapi import Depends
from fastapi.responses import StreamingResponse
from .config import settings
from .auth import staff
from .db import database

_channels = defaultdict(set)


async def relay():
    """One listener per API process. The browser still polls after a disconnect."""
    url = settings().database_url.replace("postgresql+psycopg://", "postgresql://", 1)
    while True:
        try:
            async with await psycopg.AsyncConnection.connect(
                url, autocommit=True, connect_timeout=5
            ) as connection:
                await connection.execute("LISTEN lf_refresh")
                async for event in connection.notifies():
                    for signal in tuple(_channels.get(event.payload, ())):
                        signal.set()
        except (psycopg.Error, OSError):
            logging.getLogger(__name__).warning(
                "Workspace listener reconnecting. Timed refresh remains available."
            )
            await asyncio.sleep(5)


@asynccontextmanager
async def lifespan(app):
    listener = asyncio.create_task(relay())
    try:
        yield
    finally:
        listener.cancel()
        with suppress(asyncio.CancelledError):
            await listener


async def updates(u=Depends(staff), db=Depends(database)):
    company = u.tenant_id
    # Release the authentication transaction before waiting for events.
    db.close()

    async def stream():
        loop = asyncio.get_running_loop()
        signal = asyncio.Event()
        _channels[company].add(signal)
        try:
            yield b": ready\n\n"
            deadline = loop.time() + 25
            while loop.time() < deadline:
                try:
                    await asyncio.wait_for(signal.wait(), deadline - loop.time())
                except asyncio.TimeoutError:
                    break
                signal.clear()
                yield b"data: refresh\n\n"
        finally:
            _channels[company].discard(signal)
            if not _channels[company]:
                del _channels[company]

    return StreamingResponse(stream(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"})
