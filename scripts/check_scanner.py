"""Exercise the upload gate in an isolated container with a harmless local test signature.

Run with Docker's --network none and a disposable tmpfs at /var/lib/clamav.
Never mount a real signature store for this test.
"""

import asyncio
from pathlib import Path
from types import SimpleNamespace

from fastapi import HTTPException
from lubriflow.file_review import inspect_file


async def main():
    directory = Path("/var/lib/clamav")
    if any(directory.iterdir()):
        raise RuntimeError("Use an empty disposable signature directory.")
    marker = b"LubriFlow scanner acceptance fixture"
    with (directory / "review.ndb").open("x") as signature:
        signature.write(f"LubriFlow.Test:0:*:{marker.hex()}\n")
    cfg = SimpleNamespace(environment="production", scan_uploads=True)
    result = await inspect_file(b"Plain synthetic invoice for review", cfg)
    if result != "ClamAV passed":
        raise RuntimeError("Clean fixture failed.")
    try:
        await inspect_file(marker, cfg)
    except HTTPException as error:
        if error.status_code != 400:
            raise
    else:
        raise RuntimeError("The marked fixture was accepted.")
    print("PASS scanner accepts the clean fixture and rejects the marked fixture")


if __name__ == "__main__":
    asyncio.run(main())
