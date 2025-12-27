#!/bin/bash
# Setup script for StockCharts automated downloads

echo "========================================"
echo "StockCharts Cron Job Setup"
echo "========================================"

# Check if cron is running (macOS)
if ! pgrep -x "cron" > /dev/null; then
    echo "⚠️  Warning: cron daemon may not be running on macOS"
    echo "   macOS uses launchd instead. Consider using launchd for better reliability."
fi

# Install crontab
echo ""
echo "Installing cron jobs..."
crontab stockcharts_cron.txt

if [ $? -eq 0 ]; then
    echo "✅ Cron jobs installed successfully!"
    echo ""
    echo "📋 Current crontab:"
    crontab -l
    echo ""
    echo "📂 Logs will be saved to: logs/cron.log"
    echo ""
    echo "⚙️  Management commands:"
    echo "   View crontab:   crontab -l"
    echo "   Edit crontab:   crontab -e"
    echo "   Remove crontab: crontab -r"
    echo "   View logs:      tail -f logs/cron.log"
else
    echo "❌ Failed to install cron jobs"
    exit 1
fi

echo ""
echo "⚠️  IMPORTANT: macOS Sleep Mode"
echo "   Cron jobs won't run if your Mac is asleep!"
echo "   See the setup guide for sleep prevention options."
