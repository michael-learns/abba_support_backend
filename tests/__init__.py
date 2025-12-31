"""
ABBA Support Portal Backend - Unit Tests Package

This package contains comprehensive unit tests for the Upstash integrations:
- Redis cache wrapper and service
- Upstash Vector wrapper and Client KB service
- Background jobs (QStash) router
- Cache management router

All tests use mocked external services to ensure:
- Fast execution
- No external dependencies required
- Consistent results
- Safe to run in CI/CD

Run tests with:
    pytest                      # Run all tests
    pytest tests/test_redis.py  # Run specific test file
    pytest -v                   # Verbose output
    pytest -k "test_cache"      # Run tests matching pattern
    pytest -m unit              # Run only unit tests
"""
