# Morning Note

Morning Note is a small personal agent for Fly.io Hack-mas 2026. Each morning it reads a fictional person's messages from the day before and writes a short journal. The public page shows that journal, where each detail came from, and a few earlier days.

Under the journal there is a weekly check-in. Morning Note asks if Lina Park is okay at three times across the week. If she misses all three, it prepares a locked note for Jordan Park.

Every name, message, and journal in this project is made up.

## What it does

1. It wakes on a schedule, or when someone opens the page after the Sprite has been asleep.
2. It reads yesterday's sample WhatsApp, Instagram, and email messages.
3. It writes the journal with Claude through a Sprites connector. If that connector is missing, it writes a clearly labeled sample journal instead.
4. It saves the journal. Opening the page later shows the saved copy.
5. It runs the weekly check-in, and only after three misses locks a note for the family.

This is a working agent. It decides what to do, then does it.

## Cost

The Fly account for this demo has a small credit and no card, so the app stays cheap:

- Journals are saved on the Sprite disk.
- Opening the page does not call Claude.
- Writing the journal again is limited to once every 15 minutes, and at most 3 times a day.
- The Sprite sleeps when idle. One daily job wakes it at 7:00 Asia/Dubai.
- Claude calls use a short reply limit and a small model by default (`claude-haiku-4-5`).

## Run locally

Python 3.11 or newer is enough. There are no extra packages.

```bash
./run.sh
```

Then open [http://127.0.0.1:8080](http://127.0.0.1:8080).

If the Sprite connector is not available, the app still runs. The banner says the journal is a sample written without Claude.

Run tests:

```bash
python3 -m unittest discover -s tests -v
```

## Connector and settings for a Sprite

Use one of these Sprites connectors. The key stays in the Fly organization. The Sprite never holds it.

1. **Claude (linked billing)**  
   In the Fly dashboard, open your organization, then Sprites, then Connectors, then Add connector.  
   Pick Claude (linked billing). An Admin or Billing member of the Claude organization approves the link. The Claude organization must pay Anthropic directly.

2. **Anthropic (API key)**  
   On the same Connectors page, pick Anthropic and store an Anthropic API key there.

Then give this Sprite access. A connector with no access policy denies every Sprite. The name prefix `morning-note` is enough.

When the app starts, it looks for the gateway in this order:

1. `ANTHROPIC_BASE_URL`, `CLAUDE_GATEWAY_URL`, `SPRITES_CLAUDE_GATEWAY`, or `SPRITES_GATEWAY_URL`
2. `sprite-env connectors find claude` or `anthropic`
3. `http://sprite.internal/v1/gateway/list` on Sprites 2
4. `https://api.sprites.dev/v1/gateway/list` on Sprites 1

It then calls `POST {gateway_base_url}/v1/messages`. It does not send a real API key. If a library insists on a key, `ANTHROPIC_API_KEY=sprites` is only a placeholder.

Useful settings:

| Setting | Default | Purpose |
| --- | --- | --- |
| `PORT` | `8080` | HTTP port for the Sprite `http` service |
| `MORNING_NOTE_TZ` | `Asia/Dubai` | Journal and check-in clock |
| `MORNING_NOTE_HOUR` | `7` | Local hour for the morning write |
| `CLAUDE_MODEL` | `claude-haiku-4-5` | Model name sent through the connector |
| `CLAUDE_MAX_TOKENS` | `700` | Caps each journal call |
| `REGEN_COOLDOWN_SECONDS` | `900` | Wait between extra journal writes |
| `REGEN_DAILY_CAP` | `3` | Extra journal writes per day |
| `FAMILY_UNLOCK_CODE` | `cedar-wharf` | Sample code for the locked family note |

Do not put API keys in this repository.

## Deploy to a Sprite

Install flyctl v0.5.34 or later, then sign in:

```bash
curl -L https://fly.io/install.sh | sh
fly auth login
```

Create the Sprite, copy the app, register the `http` service, make the URL public, and add the daily schedule:

```bash
./deploy.sh
```

The script uses the Fly org `dinesh-thangappan` unless you set `FLY_ORG`.

The same steps by hand:

```bash
fly sprites create -o dinesh-thangappan --skip-console morning-note
fly sprites exec -o dinesh-thangappan -s morning-note -- mkdir -p /home/sprite/morning-note
# copy this repository into /home/sprite/morning-note
fly sprites exec -o dinesh-thangappan -s morning-note -- \
  sprite-env service register http --port 8080 --protocol http \
  --cwd /home/sprite/morning-note --env MORNING_NOTE_TZ=Asia/Dubai -- \
  python3 -m morning_note.server
fly sprites config update -o dinesh-thangappan morning-note --url-auth public
fly sprites url -o dinesh-thangappan -s morning-note
```

A service named `http` is the Sprite's main web server. It must listen on `0.0.0.0` and port `8080`. The URL stays private until `--url-auth public`.

Schedule the agent so a sleeping Sprite still wakes:

```bash
fly sprites automations create -o dinesh-thangappan morning-note morning-journal \
  --cron "0 7 * * *" --timezone Asia/Dubai \
  --exec --after sleep_if_woken --timeout 10m \
  -- /bin/sh -c "cd /home/sprite/morning-note && python3 -m morning_note cycle"
```

That one daily run writes the journal and updates the weekly check-in.

Inside the Sprite you can confirm the connector:

```bash
sprite-env connectors find claude
curl -sS http://sprite.internal/v1/gateway/list
```

## Trying the page

- The sample family code is `cedar-wharf`
- Use **Miss this check** three times to see the locked family note
- Use **I'm okay** on any check to keep that note from being prepared
- **Write it again** can only be used a few times a day

## Project layout

- `morning_note/` the agent, journal, check-in, connector, and web server
- `static/` the public page
- `tests/` journal, check-in, saved copies, connector, and rewrite limit tests
- `deploy.sh` Sprite deploy script
