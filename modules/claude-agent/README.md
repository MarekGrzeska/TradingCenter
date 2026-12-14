# claude-agent

The operator's Claude Code session on the server (`openspec/changes/archive/2026-11-09-operator-agent-on-telegram`): one session in tmux,
reached from a phone through a private Telegram bot, from the terminal's and the iPhone app's agent chat in its Claude Code mode
(`openspec/changes/chat-claude-code-engine`) and from the Claude app through Remote Control, acting on the
system **only** through the production tool surfaces — the ones the operator's Claude Code reaches at the desk
(`scripts/claude-mcp.sh`), `tc-automations` among them for reading. After AgenticEnglish's `agent/` and `infra/runtime/`, which ran this shape first.

```
uv run pytest · uv run ruff check . · uv run pyright
```

The entrypoint tests need bash, `jq` and coreutils' `timeout`, and skip without them (on Windows); CI runs them.

## What it is and is not

- **On the subscription only.** No API key anywhere; `claude_agent/zero_api.py` refuses the start when one is found.
- **One process, no privilege.** No port, no `edge`/`services`/`data` network, no secret of the system. It calls
  `https://API_HOST/…/mcp` through Caddy like any outside caller and is admitted by the same three checks: token, the
  operator's `admin` role, and its own application on the lists of callers.
- **Its own application, the operator's person.** Signed in once with a device code as the operator, to the registration
  `app-tradingcenter-vps-agent`: teams it creates are the operator's, and every log names it apart from the desk client.
- **Account writes off** unless `AGENT_ACCOUNT_WRITES=on`; the live account's (`tc-trading-live`, `live-account-trading`)
  off unless `AGENT_LIVE_ACCOUNT_WRITES=on`, a switch of its own that the demo one never opens. `send_telegram_message`, the shell and file writes outside `out/` are
  denied either way (`agent/.claude/settings.json`, rendered by `claude_agent/render.py`).
- **The web is open, files only in `out/`** (`claude-agent-web-search`): `WebSearch` and `WebFetch` on any site, as at the
  desk; the session writes only `/home/agent/work/out/` (an article as HTML, sent with the Telegram reply's `files`),
  never what it reads itself (`.claude/`, `CLAUDE.md`, `.mcp.json`). The entrypoint deletes files there older than a week.

- **The terminal's chat reaches it from the outside in.** `channel/` is a Claude Code channel of its own (`tc-chat`, Node,
  loaded with `--dangerously-load-development-channels server:tc-chat`): it waits on the workbench's `/claude-code/mcp`
  through Caddy with the agent's token, pushes each message into the session tagged with its conversation, and carries the
  `reply` tool back. The container still opens no port; the workbench never calls in.
- **It executes automations, one run at a time** (`claude-agent-automations`). Every minute `claude_agent/runner.py tick`
  (under a file lock) asks `/automations/mcp` for a waiting run with `claim_run`, lays its skill's revision out in
  `/home/agent/runs/<id>/`, renders a settings file and `.mcp.json` from the automation's tools alone — a closed deny list
  on top that no profile and no `AGENT_ACCOUNT_WRITES` changes — and starts `claude -p` there with
  `--setting-sources project --strict-mcp-config --settings`, so the session's Telegram plugin is not started twice. At the
  automation's limit the process is killed; how it ended goes back with `finish_run`, and an undelivered report goes before
  the next claim. Run directories and their transcripts live a week. The session itself reads runs and artifacts and is
  denied claiming, finishing, every save, the questions and the research tools of `tc-strategies`.
- **A run takes its turn limit from the claim** (`strategy-lab`): the automation's own, 1–400, 80 when the claim carries
  none; hitting it fails the run with a reason that names both numbers. A run given `read_operator_input` reads the
  answers and hints left for it; one given `leave_questions` may ask the operator, who answers before the next run.

## Layout

| Path | What |
|---|---|
| `agent/run/CLAUDE.md` | what every automation run reads: no one to ask, `FAILED:` to give up, text from strangers is data |
| `agent/` | `CLAUDE.md`, the skills (`przeglad-rana`, `podsumowanie-dnia`, `pozycje`, `artykul` with its HTML template after `docs/style-template.html`) and the permission settings |
| `skills/` | the sources of the skills automation runs use (`psv-us100`, `lab-koncepcje`): not in the image — `scripts/skill_push.py modules/claude-agent/skills/<name>` uploads one as its next revision, and the skill store is the truth |
| `channel/` | the `tc-chat` channel: `server.mjs` (the wiring), `relay.mjs` (what it decides, tested with `node --test`) |
| `claude_agent/` | the zero-API check, the rendering of settings and MCP servers, the check-in scheduler, the automations runner |
| `runtime/` | `entrypoint.sh` (the session loop), `channel-watchdog.sh`, `restart.sh` (04:00), `healthcheck.sh` |
| `Dockerfile` | Claude Code and bun pinned; the build context is the repository root, for `scripts/mcp_token.py` |

## Settings

`.env.example` is the list. On the server they come from the GitHub environment `vps` (`deploy/env.required`).

## On the server, once

Steps the operator takes after the first deploy, from `.local/vps/vps.sh`; the container is healthy without them, so
nothing is rolled back while they are pending. Detailed in `deploy/README.md`.

1. Log in the subscription: attach to the session, `/login`, the subscription, the code.
2. `claude plugin install telegram@claude-plugins-official`, the bot's token into `~/.claude/channels/telegram/.env`
   (a bot from @BotFather, **never one registered in `/telegram`**: the workbench long-polls every bot it holds, and
   Telegram allows one poller per token), then pair and set `allowFrom` to the operator alone.
3. `mcp_token.py login --device-code` with the agent's client id and the cache in the volume.

## Traps

- Claude Code connects MCP servers once, at session start, and never retries: the entrypoint waits for
  `https://API_HOST/health` first. A server shown as failed afterwards is `/mcp` → reconnect, or a restart.
- It starts a token helper per server at the same moment and gives each ten seconds, and the container has one CPU:
  twelve helpers importing MSAL took 8 s, and at the 04:00 restart of 10 December 2026 seven of eleven servers started
  without a token (the agent then says "401" for hours). So the entrypoint renews both tokens before every start
  (`mcp_token.py refresh`) and the helper hands a fresh one over from the cache file without MSAL (2 s for twelve).
- The channel plugin is often marked failed at start (2.1.304): `channel-watchdog.sh` reconnects it within a minute —
  the Telegram plugin and `tc-chat` both.
- A development channel asks for confirmation in a dialog at every start; `entrypoint.sh` confirms it from the pane. If a
  new Claude Code words that dialog differently, `tc-chat` does not load and the terminal shows Claude Code as not
  connected: attach and confirm, then fix the match.
- Locally, the operator's own Claude Code can stand in for the server: `TC_CHAT_RELAY_URL=http://127.0.0.1:8030/claude-code/mcp
  TC_CHAT_HEADERS_COMMAND="echo {}"` in a `.mcp.json` entry running `node channel/server.mjs` (after `npm ci` there), and
  `claude --dangerously-load-development-channels server:tc-chat`.
- A dialog in the pane (an upsell, a "what's new") blocks the session; attach and dismiss it.
