import logging

from app.core.config import settings
from app.core.crypto import decrypt_bytes, encrypt_bytes
from app.core.errors import StorageError
from app.storage.base import StorageService

logger = logging.getLogger(__name__)


class S3StorageService(StorageService):
    """AWS S3 storage implementation for cloud production deployment."""

    def __init__(self) -> None:
        self.bucket = settings.AWS_S3_BUCKET_NAME
        self.region = settings.AWS_REGION
        self._client = None

        if not self.bucket:
            logger.warning("AWS_S3_BUCKET_NAME is not configured.")

    def _get_client(self):
        if self._client is None:
            try:
                import boto3

                self._client = boto3.client(
                    "s3",
                    region_name=self.region,
                    aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
                    aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
                    endpoint_url=settings.AWS_S3_ENDPOINT_URL,
                )
            except ImportError as err:
                raise StorageError(
                    "boto3 is required for S3StorageService. Install with: pip install boto3"
                ) from err
        return self._client

    async def save_file(
        self,
        file_path: str,
        data: bytes,
        content_type: str | None = None,
    ) -> str:
        try:
            client = self._get_client()
            extra_args: dict[str, str] = {"ServerSideEncryption": "AES256"}
            if content_type:
                extra_args["ContentType"] = content_type

            encrypted = encrypt_bytes(data)
            client.put_object(
                Bucket=self.bucket,
                Key=file_path.lstrip("/"),
                Body=encrypted,
                **extra_args,
            )
            return f"s3://{self.bucket}/{file_path.lstrip('/')}"
        except Exception as exc:
            raise StorageError("Failed to upload artifact to S3.") from exc

    async def get_file(self, file_path: str) -> bytes:
        try:
            client = self._get_client()
            response = client.get_object(
                Bucket=self.bucket,
                Key=file_path.lstrip("/"),
            )
            raw = response["Body"].read()
            return decrypt_bytes(raw)
        except Exception as exc:
            raise StorageError("Failed to fetch artifact from S3.") from exc

    async def delete_file(self, file_path: str) -> bool:
        try:
            client = self._get_client()
            client.delete_object(
                Bucket=self.bucket,
                Key=file_path.lstrip("/"),
            )
            return True
        except Exception as exc:
            raise StorageError("Failed to delete artifact from S3.") from exc

    async def file_exists(self, file_path: str) -> bool:
        try:
            client = self._get_client()
            client.head_object(
                Bucket=self.bucket,
                Key=file_path.lstrip("/"),
            )
            return True
        except Exception:
            return False

    async def get_url(self, file_path: str, expires_in: int = 3600) -> str:
        try:
            client = self._get_client()
            url = client.generate_presigned_url(
                "get_object",
                Params={"Bucket": self.bucket, "Key": file_path.lstrip("/")},
                ExpiresIn=expires_in,
            )
            return str(url)
        except Exception as exc:
            raise StorageError(f"Failed to generate presigned URL: {exc}") from exc
