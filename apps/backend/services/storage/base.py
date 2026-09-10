"""Abstract base class for evidence object storage."""
from abc import ABC, abstractmethod
from typing import BinaryIO, Tuple, Optional, AsyncIterator


class ObjectStorage(ABC):
    """Abstract interface for IBVAP evidence storage."""

    @abstractmethod
    async def put_object(
        self,
        object_name: str,
        data: bytes,
        content_type: str = "application/octet-stream"
    ) -> Tuple[str, int, str]:
        """Store an object. Returns (path/key, bytes_size, checksum_sha256)."""
        pass

    @abstractmethod
    async def get_object(self, object_name: str) -> bytes:
        """Retrieve an entire object."""
        pass

    @abstractmethod
    async def get_object_stream(
        self,
        object_name: str,
        start_byte: Optional[int] = None,
        end_byte: Optional[int] = None,
        chunk_size: int = 64 * 1024
    ) -> Tuple[AsyncIterator[bytes], int, int, str]:
        """Stream object with Range support. Returns (stream_generator, total_size, content_length, content_type)."""
        pass

    @abstractmethod
    async def check_health(self) -> str:
        """Check storage service health ('ok', 'degraded', 'down')."""
        pass
