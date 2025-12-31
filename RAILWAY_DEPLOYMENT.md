# Railway Deployment Guide

## Prerequisites

1. Railway account (Hobby or Pro tier)
2. Supabase Pro account ($25/month for 200 connections)
3. Upstash Redis account ($10-20/month)
4. Google Gemini API (paid tier)
5. Anthropic API key (Tier 2+)

## Deployment Steps

### 1. Prepare Repository

```bash
cd backend

# Ensure these files exist:
# - Dockerfile
# - Procfile
# - railway.json
# - requirements.txt

# Commit changes
git add .
git commit -m "Add Railway deployment config with replicas"
git push
```

### 2. Create Railway Project

1. Go to https://railway.app/
2. Click "New Project"
3. Select "Deploy from GitHub repo"
4. Choose your repository
5. Set root directory: `backend/`

### 3. Configure Service Settings

**General:**
- Service name: `abba-support-api`
- Builder: Dockerfile
- Watch paths: `backend/**`

**Replicas:**
- Number: `2` (Hobby) or `4` (Pro)
- Health check path: `/health`
- Health check timeout: `300` seconds

**Restart Policy:**
- Type: `ON_FAILURE`
- Max retries: `10`

### 4. Set Environment Variables

In Railway dashboard → Variables, add:

```bash
# Worker Configuration
WORKERS=4

# Supabase
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_SERVICE_KEY=your_service_role_key
SUPABASE_ANON_KEY=your_anon_key
SUPABASE_POOLER_URL=your_pooler_url

# AI APIs
ANTHROPIC_API_KEY=sk-ant-...
ANTHROPIC_MODEL=claude-sonnet-4-5-20250929
GOOGLE_API_KEY=AIza...
GEMINI_MODEL=gemini-2.0-flash-exp

# Redis (Upstash)
UPSTASH_REDIS_URL=https://your-redis.upstash.io
UPSTASH_REDIS_TOKEN=your_token
CACHE_ENABLED=true

# QStash (Background Jobs)
QSTASH_TOKEN=your_qstash_token
QSTASH_CURRENT_SIGNING_KEY=sig_...
QSTASH_NEXT_SIGNING_KEY=sig_...

# Cloudflare R2
R2_ACCOUNT_ID=your_account_id
R2_ACCESS_KEY_ID=your_access_key
R2_SECRET_ACCESS_KEY=your_secret_key
R2_BUCKET_NAME=abba-uploads

# App Config
ENVIRONMENT=production
DEBUG=false
LOG_LEVEL=INFO
FRONTEND_URL=https://your-frontend.vercel.app
BACKEND_URL=${RAILWAY_PUBLIC_DOMAIN}
RATE_LIMIT_REQUESTS_PER_MINUTE=30
```

**Note:** Railway automatically sets `RAILWAY_PUBLIC_DOMAIN`, `PORT`, and other platform variables.

### 5. Deploy

1. Railway will auto-deploy on push to main
2. Watch deployment logs
3. Verify health check passes: `https://your-app.railway.app/health`

### 6. Test Replicas

```bash
# Make multiple concurrent requests
for i in {1..10}; do
  curl https://your-app.railway.app/health &
done
wait

# Check load distribution in Railway logs
# You should see requests distributed across replicas
```

### 7. Monitor Performance

Railway Dashboard → Metrics:
- CPU usage per replica
- Memory usage per replica
- Request rate
- Error rate
- Response time

**Healthy thresholds:**
- CPU: < 70%
- Memory: < 80%
- Response time: < 3s (p95)

## Scaling Guide

### Scale Up (More Traffic)

**Option 1: Increase replicas** (Recommended)
```json
// railway.json
{
  "deploy": {
    "numReplicas": 4  // Was 2
  }
}
```

**Option 2: Increase workers per replica**
```bash
# Railway Variables
WORKERS=6  // Was 4
```

**Note:** Increasing workers uses more RAM/CPU per replica. Better to add replicas.

### Scale Down (Save Costs)

1. Reduce replicas: `"numReplicas": 1`
2. Reduce workers: `WORKERS=2`
3. Monitor for errors/timeouts

## Cost Optimization Tips

1. **Use SUPABASE_POOLER_URL** - Reduces connection overhead
2. **Enable caching** - Reduces AI API calls
3. **Set max-requests** - Prevents memory leaks (already configured in Procfile)
4. **Monitor egress** - Optimize response sizes if > $20/month
5. **Use QStash** - Offload long-running tasks to background jobs

## Troubleshooting

### Replicas not starting

**Symptom:** Only 1 replica shows in Railway
**Fix:** Check `railway.json` is in repository root, redeploy

### Health check failures

**Symptom:** Replicas keep restarting
**Fix:**
1. Check `/health` endpoint is accessible
2. Increase timeout to 300s
3. Verify database connections

### High memory usage

**Symptom:** Replicas using > 90% RAM
**Fix:**
1. Reduce `WORKERS` from 4 to 3
2. Add more replicas instead
3. Check for memory leaks in logs

### Database connection errors

**Symptom:** "too many connections" errors
**Fix:**
1. MUST use `SUPABASE_POOLER_URL` instead of direct URL
2. Upgrade Supabase to Pro (200 connections)
3. Reduce workers: Each worker uses ~15 connections

### AI API rate limits

**Symptom:** Anthropic/Gemini 429 errors
**Fix:**
1. Upgrade Anthropic to Tier 2 ($100/month spend)
2. Upgrade Gemini to paid tier
3. Increase caching with Redis

## Capacity Planning

| Users | Replicas | Workers/Replica | Total Workers | Cost/Month |
|-------|----------|-----------------|---------------|------------|
| 500 | 2 | 4 | 8 | $170-175 |
| 750 | 3 | 4 | 12 | $235-240 |
| 1000 | 4 | 4 | 16 | $355-360 |
| 1500 | 6 | 4 | 24 | $530-540 |
| 2000 | 8 | 4 | 32 | $705-720 |

**Note:** Costs include Railway compute only. Add $65-100/month for Supabase, Redis, AI APIs.

## Success Metrics

After deployment, you should see:

✅ All replicas healthy in Railway dashboard
✅ Health check passing every 30s
✅ Response times < 3s (p95)
✅ CPU usage < 70%
✅ Memory usage < 80%
✅ Zero connection errors in logs
✅ Cache hit rate > 30% (Redis)

## Support

Railway Discord: https://discord.gg/railway
Railway Docs: https://docs.railway.app/
