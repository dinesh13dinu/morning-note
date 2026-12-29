#!/usr/bin/env bash
# Deploy Morning Note to a Fly.io Sprite.
# Needs flyctl v0.5.34 or later, and `fly auth login` already done.
set -euo pipefail

ORG="${FLY_ORG:-}"
SPRITE="${SPRITE_NAME:-morning-note}"
ROOT="$(cd "$(dirname "$0")" && pwd)"
REMOTE_DIR="/home/sprite/morning-note"

if ! command -v fly >/dev/null 2>&1; then
  echo "Install flyctl first: curl -L https://fly.io/install.sh | sh"
  exit 1
fi

org_args=()
if [[ -n "$ORG" ]]; then
  org_args=(-o "$ORG")
fi

echo "Creating Sprite ${SPRITE} if needed..."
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
  sprite-env service register http --port 8080 --protocol http --cwd "$REMOTE_DIR" -- \
  python3 -m morning_note.server

echo "Making the URL public..."
fly sprites config update "${org_args[@]}" "$SPRITE" --url-auth public

echo "Scheduling the morning journal and weekly check-ins..."
fly sprites automations create "${org_args[@]}" "$SPRITE" morning-journal \
  --cron "0 7 * * *" --timezone America/Los_Angeles \
  --exec --after sleep_if_woken --timeout 10m \
  -- /bin/sh -c "cd $REMOTE_DIR && python3 -m morning_note cycle" || true

fly sprites automations create "${org_args[@]}" "$SPRITE" checkin-monday \
  --cron "0 10 * * 1" --timezone America/Los_Angeles \
  --exec --after sleep_if_woken --timeout 5m \
  -- /bin/sh -c "cd $REMOTE_DIR && python3 -m morning_note checkin" || true

fly sprites automations create "${org_args[@]}" "$SPRITE" checkin-wednesday \
  --cron "0 15 * * 3" --timezone America/Los_Angeles \
  --exec --after sleep_if_woken --timeout 5m \
  -- /bin/sh -c "cd $REMOTE_DIR && python3 -m morning_note checkin" || true

fly sprites automations create "${org_args[@]}" "$SPRITE" checkin-friday \
  --cron "0 19 * * 5" --timezone America/Los_Angeles \
  --exec --after sleep_if_woken --timeout 5m \
  -- /bin/sh -c "cd $REMOTE_DIR && python3 -m morning_note checkin" || true

fly sprites automations create "${org_args[@]}" "$SPRITE" checkin-windows \
  --cron "0 16,21 * * 1,3,5" --timezone America/Los_Angeles \
  --exec --after sleep_if_woken --timeout 5m \
  -- /bin/sh -c "cd $REMOTE_DIR && python3 -m morning_note checkin" || true

fly sprites automations create "${org_args[@]}" "$SPRITE" checkin-friday-close \
  --cron "5 1 * * 6" --timezone America/Los_Angeles \
  --exec --after sleep_if_woken --timeout 5m \
  -- /bin/sh -c "cd $REMOTE_DIR && python3 -m morning_note checkin" || true

echo
echo "Sprite URL:"
fly sprites url "${org_args[@]}" -s "$SPRITE" || fly sprites info "${org_args[@]}" -s "$SPRITE"
echo
echo "Connect Claude before the first live journal:"
echo "  Dashboard: organization -> Sprites -> Connectors -> Add connector"
echo "  Choose Claude (linked billing) or Anthropic (API key)."
echo "  Grant this Sprite access. Do not paste a key into the Sprite."
