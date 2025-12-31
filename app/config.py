"""
Configuration settings for ABBA Support Portal API
Uses pydantic-settings for environment variable management
"""
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import List, Optional


class Settings(BaseSettings):
    """Application settings loaded from environment variables"""

    # Environment
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    LOG_LEVEL: str = "INFO"

    # API Settings
    API_V1_PREFIX: str = "/api"
    PROJECT_NAME: str = "ABBA Support Portal"

    # URLs
    FRONTEND_URL: str = "http://localhost:5173"
    BACKEND_URL: str = "http://localhost:8000"  # Required for QStash callbacks

    # CORS Settings
    CORS_ORIGINS: List[str] = [
        "http://localhost:5173",  # Vite dev server
        "http://localhost:3000",  # Alternative frontend port
        "https://your-app.vercel.app"  # Production frontend (update this)
    ]

    # Supabase Configuration
    SUPABASE_URL: str
    SUPABASE_SERVICE_KEY: str  # Service role key for backend
    SUPABASE_ANON_KEY: str  # Public anon key for frontend

    # Supabase Connection Pooling (for 50-100+ concurrent connections)
    # Transaction pooling: For API calls, high concurrency (supports 1000+ connections)
    # Format: postgresql://[project-ref].pooler.supabase.com:6543/postgres
    SUPABASE_POOLER_URL: Optional[str] = None

    # Session pooling: For migrations, DDL, long-running operations
    # Format: postgresql://[project-ref].supabase.co:5432/postgres
    SUPABASE_DIRECT_URL: Optional[str] = None

    # Anthropic API
    ANTHROPIC_API_KEY: str
    ANTHROPIC_MODEL: str = "claude-sonnet-4-5-20250929"

    # Google Gemini API (for orchestrator)
    GOOGLE_API_KEY: str
    GEMINI_MODEL: str = "gemini-2.0-flash-exp"

    # OpenAI API (for embeddings - legacy)
    OPENAI_API_KEY: str
    OPENAI_EMBEDDING_MODEL: str = "text-embedding-3-small"

    # ============================================
    # OpenRouter Configuration (Phase 3)
    # Unified access to all LLM providers
    # ============================================
    OPENROUTER_API_KEY: Optional[str] = None
    USE_OPENROUTER: bool = False  # Toggle to enable OpenRouter

    # Model identifiers (OpenRouter format)
    # Optimized for maximum cost savings (80-85% reduction)
    MODEL_SIMPLE: str = "google/gemini-3-flash-preview"  # Tier 1: Simple queries ($0.075/$0.30 per 1M) - Cheapest
    MODEL_CLASSIFIER: str = "openai/gpt-4o-mini"  # Tier 2: Intent classification ($0.15/$0.60 per 1M) - Best JSON
    MODEL_REASONING: str = "google/gemini-3-flash-preview"  # Tier 3: Complex reasoning ($0.075/$0.30 per 1M) - Fast & cheap
    MODEL_TOOLS: str = "anthropic/claude-sonnet-4"  # Tier 4: Complex with tools ($3/$15 per 1M) - Best reliability

    # ============================================
    # Upstash Platform Configuration (Phase 2-4)
    # ============================================

    # Upstash Redis (caching, rate limiting)
    UPSTASH_REDIS_URL: Optional[str] = None
    UPSTASH_REDIS_TOKEN: Optional[str] = None
    CACHE_ENABLED: bool = True  # Toggle to disable caching

    # Upstash Vector (Client KB - optional)
    UPSTASH_VECTOR_URL: Optional[str] = None
    UPSTASH_VECTOR_TOKEN: Optional[str] = None

    # Upstash QStash (background jobs)
    QSTASH_TOKEN: Optional[str] = None
    QSTASH_CURRENT_SIGNING_KEY: Optional[str] = None
    QSTASH_NEXT_SIGNING_KEY: Optional[str] = None

    # Provider selection (for migration-ready architecture)
    VECTOR_PROVIDER: str = "upstash"  # Options: upstash, pinecone, qdrant
    JOB_PROVIDER: str = "qstash"  # Options: qstash, inngest, sync

    # ============================================
    # Cloudflare R2 Configuration
    # ============================================
    R2_ACCOUNT_ID: str
    R2_ACCESS_KEY_ID: str
    R2_SECRET_ACCESS_KEY: str
    R2_BUCKET_NAME: str
    R2_ENDPOINT_URL: str = ""  # Will be constructed from account_id

    # JWT Settings
    JWT_SECRET_KEY: str = "your-secret-key-change-in-production"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRATION_MINUTES: int = 60 * 24 * 7  # 1 week

    # Database
    DATABASE_URL: str = ""  # Optional: for direct PostgreSQL access

    # Rate Limiting
    RATE_LIMIT_REQUESTS_PER_MINUTE: int = 30  # Per-user limit for AI endpoints

    # Model configuration
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore"
    )

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # Construct R2 endpoint URL if not provided
        if not self.R2_ENDPOINT_URL and self.R2_ACCOUNT_ID:
            self.R2_ENDPOINT_URL = f"https://{self.R2_ACCOUNT_ID}.r2.cloudflarestorage.com"


# Create global settings instance
settings = Settings()
