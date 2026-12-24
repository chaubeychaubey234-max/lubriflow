"""Stream attachments into a local ClamAV process, without user-controlled paths."""

import asyncio
from fastapi import HTTPException


async def inspect_file(data, config):
    if not config.scan_uploads and config.environment != "production":
        return "Development only"
    try:
        child = await asyncio.create_subprocess_exec(
            "clamscan",
            "--no-summary",
            "--stdout",
            "-",
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
        )
        try:
            await asyncio.wait_for(child.communicate(data), timeout=30)
        finally:
            if child.returncode is None:
                child.kill()
                await child.wait()
    except (OSError, asyncio.TimeoutError) as exc:
        raise HTTPException(503, "File scanner unavailable. No file was saved.") from exc
    if child.returncode == 1:
        raise HTTPException(400, "File rejected by the scanner.")
    if child.returncode != 0:
        raise HTTPException(503, "File scan incomplete. No file was saved.")
    return "ClamAV passed"
