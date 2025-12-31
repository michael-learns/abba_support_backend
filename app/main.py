"""
ABBA Support Portal - FastAPI Backend
Main application entry point
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import logging

from app.config import settings
from app.routers import auth, messages, clients, conversations, upload, issues, faqs, health, jobs, metrics, cache  # , users  # Commented out - incomplete scaffolding
from app.routers import ai_v2 as ai  # Multi-agent AI with message persistence

# Configure logging
log_level = getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO)
logging.basicConfig(
    level=log_level,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="ABBA Support Portal API",
    description="AI-powered customer support platform API",
    version="1.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json"
)

# CORS middleware configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Monitoring middleware for performance tracking and scaling alerts
try:
    from app.middleware.monitoring import monitoring_middleware
    app.middleware("http")(monitoring_middleware)
    logger.info("Monitoring middleware enabled - scaling alerts will be logged")
except Exception as e:
    logger.warning(f"Monitoring middleware not available: {e}")

# Rate limiting middleware for AI endpoints (protects against overload)
# Note: This uses Redis (Upstash) - will gracefully degrade if Redis unavailable
try:
    from app.middleware.rate_limit import ai_rate_limiter
    # Rate limiting is applied via dependency injection in routes
    # ai_rate_limiter is available for use with Depends(rate_limit_dependency)
    logger.info("Rate limiting configured - AI endpoints protected (graceful degradation enabled)")
except Exception as e:
    logger.warning(f"Rate limiting not available: {e}")

# Include routers
app.include_router(auth.router, prefix="/api/auth", tags=["Authentication"])
app.include_router(messages.router, prefix="/api/messages", tags=["Messages"])
app.include_router(clients.router, prefix="/api/clients", tags=["Clients"])
app.include_router(conversations.router, prefix="/api/conversations", tags=["Conversations"])
app.include_router(issues.router, prefix="/api/issues", tags=["Issues"])
app.include_router(faqs.router, prefix="/api/faqs", tags=["FAQs"])
app.include_router(upload.router, prefix="/api/upload", tags=["File Upload"])
# app.include_router(users.router, prefix="/api/users", tags=["User Management"])  # Commented out - incomplete scaffolding
app.include_router(ai.router, prefix="/api/ai", tags=["AI Chat"])

# Health check router (includes /health, /health/ready, /health/live, /health/version)
app.include_router(health.router)

# Background job handlers (QStash webhooks)
app.include_router(jobs.router)

# Metrics and monitoring endpoints
app.include_router(metrics.router)

# Cache management endpoints
app.include_router(cache.router, prefix="/api/cache", tags=["Cache"])

@app.get("/")
async def root():
    """Root endpoint"""
    return JSONResponse(
        content={
            "message": "ABBA Support Portal API",
            "version": "1.0.0",
            "docs": "/api/docs"
        }
    )

# Startup event
@app.on_event("startup")
async def startup_event():
    # Configure structured logging
    try:
        from app.utils.logging import configure_logging
        configure_logging()
    except Exception as e:
        logger.warning(f"Failed to configure structured logging: {e}")

    logger.info("Starting ABBA Support Portal API")
    logger.info(f"Environment: {settings.ENVIRONMENT}")
    logger.info(f"CORS Origins: {settings.CORS_ORIGINS}")

    # Log scaling configuration
    if settings.OPENROUTER_API_KEY:
        logger.info("OpenRouter configured - tiered AI models available")
    if settings.UPSTASH_REDIS_URL:
        logger.info("Upstash Redis configured - caching + rate limiting enabled")
    if settings.UPSTASH_VECTOR_URL:
        logger.info("Upstash Vector configured - client KB vector search enabled")
    if settings.QSTASH_TOKEN:
        logger.info("QStash configured - background jobs enabled")

# Shutdown event
@app.on_event("shutdown")
async def shutdown_event():
    logger.info("Shutting down ABBA Support Portal API")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )
