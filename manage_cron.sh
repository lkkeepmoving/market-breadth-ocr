#!/bin/bash
# Cron job management script for StockCharts downloads

show_help() {
    echo "========================================"
    echo "StockCharts Cron Job Manager"
    echo "========================================"
    echo ""
    echo "Usage: ./manage_cron.sh [command]"
    echo ""
    echo "Commands:"
    echo "  install    - Install cron jobs"
    echo "  status     - Show current cron jobs"
    echo "  cancel     - Remove all cron jobs"
    echo "  logs       - View recent logs"
    echo "  test       - Run a manual test"
    echo "  help       - Show this help"
    echo ""
}

install_cron() {
    echo "========================================"
    echo "Installing Cron Jobs"
    echo "========================================"

    if [ ! -f stockcharts_cron.txt ]; then
        echo "❌ Error: stockcharts_cron.txt not found"
        exit 1
    fi

    echo "📋 Installing cron jobs..."
    crontab stockcharts_cron.txt

    if [ $? -eq 0 ]; then
        echo "✅ Cron jobs installed successfully!"
        echo ""
        echo "Current schedule:"
        crontab -l | grep -v "^#" | grep -v "^$"
        echo ""
        echo "📂 Logs will be saved to: logs/cron.log"
        echo "🔧 Use './manage_cron.sh status' to verify"
        echo "🛑 Use './manage_cron.sh cancel' to remove"
    else
        echo "❌ Failed to install cron jobs"
        exit 1
    fi
}

show_status() {
    echo "========================================"
    echo "Current Cron Jobs"
    echo "========================================"

    if crontab -l >/dev/null 2>&1; then
        crontab -l
        echo ""
        echo "✅ Cron jobs are active"

        # Show next run time
        echo ""
        echo "📅 Next scheduled runs (today):"
        current_hour=$(date +%H)
        current_min=$(date +%M)
        crontab -l | grep -v "^#" | grep "download_chart.py" | while read line; do
            min=$(echo $line | awk '{print $1}')
            hour=$(echo $line | awk '{print $2}')
            if [ "$hour" -gt "$current_hour" ] || ([ "$hour" -eq "$current_hour" ] && [ "$min" -gt "$current_min" ]); then
                echo "  - $hour:$(printf '%02d' $min)"
            fi
        done | head -5
    else
        echo "❌ No cron jobs installed"
    fi
}

cancel_cron() {
    echo "========================================"
    echo "Cancel Cron Jobs"
    echo "========================================"

    if ! crontab -l >/dev/null 2>&1; then
        echo "ℹ️  No cron jobs are currently installed"
        exit 0
    fi

    echo "Current cron jobs:"
    crontab -l | grep -v "^#" | grep -v "^$"
    echo ""
    read -p "⚠️  Are you sure you want to remove ALL cron jobs? (yes/no): " confirm

    if [ "$confirm" = "yes" ] || [ "$confirm" = "y" ]; then
        crontab -r
        echo "✅ All cron jobs removed successfully"
        echo ""
        echo "ℹ️  To reinstall later, run: ./manage_cron.sh install"
    else
        echo "❌ Cancelled. Cron jobs remain active."
    fi
}

show_logs() {
    echo "========================================"
    echo "Recent Logs"
    echo "========================================"

    if [ -f logs/cron.log ]; then
        echo "Last 50 lines of logs/cron.log:"
        echo ""
        tail -50 logs/cron.log
        echo ""
        echo "📊 Use 'tail -f logs/cron.log' to watch live"
    else
        echo "❌ No log file found at logs/cron.log"
        echo "ℹ️  Logs will appear after the first cron job runs"
    fi
}

test_run() {
    echo "========================================"
    echo "Manual Test Run"
    echo "========================================"

    echo "Running download script manually..."
    echo ""
    python3 download_chart.py --input chart_urls.txt

    echo ""
    echo "✅ Test complete"
    echo "📂 Check results/ folder for downloaded files"
}

# Main script
case "${1:-help}" in
    install)
        install_cron
        ;;
    status)
        show_status
        ;;
    cancel)
        cancel_cron
        ;;
    logs)
        show_logs
        ;;
    test)
        test_run
        ;;
    help|--help|-h)
        show_help
        ;;
    *)
        echo "❌ Unknown command: $1"
        echo ""
        show_help
        exit 1
        ;;
esac
