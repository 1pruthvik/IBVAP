"""Local filesystem evidence storage implementation with HTTP Range streaming."""
import os
import hashlib
import mimetypes
import asyncio
from typing import Tuple, Optional, AsyncIterator

try:
    import aiofiles
    HAS_AIOFILES = True
except ImportError:
    HAS_AIOFILES = False

from apps.backend.services.storage.base import ObjectStorage
from apps.backend.core.config import settings
from apps.backend.core.exceptions import StorageException, NotFoundException
from apps.backend.core.logging import get_logger

logger = get_logger(__name__)


class LocalStorage(ObjectStorage):
    """Local disk evidence storage engine."""

    def __init__(self, base_path: Optional[str] = None):
        self.base_path = base_path or settings.LOCAL_STORAGE_PATH
        os.makedirs(self.base_path, exist_ok=True)

    def _resolve_path(self, object_name: str) -> str:
        # Sanitize and prevent path traversal
        clean_name = os.path.normpath(object_name).lstrip(r"\/.")
        full_path = os.path.abspath(os.path.join(self.base_path, clean_name))
        base_abs = os.path.abspath(self.base_path)
        if not full_path.startswith(base_abs):
            raise StorageException("Access denied: Invalid object path traversal attempted.")
        return full_path

    async def put_object(
        self,
        object_name: str,
        data: bytes,
        content_type: str = "application/octet-stream"
    ) -> Tuple[str, int, str]:
        file_path = self._resolve_path(object_name)
        os.makedirs(os.path.dirname(file_path), exist_ok=True)

        sha256_hash = hashlib.sha256(data).hexdigest()
        bytes_size = len(data)

        if HAS_AIOFILES:
            async with aiofiles.open(file_path, "wb") as f:
                await f.write(data)
        else:
            def _sync_write():
                with open(file_path, "wb") as f:
                    f.write(data)
            await asyncio.to_thread(_sync_write)

        logger.info("stored_local_evidence", path=file_path, size_bytes=bytes_size, sha256=sha256_hash)
        return file_path, bytes_size, sha256_hash

    async def get_object(self, object_name: str) -> bytes:
        file_path = self._resolve_path(object_name)
        if not os.path.exists(file_path):
            raise NotFoundException(f"Evidence file {object_name} not found on local disk.")
        if HAS_AIOFILES:
            async with aiofiles.open(file_path, "rb") as f:
                return await f.read()
        else:
            def _sync_read():
                with open(file_path, "rb") as f:
                    return f.read()
            return await asyncio.to_thread(_sync_read)

    async def get_object_stream(
        self,
        object_name: str,
        start_byte: Optional[int] = None,
        end_byte: Optional[int] = None,
        chunk_size: int = 64 * 1024
    ) -> Tuple[AsyncIterator[bytes], int, int, str]:
        file_path = self._resolve_path(object_name)
        if not os.path.exists(file_path):
            raise NotFoundException(f"Evidence file {object_name} not found.")

        total_size = os.path.getsize(file_path)
        content_type, _ = mimetypes.guess_type(file_path)
        content_type = content_type or "application/octet-stream"

        start = start_byte if start_byte is not None else 0
        end = end_byte if end_byte is not None else total_size - 1
        start = max(0, start)
        end = min(total_size - 1, end)
        content_length = (end - start) + 1 if total_size > 0 else 0

        async def stream_generator():
            if HAS_AIOFILES:
                async with aiofiles.open(file_path, "rb") as f:
                    await f.seek(start)
                    bytes_left = content_length
                    while bytes_left > 0:
                        read_len = min(chunk_size, bytes_left)
                        chunk = await f.read(read_len)
                        if not chunk:
                            break
                        bytes_left -= len(chunk)
                        yield chunk
            else:
                with open(file_path, "rb") as f:
                    f.seek(start)
                    bytes_left = content_length
                    while bytes_left > 0:
                        read_len = min(chunk_size, bytes_left)
                        chunk = f.read(read_len)
                        if not chunk:
                            break
                        bytes_left -= len(chunk)
                        yield chunk

        return stream_generator(), total_size, content_length, content_type

    async def check_health(self) -> str:
        try:
            test_file = os.path.join(self.base_path, ".health_check")
            with open(test_file, "w") as f:
                f.write("ok")
            if os.path.exists(test_file):
                os.remove(test_file)
            return "ok"
        except Exception as e:
            logger.warning("local_storage_health_failed", error=str(e))
            return "down"
