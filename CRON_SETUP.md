# Automated Download Setup Guide

This guide helps you set up automated StockCharts downloads on your MacBook Air.

## Quick Setup

```bash
# 1. Install the cron jobs
./setup_cron.sh

# 2. Verify installation
crontab -l

# 3. View logs
tail -f logs/cron.log
```

## Sleep Mode: CRITICAL ISSUE ⚠️

**YES, sleep mode WILL prevent cron jobs from running!**

When your MacBook sleeps:
- ❌ Cron jobs are suspended
- ❌ Network connections drop
- ❌ Scripts won't execute

### Solution: Prevent Sleep During Market Hours

You have several options:

### Option 1: caffeinate (Temporary - Recommended for Testing)

Keep your Mac awake temporarily:

```bash
# Keep awake for 8 hours (28800 seconds)
caffeinate -t 28800 &

# Or keep awake while display is on
caffeinate -d &

# Stop caffeinate
killall caffeinate
```

### Option 2: System Settings (Manual)

1. Open **System Settings** → **Lock Screen**
2. Set "Turn display off on battery when inactive" to **Never**
3. Set "Turn display off on power adapter when inactive" to **Never**

**Pros:** Simple, built-in
**Cons:** Must remember to revert, drains battery

### Option 3: Use `pmset` Schedule (Best for Regular Schedule)

Schedule your Mac to wake up before market hours:

```bash
# Wake up at 12:25 PM on weekdays
sudo pmset repeat wake MTWRF 12:25:00

# View current power settings
pmset -g sched

# Remove scheduled wake
sudo pmset repeat cancel
```

**Pros:** Automatic, targeted
**Cons:** Requires admin password, Mac must be plugged in or have battery

### Option 4: Third-Party Apps

- **Amphetamine** (Free, Mac App Store) - Recommended!
  - Can schedule keep-awake periods
  - Trigger based on time or apps
  - Very reliable

- **KeepingYouAwake** (Free, Open Source)
  - Simpler alternative
  - Menu bar toggle

### Option 5: launchd (macOS Native - Most Reliable)

macOS prefers `launchd` over `cron` for scheduled tasks. It can wake the Mac from sleep!

I can help you convert to launchd if needed.

## Recommended Setup for Your Use Case

Since you need to run jobs during specific market hours (12:30 PM - 7:00 PM PT):

1. **Install Amphetamine** from Mac App Store (free)
2. **Create a trigger**: "Keep awake Mon-Fri, 12:25 PM - 7:15 PM"
3. **Keep laptop plugged in** during market hours
4. **Keep laptop open** (close lid = sleep on most Macs)

OR

1. **Use pmset schedule**: `sudo pmset repeat wake MTWRF 12:25:00`
2. **Adjust energy settings**: Prevent sleep when plugged in
3. **Keep laptop plugged in** during market hours

## Cron Schedule Details

Your current schedule (Monday-Friday, Pacific Time):
- 12:30 PM, 12:45 PM, 12:50 PM, 12:55 PM, 12:57 PM
- 1:00 PM, 1:03 PM, 1:05 PM, 1:08 PM, 1:10 PM, 1:12 PM, 1:30 PM
- 3:00 PM, 5:00 PM, 6:00 PM, 7:00 PM

Total: **16 runs per day** (Monday-Friday only)

## Troubleshooting

### Cron jobs not running?

1. **Check if cron has permissions** (macOS Ventura+):
   ```bash
   # System Settings → Privacy & Security → Full Disk Access
   # Add: /usr/sbin/cron
   ```

2. **Check logs**:
   ```bash
   tail -f logs/cron.log
   ```

3. **Test the command manually**:
   ```bash
   cd /Users/kailu/Desktop/Projects/ocr
   python3 download_chart.py --input chart_urls.txt
   ```

4. **Check if Mac was asleep**:
   ```bash
   pmset -g log | grep -i sleep
   ```

### Common Issues

- **"Operation not permitted"**: Grant Full Disk Access to cron
- **No output in logs**: Cron might not have permissions
- **Jobs skipped**: Mac was asleep during scheduled time

## Monitoring

View recent downloads:
```bash
ls -lt results/ | head -20
```

Check if cron is running:
```bash
ps aux | grep cron
```

View cron log:
```bash
tail -f logs/cron.log
```

## Alternative: Run on a Server

For 100% reliability, consider running this on:
- A Raspberry Pi (always-on, low power)
- A cloud server (AWS, DigitalOcean, etc.)
- A Mac Mini (if you have one)

This eliminates sleep issues entirely.
