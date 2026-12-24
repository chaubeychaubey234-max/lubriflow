"""Post-commit invalidation only. A clock check covers other API processes and workers."""

import asyncio
import threading
from collections import defaultdict
from fastapi import Depends
from fastapi.responses import StreamingResponse
from sqlalchemy import event
from .auth import staff
from .db import Session, database
from .models import TeamEntry, Tenant

_channels = defaultdict(set)
_lock = threading.Lock()


@event.listens_for(Session, "before_flush")
def remember(session, *_):
    changed = session.info.setdefault("changed_companies", set())
    for row in session.new | session.dirty:
        if isinstance(row, Tenant):
            changed.add(row.id)
        if isinstance(row, TeamEntry) and row.kind == "meta":
            changed.add(row.tenant_id)


@event.listens_for(Session, "after_rollback")
def forget(session):
    session.info.pop("changed_companies", None)


@event.listens_for(Session, "after_commit")
def publish(session):
    if session.in_nested_transaction():
        return
    for company in session.info.pop("changed_companies", ()):
        with _lock:
            subscribers = tuple(_channels.get(company, ()))
        for loop, signal in subscribers:
            try:
                loop.call_soon_threadsafe(signal.set)
            except RuntimeError:
                pass


async def updates(u=Depends(staff), db=Depends(database)):
    company = u.tenant_id
    # Release the authentication transaction before waiting for events.
    db.close()

    async def stream():
        loop = asyncio.get_running_loop()
        signal = asyncio.Event()
        pair = (loop, signal)
        with _lock:
            _channels[company].add(pair)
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
            with _lock:
                _channels[company].discard(pair)
                if not _channels[company]:
                    del _channels[company]

    return StreamingResponse(stream(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"})
