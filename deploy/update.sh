#!/usr/bin/env bash
# Update the bot on the server from your own clone:
#     ~/krillion-bot/deploy/update.sh
# Pulls the latest code, copies it to the krillion user's folder (keeping its
# .env, venv and database), reinstalls, and restarts the service.
set -euo pipefail

SOURCE="$(cd "$(dirname "$0")/.." && pwd)"
TARGET=/home/krillion/krillion-bot
UNIT=krillion-bot.service

echo "==> Pulling latest code in $SOURCE"
git -C "$SOURCE" pull --ff-only

echo "==> Copying code to $TARGET"
tar -C "$SOURCE" \
    --exclude=.git --exclude=.venv --exclude=.env --exclude='*.sqlite3' \
    -cf - . | sudo tar -C "$TARGET" -xf -
sudo chown -R krillion:krillion "$TARGET"

echo "==> Installing"
sudo -u krillion "$TARGET/.venv/bin/pip" install --quiet -e "$TARGET"

if ! cmp -s "$TARGET/deploy/$UNIT" "/etc/systemd/system/$UNIT"; then
    echo "==> Service file changed, reloading systemd"
    sudo cp "$TARGET/deploy/$UNIT" "/etc/systemd/system/$UNIT"
    sudo systemctl daemon-reload
fi

echo "==> Restarting"
sudo systemctl restart "$UNIT"
sleep 3
echo "Service is: $(systemctl is-active "$UNIT" || true)"
sudo journalctl -u "$UNIT" -n 20 --no-pager
