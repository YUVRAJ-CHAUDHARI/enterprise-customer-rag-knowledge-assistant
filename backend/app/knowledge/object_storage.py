from __future__ import annotations

import os
from urllib.parse import quote, urlparse

import boto3


class ObjectStorage:
    """Private S3-compatible object storage with server-side encryption."""

    def __init__(self, bucket: str | None = None):
        self.bucket = bucket or os.getenv("S3_BUCKET")
        if not self.bucket:
            raise RuntimeError("S3_BUCKET is required for durable original-file storage")
        self.client = boto3.client(
            "s3",
            endpoint_url=os.getenv("S3_ENDPOINT_URL") or None,
            region_name=os.getenv("AWS_REGION", "us-east-1"),
            aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID") or None,
            aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY") or None,
        )
        self.kms_key_id = os.getenv("S3_KMS_KEY_ID")

    def put(self, tenant_id: str, document_id: str, version_id: str,
            filename: str, content: bytes) -> str:
        safe_name = quote(filename.replace("/", "_").replace(chr(92), "_"), safe="._-")
        key = f"tenants/{tenant_id}/documents/{document_id}/versions/{version_id}/{safe_name}"
        encryption = (
            {"ServerSideEncryption": "aws:kms", "SSEKMSKeyId": self.kms_key_id}
            if self.kms_key_id else {"ServerSideEncryption": "AES256"}
        )
        self.client.put_object(Bucket=self.bucket, Key=key, Body=content, **encryption)
        return f"s3://{self.bucket}/{key}"

    def get(self, uri: str) -> bytes:
        bucket, key = self._parse(uri)
        return self.client.get_object(Bucket=bucket, Key=key)["Body"].read()

    def delete(self, uri: str) -> None:
        bucket, key = self._parse(uri)
        self.client.delete_object(Bucket=bucket, Key=key)

    @staticmethod
    def _parse(uri: str) -> tuple[str, str]:
        parsed = urlparse(uri)
        if parsed.scheme != "s3" or not parsed.netloc or not parsed.path:
            raise ValueError("Invalid S3 object URI")
        return parsed.netloc, parsed.path.lstrip("/")
