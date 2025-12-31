"""
Authentication utilities and middleware
Provides JWT verification and user authentication
"""
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from app.utils.supabase import verify_user_token, get_user_by_id, get_supabase
from functools import lru_cache
from typing import Optional
import logging

logger = logging.getLogger(__name__)

# HTTP Bearer token scheme
security = HTTPBearer()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> dict:
    """
    Dependency to get current authenticated user

    Args:
        credentials: Bearer token from Authorization header

    Returns:
        User data dict

    Raises:
        HTTPException: If authentication fails
    """
    try:
        token = credentials.credentials

        # Verify token with Supabase
        auth_user = await verify_user_token(token)

        if not auth_user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authentication credentials",
                headers={"WWW-Authenticate": "Bearer"},
            )

        # Get full user data from users table
        user_data = await get_user_by_id(auth_user.id)

        return user_data

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Authentication error: {e}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )


async def get_current_agent(current_user: dict = Depends(get_current_user)) -> dict:
    """
    Dependency to ensure current user is an agent or admin

    Args:
        current_user: User data from get_current_user

    Returns:
        User data dict

    Raises:
        HTTPException: If user is not an agent or admin
    """
    if current_user.get('role') not in ['agent', 'admin']:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Agent or admin privileges required"
        )
    return current_user


async def get_current_admin(current_user: dict = Depends(get_current_user)) -> dict:
    """
    Dependency to ensure current user is an admin

    Args:
        current_user: User data from get_current_user

    Returns:
        User data dict

    Raises:
        HTTPException: If user is not an admin
    """
    if current_user.get('role') != 'admin':
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required"
        )
    return current_user


@lru_cache(maxsize=1000)
def get_client_id_cached(user_id: str) -> Optional[str]:
    """
    Get client ID for a user with LRU caching to reduce database queries.

    This function caches client ID lookups in memory to avoid repeated
    database queries for the same user. Cache size is limited to 1000 entries.

    Args:
        user_id: The user's ID

    Returns:
        Client ID if user is a client, None otherwise

    Note:
        Cache is cleared on application restart. For production with multiple
        workers, consider using Redis for shared caching.
    """
    try:
        supabase = get_supabase()
        response = supabase.table('clients')\
            .select('id')\
            .eq('user_id', user_id)\
            .single()\
            .execute()

        if response.data:
            logger.debug(f"Client ID lookup for user {user_id}: {response.data['id']}")
            return response.data['id']

        logger.debug(f"No client ID found for user {user_id}")
        return None

    except Exception as e:
        logger.error(f"Error looking up client ID for user {user_id}: {e}")
        return None


async def get_client_id_for_user(user_id: str) -> Optional[str]:
    """
    Async wrapper for get_client_id_cached.

    Args:
        user_id: The user's ID

    Returns:
        Client ID if user is a client, None otherwise
    """
    return get_client_id_cached(user_id)
