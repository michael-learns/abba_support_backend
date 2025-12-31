# Scaling Automation Guide

## 🤖 Railway Auto-Scaling: What's Automatic vs Manual

### ✅ Automatic (No Action Required)

**Vertical Auto-Scaling:**
- Railway **automatically** scales CPU/RAM within your replica limits
- You only pay for what you use (per-second billing)
- If traffic increases: Railway uses more CPU/RAM automatically
- If traffic decreases: Railway uses less, you pay less
- **NO MANUAL ACTION NEEDED** ✅

### ❌ Manual (You Must Do This)

**Horizontal Scaling (Replicas):**
- Railway **does NOT** automatically add/remove replicas
- You must manually change `numReplicas` in `railway.json`
- Requires: Edit file → Commit → Push → Wait 2-3 minutes
- **MANUAL ACTION REQUIRED** ❌

---

## 📊 Built-in Monitoring (What I Just Added)

### **Automatic Alerts in Logs**

The monitoring middleware I added will **automatically log alerts** when scaling is needed:

```bash
# In Railway logs, you'll see:
⚠️ SCALING ALERT TRIGGERED:
  [HIGH] CPU: 87.3% (threshold: 85%) → Consider adding 1 replica to railway.json
  [HIGH] Memory: 88.1% (threshold: 85%) → Consider adding 1 replica to railway.json
  [MEDIUM] Active Requests: 65 (threshold: 50) → High concurrent load - monitor for scaling
```

**How it works:**
- Tracks metrics every 100 requests
- Alerts appear in Railway logs (no external tools needed)
- 15-minute cooldown between alerts (no spam)

### **Metrics Dashboard Endpoint**

Check current metrics anytime:

```bash
# As admin/agent, call:
GET /api/metrics/system

# Returns:
{
  "performance": {
    "active_requests": 45,
    "cpu_percent": 72.3,
    "memory_percent": 68.5,
    "p95_response_time_ms": 2340,
    "error_rate_percent": 0.2
  },
  "scaling_alerts": [
    "HIGH CONCURRENT LOAD - Monitor for scaling"
  ]
}
```

**Use this to:**
- Build a simple monitoring dashboard
- Check before you go to bed (if worried about overnight traffic)
- Integrate with external monitoring (Datadog, New Relic, etc.)

---

## 🎯 Option 1: Manual Scaling (Simplest - Recommended to Start)

### **What You Do:**

1. **Check Railway logs** once or twice a day
2. **Look for scaling alerts** (⚠️ SCALING ALERT)
3. **If alerts appear consistently**, scale manually:

```bash
# Edit railway.json
{
  "deploy": {
    "numReplicas": 5  // Was 4
  }
}

# Commit and push
git add railway.json
git commit -m "Scale to 5 replicas for increased load"
git push
```

4. **Wait 2-3 minutes** for Railway to deploy new replica
5. **Check metrics again** - alerts should stop

### **When to Scale:**

| Metric | Threshold | Action |
|--------|-----------|--------|
| CPU > 85% for 10+ min | **Add 1 replica** | Edit railway.json |
| Memory > 85% for 10+ min | **Add 1 replica** | Edit railway.json |
| Response time > 5s (p95) | **Add 1 replica** | Edit railway.json |
| Active requests > 60 | **Monitor, add replica if sustained** | Check in 5 min |

### **Pros:**
- ✅ Simple, no external tools needed
- ✅ Full control over when to scale
- ✅ No risk of runaway costs
- ✅ Good for predictable traffic

### **Cons:**
- ❌ Requires you to check logs manually
- ❌ Not ideal for sudden traffic spikes (you might miss them)
- ❌ Needs someone available to scale (you or team member)

---

## 🔔 Option 2: Slack/Email Alerts (Semi-Automatic)

### **Set Up Railway Log Drains → Slack**

Railway can send logs to external services. Here's how to get **instant Slack alerts**:

#### **Step 1: Create Webhook Endpoint**

Create `app/webhooks/alerts.py`:

