"""Where uploaded files are kept.

For now that's a folder on disk (a Docker volume shared by the API and the
worker). In production it can be S3. Code only talks to the Storage interface,
so swapping one for the other doesn't touch anything else.
"""

import asyncio
from pathlib import Path
from typing import Protocol

from app.config import get_settings


class Storage(Protocol):
    async def save(self, key: str, data: bytes) -> None: ...
    async def read(self, key: str) -> bytes: ...
    async def delete(self, key: str) -> None: ...


class LocalStorage:
    def __init__(self, root: str) -> None:
        self.root = Path(root).resolve()

    def _path(self, key: str) -> Path:
        path = (self.root / key).resolve()
        # A key like "../../etc/passwd" must never escape the uploads folder.
        if not path.is_relative_to(self.root):
            raise ValueError(f"Storage key escapes the storage root: {key!r}")
        return path

    async def save(self, key: str, data: bytes) -> None:
        path = self._path(key)

        def write() -> None:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)

        # File I/O blocks, so run it in a thread and keep the event loop free.
        await asyncio.to_thread(write)

    async def read(self, key: str) -> bytes:
        return await asyncio.to_thread(self._path(key).read_bytes)

    async def delete(self, key: str) -> None:
        await asyncio.to_thread(self._path(key).unlink, missing_ok=True)


def get_storage() -> Storage:
    return LocalStorage(get_settings().upload_dir)
