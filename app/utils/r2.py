"""
Cloudflare R2 file storage utilities
Provides file upload, download, and management for R2 (S3-compatible storage)
"""
import boto3
from botocore.exceptions import ClientError
from app.config import settings
import logging
from typing import Optional, BinaryIO
from uuid import uuid4
import mimetypes
from datetime import datetime

logger = logging.getLogger(__name__)


class R2Client:
    """Singleton R2/S3 client wrapper for Cloudflare R2"""

    _instance = None
    _s3_client = None

    @classmethod
    def get_client(cls):
        """Get or create R2 S3 client instance"""
        if cls._instance is None:
            try:
                cls._s3_client = boto3.client(
                    's3',
                    endpoint_url=settings.R2_ENDPOINT_URL,
                    aws_access_key_id=settings.R2_ACCESS_KEY_ID,
                    aws_secret_access_key=settings.R2_SECRET_ACCESS_KEY,
                    region_name='auto'  # R2 uses 'auto' for region
                )
                cls._instance = cls()
                logger.info("R2 client initialized successfully")
            except Exception as e:
                logger.error(f"Failed to initialize R2 client: {e}")
                raise

        return cls._instance


def get_r2_client() -> R2Client:
    """Dependency function to get R2 client"""
    return R2Client.get_client()


def generate_unique_filename(original_filename: str) -> str:
    """
    Generate a unique filename with timestamp and UUID

    Args:
        original_filename: Original file name

    Returns:
        Unique filename with format: YYYY-MM-DD/{uuid}_{original_name}
    """
    timestamp = datetime.utcnow().strftime('%Y-%m-%d')
    unique_id = str(uuid4())[:8]
    return f"{timestamp}/{unique_id}_{original_filename}"


async def upload_file(
    file_content: BinaryIO,
    filename: str,
    content_type: Optional[str] = None,
    metadata: Optional[dict] = None
) -> dict:
    """
    Upload a file to R2 storage

    Args:
        file_content: File binary content
        filename: Original filename
        content_type: MIME type of the file (auto-detected if not provided)
        metadata: Optional metadata to attach to the file

    Returns:
        dict with upload information including:
        - url: Public URL of the uploaded file
        - key: Object key in R2
        - size: File size in bytes

    Raises:
        Exception: If upload fails
    """
    try:
        client = R2Client.get_client()
        s3 = client._s3_client

        # Generate unique filename
        object_key = generate_unique_filename(filename)

        # Auto-detect content type if not provided
        if not content_type:
            content_type, _ = mimetypes.guess_type(filename)
            if not content_type:
                content_type = 'application/octet-stream'

        # Prepare upload parameters
        upload_params = {
            'Bucket': settings.R2_BUCKET_NAME,
            'Key': object_key,
            'Body': file_content,
            'ContentType': content_type,
        }

        # Add metadata if provided
        if metadata:
            upload_params['Metadata'] = metadata

        # Upload to R2
        s3.put_object(**upload_params)

        # Get file size
        file_content.seek(0, 2)  # Seek to end
        file_size = file_content.tell()
        file_content.seek(0)  # Reset to beginning

        # Construct public URL (if bucket has public access)
        # For private buckets, you'll need to use presigned URLs
        public_url = f"{settings.R2_ENDPOINT_URL}/{settings.R2_BUCKET_NAME}/{object_key}"

        logger.info(f"File uploaded successfully: {object_key}")

        return {
            'url': public_url,
            'key': object_key,
            'size': file_size,
            'content_type': content_type
        }

    except ClientError as e:
        logger.error(f"R2 upload error: {e}")
        raise Exception(f"Failed to upload file: {str(e)}")
    except Exception as e:
        logger.error(f"Upload error: {e}")
        raise


async def get_presigned_url(
    object_key: str,
    expiration: int = 3600
) -> str:
    """
    Generate a presigned URL for private file access

    Args:
        object_key: Object key in R2
        expiration: URL expiration time in seconds (default 1 hour)

    Returns:
        Presigned URL string

    Raises:
        Exception: If URL generation fails
    """
    try:
        client = R2Client.get_client()
        s3 = client._s3_client

        url = s3.generate_presigned_url(
            'get_object',
            Params={
                'Bucket': settings.R2_BUCKET_NAME,
                'Key': object_key
            },
            ExpiresIn=expiration
        )

        logger.info(f"Presigned URL generated for: {object_key}")
        return url

    except ClientError as e:
        logger.error(f"Failed to generate presigned URL: {e}")
        raise Exception(f"Failed to generate download URL: {str(e)}")


async def delete_file(object_key: str) -> bool:
    """
    Delete a file from R2 storage

    Args:
        object_key: Object key in R2

    Returns:
        True if successful

    Raises:
        Exception: If deletion fails
    """
    try:
        client = R2Client.get_client()
        s3 = client._s3_client

        s3.delete_object(
            Bucket=settings.R2_BUCKET_NAME,
            Key=object_key
        )

        logger.info(f"File deleted successfully: {object_key}")
        return True

    except ClientError as e:
        logger.error(f"Failed to delete file: {e}")
        raise Exception(f"Failed to delete file: {str(e)}")


async def list_files(prefix: str = "", max_keys: int = 100) -> list:
    """
    List files in R2 storage with optional prefix filter

    Args:
        prefix: Filter files by prefix (folder path)
        max_keys: Maximum number of files to return

    Returns:
        List of file objects with metadata

    Raises:
        Exception: If listing fails
    """
    try:
        client = R2Client.get_client()
        s3 = client._s3_client

        response = s3.list_objects_v2(
            Bucket=settings.R2_BUCKET_NAME,
            Prefix=prefix,
            MaxKeys=max_keys
        )

        files = []
        if 'Contents' in response:
            for obj in response['Contents']:
                files.append({
                    'key': obj['Key'],
                    'size': obj['Size'],
                    'last_modified': obj['LastModified'].isoformat(),
                    'url': f"{settings.R2_ENDPOINT_URL}/{settings.R2_BUCKET_NAME}/{obj['Key']}"
                })

        logger.info(f"Listed {len(files)} files with prefix: {prefix}")
        return files

    except ClientError as e:
        logger.error(f"Failed to list files: {e}")
        raise Exception(f"Failed to list files: {str(e)}")


def validate_file_type(filename: str, allowed_types: list) -> bool:
    """
    Validate file type against allowed MIME types

    Args:
        filename: File name to check
        allowed_types: List of allowed MIME type prefixes (e.g., ['image/', 'video/'])

    Returns:
        True if file type is allowed

    Raises:
        ValueError: If file type is not allowed
    """
    content_type, _ = mimetypes.guess_type(filename)

    if not content_type:
        raise ValueError("Could not determine file type")

    for allowed_type in allowed_types:
        if content_type.startswith(allowed_type):
            return True

    raise ValueError(f"File type '{content_type}' is not allowed")


def validate_file_size(file_size: int, max_size_mb: int = 50) -> bool:
    """
    Validate file size

    Args:
        file_size: File size in bytes
        max_size_mb: Maximum allowed size in megabytes

    Returns:
        True if file size is valid

    Raises:
        ValueError: If file size exceeds limit
    """
    max_bytes = max_size_mb * 1024 * 1024

    if file_size > max_bytes:
        raise ValueError(f"File size exceeds maximum allowed size of {max_size_mb}MB")

    return True