```python
from fastapi import APIRouter, Request
import logging

router = APIRouter()
logger = logging.getLogger(__name__)

@router.post("/webhooks/scaling-alert")
async def handle_scaling_alert(request: Request):
    """
    Receive scaling alerts and forward to Slack

    Call this endpoint when metrics cross thresholds
    """
    data = await request.json()

    # Send to Slack
    import httpx
    slack_webhook_url = "https://hooks.slack.com/services/YOUR/WEBHOOK/URL"

    message = {
        "text": "🚨 SCALING ALERT - ABBA Support Portal",
        "blocks": [
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"*Scaling Action Needed*\n\n{data.get('message', 'Unknown alert')}"
                }
            },
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"*Current Metrics:*\n• CPU: {data.get('cpu')}%\n• Memory: {data.get('memory')}%\n• Active Requests: {data.get('active_requests')}"
                }
            },
            {
                "type": "actions",
                "elements": [
                    {
                        "type": "button",
                        "text": {"type": "plain_text", "text": "View Railway Dashboard"},
                        "url": "https://railway.app/project/YOUR_PROJECT_ID"
                    }
                ]
            }
        ]
    }

    async with httpx.AsyncClient() as client:
        await client.post(slack_webhook_url, json=message)

    return {"status": "alert_sent"}
```

#### **Step 2: Update Monitoring Middleware**

Modify `app/middleware/monitoring.py` to call webhook:

```python
# In check_scaling_alerts() method, add:
if alerts:
    # Call webhook endpoint
    import httpx
    try:
        async with httpx.AsyncClient() as client:
            await client.post(
                "http://localhost:8000/webhooks/scaling-alert",
                json={
                    "message": f"{len(alerts)} scaling alerts triggered",
                    "cpu": metrics["cpu_percent"],
                    "memory": metrics["memory_percent"],
                    "active_requests": metrics["active_requests"],
                    "alerts": alerts
                }
            )
    except:
        pass  # Don't fail requests if webhook fails
```

#### **Step 3: Create Slack Webhook**

1. Go to https://api.slack.com/apps
2. Create new app → "Incoming Webhooks"
3. Enable webhooks → Add to workspace
4. Copy webhook URL
5. Update `alerts.py` with your URL

### **Result:**

You'll get **instant Slack notifications** when scaling is needed:

```
🚨 SCALING ALERT - ABBA Support Portal

Scaling Action Needed
3 alerts triggered - CPU and Memory high

Current Metrics:
• CPU: 87%
• Memory: 89%
• Active Requests: 68

[View Railway Dashboard]
```

**Then you:**
1. See Slack alert on your phone
2. Open Railway app
3. Scale manually (or use script below)

---

## 🤖 Option 3: Automated Scaling Script (Advanced)

### **Railway API Auto-Scaler**

Railway has an API. You can write a script that **automatically scales** based on metrics.

#### **Create `scripts/auto_scaler.py`:**

