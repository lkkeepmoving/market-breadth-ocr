# Quick Start Guide - Cron Job Setup

## ✅ Prerequisites Checked
- Python 3.9.1 installed
- `requests` module installed
- Amphetamine app installed and running (keeping Mac awake)

## 📋 Step-by-Step Setup

### Step 1: Install Cron Jobs
```bash
cd /Users/kailu/Desktop/Projects/ocr
./manage_cron.sh install
```

### Step 2: Verify Installation
```bash
./manage_cron.sh status
```

### Step 3: Test Manually (Optional)
```bash
./manage_cron.sh test
```

## 🎯 Simple Commands

```bash
# See what's scheduled
./manage_cron.sh status

# Watch logs in real-time
tail -f logs/cron.log

# Check recent downloads
ls -lt results/ | head -20

# Cancel when you're done (after 2-3 weeks)
./manage_cron.sh cancel
```

## ⏰ Your Schedule

**16 times per day, Monday-Friday only:**

| Time (PT) | Purpose |
|-----------|---------|
| 12:30 PM | Start of lunch hour monitoring |
| 12:45 PM | |
| 12:50 PM | |
| 12:55 PM | |
| 12:57 PM | |
| 1:00 PM  | Afternoon trading |
| 1:03 PM  | |
| 1:05 PM  | |
| 1:08 PM  | |
| 1:10 PM  | |
| 1:12 PM  | |
| 1:30 PM  | |
| 3:00 PM  | Near market close |
| 5:00 PM  | After-hours |
| 6:00 PM  | |
| 7:00 PM  | Evening |

## 🛑 To Cancel (After 2-3 Weeks)

**Super simple:**
```bash
./manage_cron.sh cancel
```

Type `yes` when prompted, and you're done!

## 📊 Monitoring

### View logs
```bash
./manage_cron.sh logs
```

### Watch live
```bash
tail -f logs/cron.log
```

### Check results
```bash
ls -lt results/
```

## ⚠️ Important Notes

1. **Keep Amphetamine running** during market hours (12:25 PM - 7:15 PM PT)
2. **Keep laptop open** (closing lid = sleep)
3. **Keep plugged in** (recommended)
4. **Runs Mon-Fri only** (weekends are skipped automatically)

## 🔧 Troubleshooting

### Cron not running?
```bash
# Check if cron has Full Disk Access permission
# System Settings → Privacy & Security → Full Disk Access → Add /usr/sbin/cron
```

### Test manually
```bash
./manage_cron.sh test
```

### View all cron jobs
```bash
crontab -l
```

## 📂 What Gets Created

Each run creates a timestamped folder:
```
results/
├── 20251216_123000/
│   ├── NYAD only.png
│   ├── NYAD with EMA(19) and EMA(39).png
│   ├── NAAD only.png
│   └── NAAD with EMA(19) and EMA(39).png
├── 20251216_124500/
│   └── ...
└── ...
```

## 🎉 That's It!

You're all set. The script will run automatically at the scheduled times.
