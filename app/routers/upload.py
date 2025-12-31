"""
File upload routes
Handles file uploads to Cloudflare R2 storage
"""
from fastapi import APIRouter, HTTPException, status, Depends, UploadFile, File
from app.utils.r2 import upload_file, validate_file_type, validate_file_size
from app.utils.auth import get_current_user
import logging
from typing import List

logger = logging.getLogger(__name__)

router = APIRouter()


# Allowed file types for uploads
ALLOWED_TYPES = [
    'image/',      # All image types (image/png, image/jpeg, etc.)
    'video/',      # All video types (video/mp4, video/webm, etc.)
    'application/pdf',
    'application/msword',
    'application/vnd.openxmlformats-officedocument.wordprocessingml.document',  # .docx
    'text/'        # Text files
]

# Max file size: 50MB
MAX_FILE_SIZE_MB = 50


@router.post("", status_code=status.HTTP_201_CREATED)
async def upload_single_file(
    file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user)
):
    """
    Upload a single file to R2 storage

    Args:
        file: File to upload (multipart/form-data)
        current_user: Authenticated user from JWT token

    Returns:
        dict with file information:
        - url: Public URL of the uploaded file
        - key: Object key in R2
        - size: File size in bytes
        - filename: Original filename
        - content_type: MIME type

    Raises:
        HTTPException: If file validation fails or upload fails

    Notes:
        - Maximum file size: 50MB
        - Allowed types: images, videos, PDFs, documents, text files
    """
    try:
        # Validate file type
        try:
            validate_file_type(file.filename, ALLOWED_TYPES)
        except ValueError as e:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(e)
            )

        # Read file content
        file_content = await file.read()

        # Validate file size
        try:
            validate_file_size(len(file_content), MAX_FILE_SIZE_MB)
        except ValueError as e:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(e)
            )

        # Reset file pointer
        await file.seek(0)

        # Prepare metadata
        metadata = {
            'uploaded_by': current_user['id'],
            'organization_id': current_user.get('organization_id', ''),
            'original_filename': file.filename
        }

        # Upload to R2
        upload_result = await upload_file(
            file_content=file.file,
            filename=file.filename,
            content_type=file.content_type,
            metadata=metadata
        )

        logger.info(f"File uploaded: {upload_result['key']} by user {current_user['id']}")

        return {
            'success': True,
            'url': upload_result['url'],
            'key': upload_result['key'],
            'size': upload_result['size'],
            'filename': file.filename,
            'content_type': upload_result['content_type']
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Upload error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to upload file: {str(e)}"
        )


@router.post("/multiple", status_code=status.HTTP_201_CREATED)
async def upload_multiple_files(
    files: List[UploadFile] = File(...),
    current_user: dict = Depends(get_current_user)
):
    """
    Upload multiple files to R2 storage

    Args:
        files: List of files to upload (multipart/form-data)
        current_user: Authenticated user from JWT token

    Returns:
        dict with:
        - uploaded: List of successfully uploaded file information
        - failed: List of failed uploads with error messages
        - total: Total number of files processed
        - success_count: Number of successful uploads

    Notes:
        - Maximum file size per file: 50MB
        - Maximum 10 files per request
        - Allowed types: images, videos, PDFs, documents, text files
    """
    if len(files) > 10:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Maximum 10 files allowed per request"
        )

    uploaded = []
    failed = []

    for file in files:
        try:
            # Validate file type
            validate_file_type(file.filename, ALLOWED_TYPES)

            # Read file content
            file_content = await file.read()

            # Validate file size
            validate_file_size(len(file_content), MAX_FILE_SIZE_MB)

            # Reset file pointer
            await file.seek(0)

            # Prepare metadata
            metadata = {
                'uploaded_by': current_user['id'],
                'organization_id': current_user.get('organization_id', ''),
                'original_filename': file.filename
            }

            # Upload to R2
            upload_result = await upload_file(
                file_content=file.file,
                filename=file.filename,
                content_type=file.content_type,
                metadata=metadata
            )

            uploaded.append({
                'url': upload_result['url'],
                'key': upload_result['key'],
                'size': upload_result['size'],
                'filename': file.filename,
                'content_type': upload_result['content_type']
            })

            logger.info(f"File uploaded: {upload_result['key']} by user {current_user['id']}")

        except Exception as e:
            failed.append({
                'filename': file.filename,
                'error': str(e)
            })
            logger.error(f"Failed to upload {file.filename}: {e}")

    return {
        'success': len(failed) == 0,
        'uploaded': uploaded,
        'failed': failed,
        'total': len(files),
        'success_count': len(uploaded)
    }
