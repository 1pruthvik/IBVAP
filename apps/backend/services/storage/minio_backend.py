"""MinIO object storage backend with seamless local fallback."""
import io
import hashlib
from typing import Tuple, Optional, AsyncIterator, Any

try:
    from minio import Minio
    from minio.error import S3Error
    HAS_MINIO = True
except ImportError:
    HAS_MINIO = False
    Minio = None
    S3Error = None

from apps.backend.services.storage.base import ObjectStorage
from apps.backend.services.storage.local_backend import LocalStorage
from apps.backend.core.config import settings
from apps.backend.services.metrics import metrics_collector
from apps.backend.core.logging import get_logger

logger = get_logger(__name__)


class MinIOStorage(ObjectStorage):
    """MinIO Object Storage with transparent fallback to local disk."""

    def __init__(self):
        self.endpoint = settings.MINIO_ENDPOINT
        self.access_key = settings.MINIO_ACCESS_KEY
        self.secret_key = settings.MINIO_SECRET_KEY
        self.bucket = settings.MINIO_BUCKET
        self.secure = settings.MINIO_SECURE
        self.local_fallback = LocalStorage()
        self._client: Optional[Any] = None

    def _get_client(self):
        if not HAS_MINIO:
            return None
        if self._client is None:
            self._client = Minio(
                endpoint=self.endpoint,
                access_key=self.access_key,
                secret_key=self.secret_key,
                secure=self.secure,
            )
            # Ensure bucket exists
            try:
                if not self._client.bucket_exists(self.bucket):
                    self._client.make_bucket(self.bucket)
            except Exception as e:
                logger.warning("minio_bucket_check_failed", error=str(e))
        return self._client

    async def put_object(
        self,
        object_name: str,
        data: bytes,
        content_type: str = "application/octet-stream"
    ) -> Tuple[str, int, str]:
        sha256_hash = hashlib.sha256(data).hexdigest()
        bytes_size = len(data)

        if not HAS_MINIO:
            return await self.local_fallback.put_object(object_name, data, content_type)

        try:
            client = self._get_client()
            if client is None:
                return await self.local_fallback.put_object(object_name, data, content_type)
            data_stream = io.BytesIO(data)
            client.put_object(
                bucket_name=self.bucket,
                object_name=object_name,
                data=data_stream,
                length=bytes_size,
                content_type=content_type,
            )
            storage_path = f"minio://{self.bucket}/{object_name}"
            logger.info("stored_minio_evidence", path=storage_path, size_bytes=bytes_size)
            return storage_path, bytes_size, sha256_hash
        except Exception as e:
            metrics_collector.minio_failures += 1
            logger.error("minio_put_failed_switching_to_local", error=str(e), object=object_name)
            # Fallback to local storage
            return await self.local_fallback.put_object(object_name, data, content_type)

    async def get_object(self, object_name: str) -> bytes:
        if not HAS_MINIO:
            return await self.local_fallback.get_object(object_name)
        try:
            client = self._get_client()
            if client is None:
                return await self.local_fallback.get_object(object_name)
            response = client.get_object(self.bucket, object_name)
            try:
                return response.read()
            finally:
                response.close()
                response.release_conn()
        except Exception as e:
            metrics_collector.minio_failures += 1
            logger.warning("minio_get_failed_trying_local", error=str(e), object=object_name)
            return await self.local_fallback.get_object(object_name)

    async def get_object_stream(
        self,
        object_name: str,
        start_byte: Optional[int] = None,
        end_byte: Optional[int] = None,
        chunk_size: int = 64 * 1024
    ) -> Tuple[AsyncIterator[bytes], int, int, str]:
        if not HAS_MINIO:
            return await self.local_fallback.get_object_stream(object_name, start_byte, end_byte, chunk_size)
        try:
            client = self._get_client()
            if client is None:
                return await self.local_fallback.get_object_stream(object_name, start_byte, end_byte, chunk_size)
            stat = client.stat_object(self.bucket, object_name)
            total_size = stat.size
            content_type = stat.content_type or "application/octet-stream"

            offset = start_byte if start_byte is not None else 0
            length = (end_byte - start_byte + 1) if (start_byte is not None and end_byte is not None) else (total_size - offset)
            length = max(0, min(length, total_size - offset))

            response = client.get_object(self.bucket, object_name, offset=offset, length=length)

            async def stream_generator():
                try:
                    while True:
                        chunk = response.read(chunk_size)
                        if not chunk:
                            break
                        yield chunk
                finally:
                    response.close()
                    response.release_conn()

            return stream_generator(), total_size, length, content_type
        except Exception as e:
            metrics_collector.minio_failures += 1
            logger.warning("minio_stream_failed_trying_local", error=str(e), object=object_name)
            return await self.local_fallback.get_object_stream(object_name, start_byte, end_byte, chunk_size)

    async def check_health(self) -> str:
        if not HAS_MINIO:
            return await self.local_fallback.check_health()
        try:
            client = self._get_client()
            if client is None:
                return await self.local_fallback.check_health()
            client.bucket_exists(self.bucket)
            return "ok"
        except Exception as e:
            logger.warning("minio_health_check_failed", error=str(e))
            return "degraded"