```python
#!/usr/bin/env python3
"""
Auto-scaler for Railway deployments
Checks metrics and scales replicas automatically

Usage:
  python scripts/auto_scaler.py --check  # Check once
  python scripts/auto_scaler.py --daemon # Run continuously
"""
import httpx
import json
import time
import argparse
from datetime import datetime

# Configuration
RAILWAY_API_TOKEN = "your_railway_api_token"  # From Railway settings
RAILWAY_PROJECT_ID = "your_project_id"
RAILWAY_SERVICE_ID = "your_service_id"
METRICS_ENDPOINT = "https://your-app.railway.app/api/metrics/system"
API_USERNAME = "admin@example.com"
API_PASSWORD = "your_admin_password"

# Scaling thresholds
CPU_THRESHOLD = 85  # %
MEMORY_THRESHOLD = 85  # %
RESPONSE_TIME_THRESHOLD = 5000  # ms
MIN_REPLICAS = 4
MAX_REPLICAS = 8

# Railway GraphQL API
RAILWAY_API_URL = "https://backboard.railway.app/graphql/v2"


async def get_current_metrics():
    """Fetch current metrics from app"""
    async with httpx.AsyncClient() as client:
        # Login to get auth token
        auth_response = await client.post(
            "https://your-app.railway.app/api/auth/login",
            json={"email": API_USERNAME, "password": API_PASSWORD}
        )
        token = auth_response.json()["access_token"]

        # Get metrics
        response = await client.get(
            METRICS_ENDPOINT,
            headers={"Authorization": f"Bearer {token}"}
        )
        return response.json()


async def get_current_replicas():
    """Get current number of replicas from Railway"""
    query = """
    query {
      service(id: "%s") {
        replicas
      }
    }
    """ % RAILWAY_SERVICE_ID

    async with httpx.AsyncClient() as client:
        response = await client.post(
            RAILWAY_API_URL,
            headers={"Authorization": f"Bearer {RAILWAY_API_TOKEN}"},
            json={"query": query}
        )
        data = response.json()
        return data["data"]["service"]["replicas"]


async def scale_replicas(new_count: int):
    """Scale Railway service to new replica count"""
    mutation = """
    mutation {
      serviceUpdate(
        id: "%s",
        input: { replicas: %d }
      ) {
        id
        replicas
      }
    }
    """ % (RAILWAY_SERVICE_ID, new_count)

    async with httpx.AsyncClient() as client:
        response = await client.post(
            RAILWAY_API_URL,
            headers={"Authorization": f"Bearer {RAILWAY_API_TOKEN}"},
            json={"query": mutation}
        )
        return response.json()


async def check_and_scale():
    """Check metrics and scale if needed"""
    print(f"[{datetime.now()}] Checking metrics...")

    # Get current state
    metrics = await get_current_metrics()
    current_replicas = await get_current_replicas()

    perf = metrics.get("performance", {})
    cpu = perf.get("cpu_percent", 0)
    memory = perf.get("memory_percent", 0)
    response_time = perf.get("p95_response_time_ms", 0)

    print(f"  Current replicas: {current_replicas}")
    print(f"  CPU: {cpu:.1f}%")
    print(f"  Memory: {memory:.1f}%")
    print(f"  Response time (p95): {response_time:.0f}ms")

    # Determine if scaling needed
    should_scale_up = (
        cpu > CPU_THRESHOLD or
        memory > MEMORY_THRESHOLD or
        response_time > RESPONSE_TIME_THRESHOLD
    )

    should_scale_down = (
        cpu < 40 and
        memory < 50 and
        response_time < 2000 and
        current_replicas > MIN_REPLICAS
    )

    if should_scale_up and current_replicas < MAX_REPLICAS:
        new_replicas = min(current_replicas + 1, MAX_REPLICAS)
        print(f"  🚀 SCALING UP: {current_replicas} → {new_replicas} replicas")
        result = await scale_replicas(new_replicas)
        print(f"  ✅ Scaled successfully: {result}")

        # Send Slack notification (optional)
        # await send_slack_alert(f"Scaled up to {new_replicas} replicas")

    elif should_scale_down:
        new_replicas = max(current_replicas - 1, MIN_REPLICAS)
        print(f"  ⬇️ SCALING DOWN: {current_replicas} → {new_replicas} replicas")
        result = await scale_replicas(new_replicas)
        print(f"  ✅ Scaled successfully: {result}")

    else:
        print(f"  ✓ No scaling needed")

    return


async def run_daemon():
    """Run continuously, checking every 2 minutes"""
    print("Starting auto-scaler daemon...")
    print(f"Min replicas: {MIN_REPLICAS}, Max replicas: {MAX_REPLICAS}")
    print(f"Thresholds: CPU {CPU_THRESHOLD}%, Memory {MEMORY_THRESHOLD}%, Response time {RESPONSE_TIME_THRESHOLD}ms")
    print("")

    while True:
        try:
            await check_and_scale()
        except Exception as e:
            print(f"  ❌ Error: {e}")

        # Wait 2 minutes before checking again
        print(f"  Waiting 2 minutes...\n")
        time.sleep(120)


if __name__ == "__main__":
    import asyncio

    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="Check once and exit")
    parser.add_argument("--daemon", action="store_true", help="Run continuously")
    args = parser.parse_args()

    if args.daemon:
        asyncio.run(run_daemon())
    else:
        asyncio.run(check_and_scale())
```

#### **Step 4: Run Auto-Scaler**

**Option A: On your laptop (during work hours)**
```bash
# Install dependencies
pip install httpx

# Run in daemon mode
python scripts/auto_scaler.py --daemon

# Keeps running, scales automatically every 2 minutes
```

**Option B: Deploy as separate Railway service**
```yaml
# Create new Railway service: "autoscaler"
# Dockerfile:
FROM python:3.11-slim
COPY scripts/auto_scaler.py /app/
RUN pip install httpx
CMD ["python", "/app/auto_scaler.py", "--daemon"]

# Set environment variables in Railway:
RAILWAY_API_TOKEN=your_token
RAILWAY_PROJECT_ID=your_project_id
RAILWAY_SERVICE_ID=your_service_id
```

**Option C: Use GitHub Actions (free, runs every 5 minutes)**

