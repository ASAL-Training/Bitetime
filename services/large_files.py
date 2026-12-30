"""
Upload links for large files (videos and PDFs).

The browser sends the file straight to a private S3 bucket (Amazon S3, MinIO, Supabase, ...),
so it never passes through Django. Small images don't need this: they use services/storage.py.
"""

import boto3
from botocore.config import Config
from django.conf import settings


class StorageNotConfigured(Exception):
    """The bucket name or the keys are missing in .env."""


def create_upload_link(key, *, content_type, size, expires_in):
    """
    A link that lets anyone who has it upload one file with PUT, until it expires.

    The type and the exact size are part of the signature, so the storage refuses
    a different kind of file or a bigger one. No network call is made here.
    """
    config = settings.LARGE_FILES_S3
    if not (config["bucket_name"] and config["access_key"] and config["secret_key"]):
        raise StorageNotConfigured

    client = boto3.client(
        "s3",
        aws_access_key_id=config["access_key"],
        aws_secret_access_key=config["secret_key"],
        region_name=config["region_name"] or "us-east-1",
        endpoint_url=config["endpoint_url"] or None,
        config=Config(
            signature_version="s3v4",
            s3={"addressing_style": config["addressing_style"] or "auto"},
        ),
    )
    return client.generate_presigned_url(
        "put_object",
        Params={
            "Bucket": config["bucket_name"],
            "Key": key,
            "ContentType": content_type,
            "ContentLength": size,
        },
        ExpiresIn=int(expires_in.total_seconds()),
    )
