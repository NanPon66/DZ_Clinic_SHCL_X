import logging
from typing import Any

import aioboto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from adapters.file_storage.base import FileStorageAdapter
from core.config import settings
from core.exceptions import ExternalServiceException, NotFoundException

logger = logging.getLogger("clinic_api.storage")


def _is_not_found_client_error(exc: ClientError, *codes: str) -> bool:
    error = exc.response.get("Error", {})
    code = str(error.get("Code", ""))
    status = exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
    return status == 404 or code in codes


class S3StorageAdapter(FileStorageAdapter):
    def __init__(
        self,
        endpoint_url: str | None = None,
        access_key: str | None = None,
        secret_key: str | None = None,
        bucket: str | None = None,
        region: str | None = None,
    ) -> None:
        self.endpoint_url = endpoint_url or settings.S3_URL
        self.access_key = access_key or settings.S3_ACCESS_KEY
        self.secret_key = secret_key or settings.S3_SECRET_KEY
        self.bucket = bucket or settings.S3_BUCKET
        self.region = region or settings.S3_REGION
        self._session = aioboto3.Session()
        self._config = Config(
            s3={"addressing_style": "path"},
            connect_timeout=3,
            read_timeout=5,
            retries={"max_attempts": 2},
        )

    def _client(self) -> Any:
        return self._session.client(
            "s3",
            endpoint_url=self.endpoint_url,
            aws_access_key_id=self.access_key,
            aws_secret_access_key=self.secret_key,
            region_name=self.region,
            config=self._config,
        )

    async def ensure_bucket(self) -> None:
        try:
            async with self._client() as client:
                try:
                    await client.head_bucket(Bucket=self.bucket)
                    return
                except ClientError as exc:
                    if not _is_not_found_client_error(exc, "404", "NoSuchBucket", "NotFound"):
                        raise ExternalServiceException(
                            f"Ошибка проверки бакета S3: {exc}"
                        ) from exc

                create_kwargs: dict[str, Any] = {"Bucket": self.bucket}
                if self.region and self.region != "us-east-1":
                    create_kwargs["CreateBucketConfiguration"] = {
                        "LocationConstraint": self.region
                    }
                await client.create_bucket(**create_kwargs)
        except (ClientError, BotoCoreError) as exc:
            raise ExternalServiceException(f"Ошибка инициализации бакета S3: {exc}") from exc

    async def upload_file(self, key: str, data: bytes, content_type: str) -> str:
        try:
            async with self._client() as client:
                await client.put_object(
                    Bucket=self.bucket,
                    Key=key,
                    Body=data,
                    ContentType=content_type,
                )
        except (ClientError, BotoCoreError) as exc:
            raise ExternalServiceException(f"Не удалось загрузить файл в S3: {exc}") from exc
        return key

    async def download_file(self, key: str) -> bytes:
        try:
            async with self._client() as client:
                response = await client.get_object(Bucket=self.bucket, Key=key)
                return await response["Body"].read()
        except ClientError as exc:
            if _is_not_found_client_error(exc, "404", "NoSuchKey", "NotFound"):
                raise NotFoundException(f"Файл '{key}' не найден в хранилище") from exc
            raise ExternalServiceException(f"Не удалось скачать файл из S3: {exc}") from exc
        except BotoCoreError as exc:
            raise ExternalServiceException(f"Не удалось скачать файл из S3: {exc}") from exc

    async def delete_file(self, key: str) -> None:
        try:
            async with self._client() as client:
                await client.delete_object(Bucket=self.bucket, Key=key)
        except (ClientError, BotoCoreError) as exc:
            logger.warning("s3_delete_failed bucket=%s key=%s error=%s", self.bucket, key, exc)
            raise ExternalServiceException(f"Не удалось удалить файл из S3: {exc}") from exc