Create `.github/workflows/autoscale.yml`:
```yaml
name: Auto-Scale Railway

on:
  schedule:
    - cron: '*/5 * * * *'  # Every 5 minutes
  workflow_dispatch:  # Allow manual trigger

jobs:
  scale:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3

      - name: Set up Python
        uses: actions/setup-python@v4
        with:
          python-version: '3.11'

      - name: Install dependencies
        run: pip install httpx

      - name: Check and scale
        env:
          RAILWAY_API_TOKEN: ${{ secrets.RAILWAY_API_TOKEN }}
          RAILWAY_PROJECT_ID: ${{ secrets.RAILWAY_PROJECT_ID }}
          RAILWAY_SERVICE_ID: ${{ secrets.RAILWAY_SERVICE_ID }}
        run: python scripts/auto_scaler.py --check
```

### **Pros of Auto-Scaler:**
- ✅ Fully automated scaling
- ✅ Scales up in 2-5 minutes
- ✅ Scales down to save costs
- ✅ No human intervention needed

### **Cons:**
- ❌ More complex setup
- ❌ Requires Railway API token
- ❌ Need to run script somewhere (laptop, GitHub Actions, or separate service)
- ❌ Potential for bugs (could scale incorrectly)

---

## 🎯 My Recommendation: Phased Approach

### **Phase 1: Start with Manual (Week 1-2)**

```
1. Deploy with 4 replicas
2. Monitor Railway logs daily
3. Look for "SCALING ALERT" messages
4. Scale manually if alerts persist
5. Learn your traffic patterns
```

**Why:** Understand your actual load before automating.

### **Phase 2: Add Slack Alerts (Week 3-4)**

```
1. Set up Slack webhook
2. Get instant alerts on phone
3. Still scale manually, but you're notified faster
4. Track how often you need to scale
```

**Why:** Faster response to issues without full automation complexity.

### **Phase 3: Automate (Month 2+)**

```
1. If you're scaling more than 2-3 times per week
2. Traffic patterns are unpredictable
3. You have confidence in the metrics
4. Set up auto-scaler script (GitHub Actions recommended)
```

**Why:** Only automate when you understand your scaling needs.

---

## 📊 Monitoring Checklist

### **Daily (5 minutes):**
- [ ] Check Railway logs for scaling alerts
- [ ] Look at CPU/Memory graphs in Railway dashboard
- [ ] If alerts: scale up or down

### **Weekly (15 minutes):**
- [ ] Review metrics endpoint: `/api/metrics/system`
- [ ] Check if current replica count is optimal
- [ ] Look for patterns (peak hours, days of week)

### **Monthly (30 minutes):**
- [ ] Review Railway costs
- [ ] Optimize replica count for cost vs performance
- [ ] Consider if auto-scaling is needed

---

## 💰 Cost Impact of Scaling

| Replicas | Workers | Monthly Cost | When to Use |
|----------|---------|--------------|-------------|
| 4 | 16 | $355-360 | 60-80 concurrent |
| 5 | 20 | $445-450 | 80-100 concurrent |
| 6 | 24 | $535-540 | 100-120 concurrent |
| 8 | 32 | $705-720 | 150-200 concurrent |

**Each replica adds ~$90/month**

**Auto-scaler can save money:**
- Scale down at night: 8 replicas → 4 replicas = **$360/month saved**
- Scale down on weekends: 25% time at 4 replicas = **$90/month saved**

---

## ✅ Summary

| Method | Effort | Cost | Response Time | Recommended For |
|--------|--------|------|---------------|-----------------|
| **Manual** | Low | $0 | 5-30 min | Predictable traffic, starting out |
| **Slack Alerts** | Medium | $0 | 1-5 min | Growing traffic, want notifications |
| **Auto-Scaler** | High | $0-5/mo | 2-5 min | Unpredictable traffic, mature product |

**For your 20-50 regular / 60-100 peak load:**
- ✅ **Start with manual** (good enough for predictable traffic)
- 🟡 **Add Slack alerts** after 1 month (if you want peace of mind)
- ⚪ **Auto-scaler** only if scaling 3+ times per week

---

## 🚀 Next Steps

1. **Deploy current setup** (4 replicas, monitoring middleware)
2. **Watch logs for 1 week** (learn your patterns)
3. **Scale manually if needed** (edit railway.json)
4. **Decide on automation** after understanding your load

**You're ready to go!** The monitoring is already in place, you just need to watch the logs and scale when alerts appear. 🎉
