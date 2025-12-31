"""
Monitoring middleware for tracking performance metrics
Helps you know when to scale Railway replicas
"""
from fastapi import Request
from datetime import datetime, timedelta
from collections import defaultdict
from threading import Lock
import logging
import psutil
import os

logger = logging.getLogger(__name__)

# Metrics storage (in-memory, consider Redis for multi-replica)
class MetricsTracker:
    def __init__(self):
        self.active_requests = 0
        self.total_requests = 0
        self.response_times = []
        self.error_count = 0
        self.lock = Lock()
        self.last_alert = None
        self.alert_cooldown = timedelta(minutes=15)  # Don't spam alerts

    def track_request_start(self):
        """Increment active request count"""
        with self.lock:
            self.active_requests += 1
            self.total_requests += 1

    def track_request_end(self, duration_ms: float, is_error: bool = False):
        """Record request completion"""
        with self.lock:
            self.active_requests = max(0, self.active_requests - 1)
            self.response_times.append(duration_ms)

            # Keep only last 1000 response times
            if len(self.response_times) > 1000:
                self.response_times = self.response_times[-1000:]

            if is_error:
                self.error_count += 1

    def get_metrics(self):
        """Get current metrics snapshot"""
        with self.lock:
            cpu_percent = psutil.cpu_percent(interval=0.1)
            memory = psutil.virtual_memory()

            # Calculate p95 response time
            p95_response_time = None
            if self.response_times:
                sorted_times = sorted(self.response_times)
                p95_index = int(len(sorted_times) * 0.95)
                p95_response_time = sorted_times[p95_index]

            # Calculate error rate
            error_rate = 0
            if self.total_requests > 0:
                error_rate = (self.error_count / self.total_requests) * 100

            return {
                "active_requests": self.active_requests,
                "total_requests": self.total_requests,
                "cpu_percent": cpu_percent,
                "memory_percent": memory.percent,
                "memory_used_gb": memory.used / (1024**3),
                "memory_available_gb": memory.available / (1024**3),
                "p95_response_time_ms": p95_response_time,
                "error_count": self.error_count,
                "error_rate_percent": error_rate,
                "worker_id": os.getenv("RAILWAY_REPLICA_ID", "unknown")
            }

    def check_scaling_alerts(self):
        """Check if we need to alert for scaling"""
        metrics = self.get_metrics()
        alerts = []

        # Don't alert too frequently
        now = datetime.now()
        if self.last_alert and (now - self.last_alert) < self.alert_cooldown:
            return alerts

        # CPU alert
        if metrics["cpu_percent"] > 85:
            alerts.append({
                "severity": "HIGH",
                "metric": "CPU",
                "value": f"{metrics['cpu_percent']:.1f}%",
                "threshold": "85%",
                "action": "Consider adding 1 replica to railway.json"
            })

        # Memory alert
        if metrics["memory_percent"] > 85:
            alerts.append({
                "severity": "HIGH",
                "metric": "Memory",
                "value": f"{metrics['memory_percent']:.1f}%",
                "threshold": "85%",
                "action": "Consider adding 1 replica to railway.json"
            })

        # Response time alert
        if metrics["p95_response_time_ms"] and metrics["p95_response_time_ms"] > 5000:
            alerts.append({
                "severity": "MEDIUM",
                "metric": "Response Time (p95)",
                "value": f"{metrics['p95_response_time_ms']:.0f}ms",
                "threshold": "5000ms",
                "action": "High latency - check if scaling needed"
            })

        # Error rate alert
        if metrics["error_rate_percent"] > 2:
            alerts.append({
                "severity": "HIGH",
                "metric": "Error Rate",
                "value": f"{metrics['error_rate_percent']:.1f}%",
                "threshold": "2%",
                "action": "High error rate - check logs and consider scaling"
            })

        # Active requests (concurrent users estimate)
        if metrics["active_requests"] > 50:
            alerts.append({
                "severity": "MEDIUM",
                "metric": "Active Requests",
                "value": metrics["active_requests"],
                "threshold": "50",
                "action": "High concurrent load - monitor for scaling"
            })

        if alerts:
            self.last_alert = now

        return alerts


# Global metrics tracker
metrics_tracker = MetricsTracker()


async def monitoring_middleware(request: Request, call_next):
    """
    Middleware to track request metrics and check scaling thresholds
    """
    # Skip monitoring for health checks
    if request.url.path in ["/health", "/health/ready", "/health/live"]:
        return await call_next(request)

    # Track request start
    metrics_tracker.track_request_start()
    start_time = datetime.now()

    try:
        # Process request
        response = await call_next(request)

        # Track successful completion
        duration_ms = (datetime.now() - start_time).total_seconds() * 1000
        is_error = response.status_code >= 500
        metrics_tracker.track_request_end(duration_ms, is_error)

        # Check for scaling alerts (every 100 requests to avoid overhead)
        if metrics_tracker.total_requests % 100 == 0:
            alerts = metrics_tracker.check_scaling_alerts()
            if alerts:
                logger.warning("⚠️ SCALING ALERT TRIGGERED:")
                for alert in alerts:
                    logger.warning(
                        f"  [{alert['severity']}] {alert['metric']}: "
                        f"{alert['value']} (threshold: {alert['threshold']}) "
                        f"→ {alert['action']}"
                    )

        # Additional real-time alerts for critical thresholds
        # Check on every request to AI endpoints for immediate feedback
        if request.url.path.startswith("/api/ai") and metrics_tracker.active_requests > 80:
            logger.error(
                f"🚨 CRITICAL: Near maximum capacity! "
                f"{metrics_tracker.active_requests} active requests. "
                f"Consider adding replicas IMMEDIATELY."
            )

        # Alert on slow response times for AI endpoints
        if request.url.path.startswith("/api/ai") and duration_ms > 30000:
            logger.warning(
                f"🐌 SLOW RESPONSE: AI request took {duration_ms:.0f}ms "
                f"(path: {request.url.path}). Consider enabling async processing."
            )

        return response

    except Exception as e:
        # Track error
        duration_ms = (datetime.now() - start_time).total_seconds() * 1000
        metrics_tracker.track_request_end(duration_ms, is_error=True)
        raise


def get_metrics():
    """Endpoint helper to expose metrics"""
    return metrics_tracker.get_metrics()
