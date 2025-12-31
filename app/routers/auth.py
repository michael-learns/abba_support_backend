"""
Authentication routes
Handles user signup, login, logout, and token management
"""
from fastapi import APIRouter, HTTPException, status, Depends
from app.models.schemas import (
    SignupRequest,
    LoginRequest,
    AuthResponse,
    UserResponse,
    ErrorResponse
)
from app.utils.supabase import get_supabase
from app.utils.auth import get_current_user
import logging

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/complete-signup")
async def complete_signup(request: dict):
    """
    Complete user signup by creating organization and user profile

    Called after Supabase Auth signup from the frontend.
    Creates organization and links user profile to auth.users.
    """
    supabase = get_supabase()

    try:
        user_id = request.get('user_id')
        email = request.get('email')
        full_name = request.get('full_name')
        organization_name = request.get('organization_name')
        role = request.get('role', 'agent')

        if not user_id or not email:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Missing required fields"
            )

        organization_id = None

        # Create organization if provided
        if organization_name:
            org_slug = organization_name.lower().replace(' ', '-')
            org_response = supabase.table('organizations').insert({
                'name': organization_name,
                'slug': org_slug,
                'settings': {}
            }).execute()

            if org_response.data:
                organization_id = org_response.data[0]['id']

        # Create user record in users table (linked to auth.users)
        user_data = {
            'auth_user_id': user_id,  # FK to auth.users
            'email': email,
            'full_name': full_name,
            'role': role,
            'organization_id': organization_id,
            'metadata': {}
        }

        user_response = supabase.table('users').insert(user_data).execute()

        if not user_response.data:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to create user profile"
            )

        return {"success": True, "user": user_response.data[0]}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Complete signup error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to complete signup: {str(e)}"
        )


@router.post("/login", response_model=AuthResponse)
async def login(request: LoginRequest):
    """
    Authenticate user and return access token

    Validates credentials with Supabase Auth and returns JWT token.
    """
    supabase = get_supabase()

    try:
        # Authenticate with Supabase
        auth_response = supabase.auth.sign_in_with_password({
            "email": request.email,
            "password": request.password
        })

        if not auth_response.user or not auth_response.session:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password"
            )

        # Get user data from users table
        user_response = supabase.table('users').select('*').eq('auth_user_id', auth_response.user.id).single().execute()

        if not user_response.data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User profile not found"
            )

        return AuthResponse(
            access_token=auth_response.session.access_token,
            token_type="bearer",
            user=UserResponse(**user_response.data)
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Login error: {e}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication failed"
        )


@router.post("/logout")
async def logout(current_user: dict = Depends(get_current_user)):
    """
    Logout current user

    Invalidates the current session token.
    """
    supabase = get_supabase()

    try:
        supabase.auth.sign_out()
        return {"message": "Successfully logged out"}

    except Exception as e:
        logger.error(f"Logout error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Logout failed"
        )


@router.get("/me", response_model=UserResponse)
async def get_current_user_profile(current_user: dict = Depends(get_current_user)):
    """
    Get current authenticated user profile

    Returns the user data for the authenticated user.
    """
    return UserResponse(**current_user)


@router.post("/refresh")
async def refresh_token():
    """
    Refresh access token

    Uses refresh token to get a new access token.
    Note: Frontend should handle refresh token storage and submission.
    """
    supabase = get_supabase()

    try:
        # Supabase SDK handles refresh automatically
        session = supabase.auth.get_session()

        if not session:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="No active session"
            )

        return {
            "access_token": session.access_token,
            "token_type": "bearer"
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Token refresh error: {e}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token refresh failed"
        )
