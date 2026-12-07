#!/usr/bin/env bash
# Wipe the bot's database on the server (it is backed up, not deleted):
#     ~/krillion-bot/deploy/reset-db.sh            # empty database
#     ~/krillion-bot/deploy/reset-db.sh --rescan   # then re-read all history once
# To undo, stop the service and move the backup file back to krillion.sqlite3.
set -euo pipefail

TARGET=/home/krillion/krillion-bot
UNIT=krillion-bot.service
DB="$TARGET/krillion.sqlite3"

RESCAN=false
if [[ "${1:-}" == "--rescan" ]]; then
    RESCAN=true
elif [[ $# -gt 0 ]]; then
    echo "Usage: $0 [--rescan]" >&2
    exit 2
fi

read -r -p "Wipe all stored Krillion results in $DB? [y/N] " answer
if [[ "$answer" != "y" && "$answer" != "Y" ]]; then
    echo "Nothing changed."
    exit 0
fi

echo "==> Stopping the bot"
sudo systemctl stop "$UNIT"

if sudo test -f "$DB"; then
    BACKUP="$TARGET/krillion-backup-$(date +%Y%m%d-%H%M%S).sqlite3"
    sudo mv "$DB" "$BACKUP"
    echo "==> Database moved to $BACKUP"
else
    echo "==> No database found, starting fresh"
fi

if [[ "$RESCAN" == true ]]; then
    sudo -u krillion touch "$TARGET/RESCAN_ON_NEXT_START"
    echo "==> The bot will re-read all channel history once on start"
fi

echo "==> Starting the bot"
sudo systemctl start "$UNIT"
sleep 5
echo "Service is: $(systemctl is-active "$UNIT" || true)"
sudo journalctl -u "$UNIT" -n 20 --no-pager
