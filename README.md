# Morning Note

Morning Note is a personal agent for Fly.io Hack-mas 2026. Each morning it reads a fictional person's sample messages from the day before and writes a short journal. A public page shows that journal, where each detail came from, and a few past days.

A small weekly demo sits under the journal. The agent asks if Lina Park is okay at three spread-out times. Only if all three checks are missed does it prepare a locked handover for Jordan Park.

Every name, message, and journal on this project is made-up sample data.

## What the agent does

1. Wakes on a schedule, or when the page is opened after sleep.
2. Reads yesterday's sample WhatsApp, Instagram, and email messages.
3. Writes a journal with Claude through a Sprites connector, or uses labeled offline sample mode if the connector is missing.
4. Saves the journal to disk. Later page views read that copy and do not call the model.
5. Runs the weekly check-in and, only after three misses, locks a family handover.

The agent decides and acts. It is not a static page.

## Cost

The Fly account for this demo has a small credit and no card. To keep spend tiny:

- Journals are cached on the Sprite disk.
- Opening the page never calls Claude.
- Manual rewrite is limited to once every 15 minutes, and at most 3 times a day.
- The Sprite sleeps when idle. One daily automation wakes it at 7:00 Asia/Dubai.
- Claude calls use a short token limit and a small model by default (`claude-haiku-4-5`).

## Run locally

Python 3.11 or newer is enough. There are no extra packages.

```bash
./run.sh
```

Then open [http://127.0.0.1:8080](http://127.0.0.1:8080).

Without a Sprites connector the app starts in **Offline sample mode**. The banner on the page says so. Journals are still written from the sample messages, cached, and shown with sources.

Run tests:

```bash
python3 -m unittest discover -s tests -v
```

## Connector and settings for a Sprite

Use one of these Sprites connectors. The key stays in the Fly organization. The Sprite never holds it.

1. **Claude (linked billing)**  
   Dashboard: your organization, then Sprites, then Connectors, then Add connector.  
   Pick Claude (linked billing). An Admin or Billing member of the Claude organization approves the link. The Claude organization must pay Anthropic directly.

2. **Anthropic (API key)**  
   Same Connectors page. Pick Anthropic and store an Anthropic API key there.

Then grant this Sprite access. A connector with no access policy denies every Sprite. Name prefix `morning-note` is enough.

At runtime the agent finds the gateway in this order:

1. `ANTHROPIC_BASE_URL`, `CLAUDE_GATEWAY_URL`, `SPRITES_CLAUDE_GATEWAY`, or `SPRITES_GATEWAY_URL`
2. `sprite-env connectors find claude` or `anthropic`
3. `http://sprite.internal/v1/gateway/list` on Sprites 2
4. `https://api.sprites.dev/v1/gateway/list` on Sprites 1

It then calls `POST {gateway_base_url}/v1/messages`. It does not send a real API key. Optional placeholder: `ANTHROPIC_API_KEY=sprites`.

Useful settings:

| Setting | Default | Purpose |
| --- | --- | --- |
| `PORT` | `8080` | HTTP port for the Sprite `http` service |
| `MORNING_NOTE_TZ` | `Asia/Dubai` | Journal and check-in clock |
| `MORNING_NOTE_HOUR` | `7` | Local hour for the morning write |
| `CLAUDE_MODEL` | `claude-haiku-4-5` | Model name sent through the connector |
| `CLAUDE_MAX_TOKENS` | `700` | Caps each journal call |
| `REGEN_COOLDOWN_SECONDS` | `900` | Wait between manual rewrites |
| `REGEN_DAILY_CAP` | `3` | Manual rewrites per day |
| `FAMILY_UNLOCK_CODE` | `cedar-wharf` | Sample code for the locked handover |

Do not put API keys in this repository.

## Deploy to a Sprite

Install flyctl v0.5.34 or later, then sign in:

```bash
curl -L https://fly.io/install.sh | sh
fly auth login
```

Create the Sprite, copy the app, register the `http` service, make the URL public, and add the schedule:

```bash
./deploy.sh
```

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

That one daily run writes the journal and updates the weekly check-in. Extra check-in automations are not needed.

Inside the Sprite you can confirm the connector:

```bash
sprite-env connectors find claude
curl -sS http://sprite.internal/v1/gateway/list
```

## Demo notes

- Sample family unlock code: `cedar-wharf`
- Use **Miss this check** three times to see the locked handover
- Use **I am okay** on any check to keep the handover from being prepared
- **Rewrite journal** is rate limited

## Project layout

- `morning_note/` agent, journal, check-in, connector, and web server
- `static/` public page
- `tests/` journal, check-in, cache, connector, and rate limit tests
- `deploy.sh` Sprite deploy script
