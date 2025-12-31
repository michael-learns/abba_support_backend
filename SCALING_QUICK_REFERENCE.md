# Scaling Quick Reference

## ❓ Do I Need to Manually Scale?

### **SHORT ANSWER: For replicas, YES (but it's easy)**

---

## 🤖 What Railway Auto-Scales (Automatic)

✅ **CPU** - Scales automatically within limits
✅ **RAM** - Scales automatically within limits
✅ **Cost** - You only pay for what you use (per-second)

**Example:**
```
Low traffic (night): Uses 1GB RAM → Pay for 1GB
High traffic (day): Uses 3.5GB RAM → Pay for 3.5GB

NO ACTION NEEDED - Railway handles this automatically
```

---

## 👤 What You Need to Scale (Manual)

❌ **Replicas** (number of containers)

**When 60-100 concurrent users overwhelm 4 replicas:**

1. See this in Railway logs:
   ```
   ⚠️ SCALING ALERT: CPU 87% - Consider adding replicas
   ```

2. Edit `railway.json`:
   ```json
   {
     "deploy": {
       "numReplicas": 5  // Changed from 4
     }
   }
   ```

3. Commit and push:
   ```bash
   git add railway.json
   git commit -m "Scale to 5 replicas"
   git push
   ```

4. Railway auto-deploys in **2 minutes** ✅

**That's it!**

---

## 🎯 For Your Load (20-50 Regular, 60-100 Peak)

### **Expected Scaling Frequency:**

```
Week 1-4:   Probably no scaling needed (4 replicas fine)
Month 2-3:  Maybe 1-2 times (if you grow)
Month 6+:   1-2 times per month (if growing fast)
```

**Most likely:** You'll set 4-5 replicas and **leave it for months**. Not a daily/weekly task.

---

## 🔔 I Added Auto-Alerts for You

### **You'll see this in Railway logs when scaling is needed:**

```
⚠️ SCALING ALERT TRIGGERED:
  [HIGH] CPU: 87.3% (threshold: 85%)
  → Consider adding 1 replica to railway.json

  [HIGH] Memory: 88.1% (threshold: 85%)
  → Consider adding 1 replica to railway.json
```

**Appears every 15 minutes** until you scale (won't spam you).

### **How to check manually:**

```bash
# Call your metrics endpoint
curl https://your-app.railway.app/api/metrics/system

# Returns:
{
  "performance": {
    "cpu_percent": 72.3,
    "memory_percent": 68.5,
    "active_requests": 45
  },
  "scaling_alerts": []  // Empty = you're good!
}
```

---

## 📊 When to Scale

| You See This | Do This |
|--------------|---------|
| `CPU > 85%` for 10+ min | Add 1 replica |
| `Memory > 85%` for 10+ min | Add 1 replica |
| `Response time > 5s` consistently | Add 1 replica |
| `Active requests > 60` sustained | Monitor, add if continues |
| **All metrics < 50%** for days | Remove 1 replica (save $90/month) |

---

## 💰 Cost of Scaling

```
4 replicas = $355-360/month (current)
5 replicas = $445-450/month (+$90)
6 replicas = $535-540/month (+$180)
```

Each replica = **~$90/month**

---

## 🛠️ Automation Options (Optional)

### **Option 1: Manual (Recommended to Start)**
- Check Railway logs 1-2x per day
- Scale when alerts appear
- **Effort:** 5 min every few weeks
- **Cost:** Free

### **Option 2: Slack Alerts**
- Get instant notifications on phone
- Still scale manually
- **Effort:** 30 min setup, 2 min to scale when alerted
- **Cost:** Free
- **Setup:** See `SCALING_AUTOMATION.md`

### **Option 3: Fully Automated**
- Script scales automatically
- **Effort:** 2 hours setup
- **Cost:** $0-5/month (GitHub Actions free)
- **Setup:** See `SCALING_AUTOMATION.md`

**My Recommendation:** Start with Manual (Option 1). Add automation only if you're scaling 3+ times per week.

---

## ✅ What You Need to Do Now

### **Before Launch:**
1. ✅ Deploy with 4 replicas (already configured in `railway.json`)
2. ✅ Monitoring is already enabled (I added it to `main.py`)
3. ✅ Set `WORKERS=5` in Railway environment variables
4. ✅ Deploy and test

### **After Launch:**
1. Check Railway logs **once a day** for scaling alerts
2. If alerts appear **consistently** (10+ min), scale up
3. After 1 month, review if automation is needed

**That's it!** For your expected load (20-50 regular, 60-100 peak), you'll likely just set 4-5 replicas and leave them.

---

## 🚨 Emergency Scaling

**If sudden traffic spike (viral post, product launch):**

1. **See tons of errors/timeouts in logs**
2. **Quick scale:**
   ```bash
   # In railway.json
   "numReplicas": 8  # Jump from 4 to 8

   git add railway.json
   git commit -m "Emergency scale for traffic spike"
   git push
   ```
3. **Railway deploys in 2-3 minutes**
4. **Scale back down later** when traffic normalizes

---

## 📱 Monitor on Phone

**Railway Mobile App:**
- iOS: https://apps.apple.com/app/railway/id1639566909
- Android: Not available (use web browser)

**Bookmark on phone:**
- Railway dashboard: https://railway.app/project/YOUR_PROJECT
- Metrics endpoint: https://your-app.railway.app/api/metrics/system

**Set up alerts:** See `SCALING_AUTOMATION.md` for Slack integration.

---

## 📚 Full Documentation

- **Detailed scaling guide:** `SCALING_AUTOMATION.md`
- **Deployment guide:** `RAILWAY_DEPLOYMENT.md`
- **Architecture overview:** `SCALING_SUMMARY.md`

---

## TL;DR

**Do you need to manually scale?**
- **Replicas:** YES, but it's easy (edit 1 line, push to GitHub)
- **CPU/RAM:** NO, Railway does it automatically

**How often?**
- Probably **1-2 times per month** as you grow
- Most of the time: Set it and forget it

**I made it easy:**
- ✅ Auto-alerts in logs (you'll know when to scale)
- ✅ Simple 3-step process (edit, commit, push)
- ✅ Optional automation if you need it later

**You're good to go!** 🚀
