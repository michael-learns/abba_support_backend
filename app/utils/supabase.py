"""
Supabase client configuration and utilities
Provides authenticated Supabase client for backend operations

Connection Pooling Strategy:
- Transaction pooling (default): For API calls, high concurrency, short-lived queries
- Session pooling: For migrations, long-running operations, DDL statements
"""
from supabase import create_client, Client
from app.config import settings
import logging

logger = logging.getLogger(__name__)


class SupabaseClient:
    """Connection-pooled Supabase client wrapper for high concurrency"""

    _pooled_client: Client = None  # Transaction pooling (for API calls)
    _session_client: Client = None  # Session pooling (for migrations/admin)

    @classmethod
    def get_client(cls, pooling_mode: str = "transaction") -> Client:
        """
        Get or create Supabase client instance with appropriate pooling mode.

        Args:
            pooling_mode: "transaction" (default, for API calls) or "session" (for migrations)

        Returns:
            Supabase client instance

        Pooling Modes:
        - transaction: Uses PgBouncer transaction pooling. Connections are released
                      after each transaction. Ideal for API calls and high concurrency.
                      Supports 1000+ concurrent connections.
        - session: Uses direct connection or session pooling. Connections persist
                   for the entire session. Required for migrations, DDL, and long
                   running operations.

        Environment Variables:
        - SUPABASE_POOLER_URL: Connection string for transaction pooling (recommended)
        - SUPABASE_DIRECT_URL: Direct connection string for session pooling
        - SUPABASE_URL: Fallback if pooler URLs not configured
        """
        if pooling_mode == "transaction":
            if cls._pooled_client is None:
                try:
                    # Use pooler URL for high-concurrency API calls
                    url = settings.SUPABASE_POOLER_URL or settings.SUPABASE_URL
                    cls._pooled_client = create_client(
                        supabase_url=url,
                        supabase_key=settings.SUPABASE_SERVICE_KEY
                    )
                    mode_info = "pooled" if settings.SUPABASE_POOLER_URL else "direct"
                    logger.info(f"Supabase transaction client initialized ({mode_info} mode)")
                except Exception as e:
                    logger.error(f"Failed to initialize Supabase transaction client: {e}")
                    raise

            return cls._pooled_client

        elif pooling_mode == "session":
            if cls._session_client is None:
                try:
                    # Use direct URL for long-running operations
                    url = settings.SUPABASE_DIRECT_URL or settings.SUPABASE_URL
                    cls._session_client = create_client(
                        supabase_url=url,
                        supabase_key=settings.SUPABASE_SERVICE_KEY
                    )
                    mode_info = "direct" if settings.SUPABASE_DIRECT_URL else "fallback"
                    logger.info(f"Supabase session client initialized ({mode_info} mode)")
                except Exception as e:
                    logger.error(f"Failed to initialize Supabase session client: {e}")
                    raise

            return cls._session_client

        else:
            raise ValueError(f"Invalid pooling_mode: {pooling_mode}. Use 'transaction' or 'session'")


# Global Supabase client instance
def get_supabase(pooling_mode: str = "transaction") -> Client:
    """
    Dependency function to get Supabase client with pooling support.

    Args:
        pooling_mode: "transaction" (default) for API calls, "session" for migrations

    Returns:
        Supabase client instance
    """
    return SupabaseClient.get_client(pooling_mode=pooling_mode)


# Compatibility alias for legacy imports
def get_supabase_client() -> Client:
    """Compatibility alias for get_supabase()"""
    return get_supabase()


# Utility functions
async def verify_user_token(token: str) -> dict:
    """
    Verify JWT token from Supabase Auth

    Args:
        token: JWT token from Authorization header

    Returns:
        User data from token

    Raises:
        Exception if token is invalid
    """
    supabase = get_supabase()
    try:
        # Verify token with Supabase
        response = supabase.auth.get_user(token)
        return response.user
    except Exception as e:
        logger.error(f"Token verification failed: {e}")
        raise


async def get_user_by_id(user_id: str) -> dict:
    """
    Get user data by auth_user_id from users table

    Args:
        user_id: UUID of auth user (from auth.users)

    Returns:
        User data dict
    """
    supabase = get_supabase()
    try:
        response = supabase.table('users').select('*').eq('auth_user_id', user_id).single().execute()
        logger.info(f"User query response for {user_id}: {response.data}")
        if not response.data:
            logger.warning(f"No user found in users table for auth_user_id: {user_id}")
            return {}

        # Add 'id' field aliased from 'auth_user_id' for backward compatibility
        # if the table doesn't have a separate 'id' column
        user_data = dict(response.data)
        if 'id' not in user_data and 'auth_user_id' in user_data:
            user_data['id'] = user_data['auth_user_id']
            logger.info(f"Added 'id' field from 'auth_user_id': {user_data['id']}")

        return user_data
    except Exception as e:
        logger.error(f"Error fetching user by ID {user_id}: {e}")
        return {}


async def get_user_organization(user_id: str) -> dict:
    """
    Get organization data for a user

    Args:
        user_id: UUID of auth user (from auth.users)

    Returns:
        Organization data dict
    """
    supabase = get_supabase()
    response = supabase.table('users').select('organization_id, organizations(*)').eq('auth_user_id', user_id).single().execute()
    return response.data.get('organizations') if response.data else None
