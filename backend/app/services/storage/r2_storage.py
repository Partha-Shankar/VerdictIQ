"""
Cloudflare R2 Object Storage Service (S3-compatible API).
Manages file uploads, presigned GET URLs, and object deletion.
"""

from __future__ import annotations

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.core.config import settings
from app.core.logging import get_logger
from app.services.storage.exceptions import StorageNotFoundError, StorageUploadError

logger = get_logger(__name__)


class StorageService:
    """Production Cloudflare R2 S3 Object Storage Service."""

    def __init__(
        self,
        account_id: str | None = None,
        access_key_id: str | None = None,
        secret_access_key: str | None = None,
        bucket_name: str | None = None,
    ) -> None:
        self.account_id = account_id or settings.r2_account_id
        self.access_key_id = access_key_id or settings.r2_access_key_id
        self.secret_access_key = secret_access_key or settings.r2_secret_access_key
        self.bucket_name = bucket_name or settings.r2_bucket_name

        self.endpoint_url = f"https://{self.account_id}.r2.cloudflarestorage.com"

        self._s3_client: object | None = None

    def _get_client(self) -> object:
        """Initialize or return cached boto3 S3 client for Cloudflare R2."""
        if self._s3_client is None:
            config = Config(
                signature_version="s3v4",
                retries={"max_attempts": 3, "mode": "standard"},
            )
            self._s3_client = boto3.client(
                "s3",
                endpoint_url=self.endpoint_url,
                aws_access_key_id=self.access_key_id,
                aws_secret_access_key=self.secret_access_key,
                config=config,
            )
        return self._s3_client

    def upload_file(
        self,
        file_bytes: bytes,
        key: str,
        content_type: str = "application/pdf",
    ) -> str:
        """
        Upload raw file bytes to Cloudflare R2 bucket.
        Returns the object key upon success.
        """
        client: object = self._get_client()
        logger.info("Uploading file to R2", bucket=self.bucket_name, key=key, size=len(file_bytes))

        try:
            client.put_object(  # type: ignore[attr-defined]
                Bucket=self.bucket_name,
                Key=key,
                Body=file_bytes,
                ContentType=content_type,
            )
            logger.info("Cloudflare R2 upload successful", bucket=self.bucket_name, key=key)
            return key

        except (ClientError, BotoCoreError) as exc:
            logger.error("R2 upload failed", bucket=self.bucket_name, key=key, error=str(exc))
            msg = f"Failed to upload object '{key}' to Cloudflare R2: {exc!s}"
            raise StorageUploadError(msg, raw_error=exc) from exc

    def generate_presigned_url(self, key: str, expiration_seconds: int = 3600) -> str:
        """
        Generate temporary presigned GET URL for viewing document in browser.
        """
        client: object = self._get_client()
        try:
            url: str = client.generate_presigned_url(  # type: ignore[attr-defined]
                "get_object",
                Params={"Bucket": self.bucket_name, "Key": key},
                ExpiresIn=expiration_seconds,
            )
            return url

        except (ClientError, BotoCoreError) as exc:
            logger.error("Failed to generate presigned URL", key=key, error=str(exc))
            msg = f"Failed to generate presigned URL for key '{key}': {exc!s}"
            raise StorageUploadError(msg, raw_error=exc) from exc

    def delete_file(self, key: str) -> bool:
        """Delete an object from Cloudflare R2 bucket."""
        client: object = self._get_client()
        try:
            client.delete_object(Bucket=self.bucket_name, Key=key)  # type: ignore[attr-defined]
            logger.info("Deleted object from Cloudflare R2", key=key)
            return True

        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") == "404":
                msg = f"Object key '{key}' not found in bucket '{self.bucket_name}'"
                raise StorageNotFoundError(msg, raw_error=exc) from exc
            logger.error("Failed to delete object from R2", key=key, error=str(exc))
            msg = f"Failed to delete object '{key}': {exc!s}"
            raise StorageUploadError(msg, raw_error=exc) from exc

    def health_check(self) -> bool:
        """Check Cloudflare R2 bucket accessibility using HeadBucket."""
        try:
            client: object = self._get_client()
            client.head_bucket(Bucket=self.bucket_name)  # type: ignore[attr-defined]
            return True
        except Exception as exc:
            logger.warning("R2 health check failed", bucket=self.bucket_name, error=str(exc))
            return False
