#!/usr/bin/env bash
# Deploy Morning Note to a Fly.io Sprite.
# Needs flyctl v0.5.34 or later, and `fly auth login` already done.
set -euo pipefail

ORG="${FLY_ORG:-dinesh-thangappan}"
SPRITE="${SPRITE_NAME:-morning-note}"
ROOT="$(cd "$(dirname "$0")" && pwd)"
REMOTE_DIR="/home/sprite/morning-note"
TZ_NAME="${MORNING_NOTE_TZ:-Asia/Dubai}"

if ! command -v fly >/dev/null 2>&1; then
  echo "Install flyctl first: curl -L https://fly.io/install.sh | sh"
  exit 1
fi

org_args=(-o "$ORG")

echo "Creating Sprite ${SPRITE} in ${ORG} if needed..."
if ! fly sprites list "${org_args[@]}" 2>/dev/null | grep -q "$SPRITE"; then
  fly sprites create "${org_args[@]}" --skip-console "$SPRITE"
fi

echo "Copying app files..."
tar -C "$ROOT" --exclude .git --exclude data --exclude __pycache__ -czf /tmp/morning-note.tgz .
fly sprites exec "${org_args[@]}" -s "$SPRITE" -- mkdir -p "$REMOTE_DIR"
fly sprites file push "${org_args[@]}" -s "$SPRITE" /tmp/morning-note.tgz /tmp/morning-note.tgz
fly sprites exec "${org_args[@]}" -s "$SPRITE" --timeout 2m -- \
  sh -lc "mkdir -p '$REMOTE_DIR' && tar -xzf /tmp/morning-note.tgz -C '$REMOTE_DIR'"

echo "Registering the http service on port 8080..."
fly sprites exec "${org_args[@]}" -s "$SPRITE" -- \
  sprite-env service register http --port 8080 --protocol http --cwd "$REMOTE_DIR" \
  --env "MORNING_NOTE_TZ=${TZ_NAME}" -- \
  python3 -m morning_note.server

echo "Making the URL public..."
fly sprites config update "${org_args[@]}" "$SPRITE" --url-auth public

echo "Keeping a single daily automation to save credit..."
for old in checkin-monday checkin-wednesday checkin-friday checkin-windows checkin-friday-close; do
  fly sprites automations delete "${org_args[@]}" "$SPRITE" "$old" --yes >/dev/null 2>&1 || true
done

fly sprites automations delete "${org_args[@]}" "$SPRITE" morning-journal --yes >/dev/null 2>&1 || true
fly sprites automations create "${org_args[@]}" "$SPRITE" morning-journal \
  --cron "0 7 * * *" --timezone "$TZ_NAME" \
  --exec --after sleep_if_woken --timeout 10m \
  -- /bin/sh -c "cd $REMOTE_DIR && python3 -m morning_note cycle"

echo
echo "Sprite URL:"
fly sprites url "${org_args[@]}" -s "$SPRITE" || fly sprites info "${org_args[@]}" -s "$SPRITE"
echo
echo "Connect Claude before the first live journal:"
echo "  Dashboard: organization -> Sprites -> Connectors -> Add connector"
echo "  Choose Claude (linked billing) or Anthropic (API key)."
echo "  Grant this Sprite access. Do not paste a key into the Sprite."
