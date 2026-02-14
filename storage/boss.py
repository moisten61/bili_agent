"""BOSS (S3-compatible storage) client for uploading documents and files."""

import os
from typing import Any, Optional

from boto3 import Session
from botocore.config import Config

s3_client: Optional[Any] = None
endpoint_url: str = ""
bucket: str = ""


def init():
    """Initialize the BOSS S3 client with configuration from environment variables."""
    global bucket, endpoint_url, s3_client

    # Load configuration from environment variables
    bucket = os.getenv("BOSS_BUCKET", "bitto")
    endpoint_url = os.getenv("BOSS_ENDPOINT", "https://uat-boss.bilibili.co")
    access_key = os.getenv("BOSS_ACCESS_KEY", "Qg1Uw4bzbeEWudXF")
    secret_key = os.getenv("BOSS_SECRET_KEY", "5Fe7SPDcXkMxQfvTXvjFx393AYbZfO23")
    region_name = os.getenv("BOSS_REGION_NAME", "uat")

    if not all([bucket, endpoint_url, access_key, secret_key]):
        raise ValueError(
            "Missing required BOSS configuration. Please set BOSS_BUCKET, "
            "BOSS_ENDPOINT, BOSS_ACCESS_KEY, and BOSS_SECRET_KEY environment variables."
        )

    s3_session = Session(
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        region_name=region_name,
    )

    s3_config = Config(s3={"addressing_style": "path"}, signature_version="s3v4")
    s3_client = s3_session.client("s3", endpoint_url=endpoint_url, config=s3_config)


def put_object(key: str, body: bytes):
    """
    Put an object into the bucket.

    Args:
        key: The object key (path) in the bucket
        body: The content to upload as bytes

    Reference:
        https://boto3.amazonaws.com/v1/documentation/api/latest/reference/services/s3/client/put_object.html
    """
    if s3_client is None:
        raise RuntimeError("BOSS S3 client not initialized. Call init() first.")

    s3_client.put_object(Bucket=bucket, Key=key, Body=body)


def create_multipart_upload(key: str) -> str:
    """
    Create a multipart upload and get the upload ID.

    Args:
        key: The object key (path) in the bucket

    Returns:
        Upload ID for the multipart upload

    Reference:
        https://boto3.amazonaws.com/v1/documentation/api/latest/reference/services/s3/client/create_multipart_upload.html
    """
    if s3_client is None:
        raise RuntimeError("BOSS S3 client not initialized. Call init() first.")

    response: dict = s3_client.create_multipart_upload(Bucket=bucket, Key=key)
    return response["UploadId"]


def generate_presigned_url(key: str, upload_id: str, part_number: int) -> str:
    """
    Generate a presigned URL for a part upload.

    Args:
        key: The object key (path) in the bucket
        upload_id: The multipart upload ID
        part_number: The part number for this upload

    Returns:
        Presigned URL for uploading the part

    Reference:
        https://boto3.amazonaws.com/v1/documentation/api/latest/reference/services/s3/client/generate_presigned_url.html
    """
    if s3_client is None:
        raise RuntimeError("BOSS S3 client not initialized. Call init() first.")

    return s3_client.generate_presigned_url(
        "upload_part",
        Params={
            "Bucket": bucket,
            "Key": key,
            "UploadId": upload_id,
            "PartNumber": part_number,
        },
        ExpiresIn=3600,  # 3600 seconds (1 hour)
    )


def complete_multipart_upload(key: str, upload_id: str, etags: dict[int, str]) -> None:
    """
    Complete a multipart upload.

    Args:
        key: The object key (path) in the bucket
        upload_id: The multipart upload ID
        etags: Dictionary mapping part numbers to their ETags

    Reference:
        https://boto3.amazonaws.com/v1/documentation/api/latest/reference/services/s3/client/complete_multipart_upload.html
    """
    if s3_client is None:
        raise RuntimeError("BOSS S3 client not initialized. Call init() first.")

    parts = []
    for part_number, etag in etags.items():
        parts.append({"PartNumber": part_number, "ETag": etag})

    s3_client.complete_multipart_upload(
        Bucket=bucket, Key=key, UploadId=upload_id, MultipartUpload={"Parts": parts}
    )


def abort_multipart_upload(key: str, upload_id: str) -> None:
    """
    Abort a multipart upload.

    Args:
        key: The object key (path) in the bucket
        upload_id: The multipart upload ID

    Reference:
        https://boto3.amazonaws.com/v1/documentation/api/latest/reference/services/s3/client/abort_multipart_upload.html
    """
    if s3_client is None:
        raise RuntimeError("BOSS S3 client not initialized. Call init() first.")

    s3_client.abort_multipart_upload(Bucket=bucket, Key=key, UploadId=upload_id)


def gen_resource_url(key: str) -> str:
    """
    Generate a resource URL for an object.

    Args:
        key: The object key (path) in the bucket

    Returns:
        Full URL to access the object
    """
    return f"{endpoint_url}/{bucket}/{key}"


init()
