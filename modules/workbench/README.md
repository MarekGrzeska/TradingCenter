# workbench

The operator's conversation with a model, and the teams of agents they compose — **one
process over two schemas**.

They were two modules until 20 August 2026, and what separated them turned out to be mostly
the separation itself: twin tool clients, twin registries, twin providers, twin catalogues,
twelve settings that existed twice, and a whole third module — `teams-mcp` — whose only
reason to exist was that the conversation built teams at a neighbour's address. What is here
is the same behaviour with one process, one image and one App Service under it
(`openspec/changes/agent-and-teams-one-workbench`).

## The twelve packages, and the rule between them

| Package | What |
|---|---|
| `agent/` | the conversation: sessions, transcripts, streamed turns, the chart and drawing tools it owns — levels, zones, trend lines and time spans, each with an optional note (the drawing two also under `/chart-tools/mcp`, for the operator's Claude Code), and every model call priced at the moment it happens |
| `teams/` | teams as **data** — a graph the operator composes, versioned append-only, its runs, their cost, and the clock that fires a schedule |
| `teams_tools/` | the MCP tools that build and run a team by talking, reaching the teams routes in this same process — and, under `/team-tools/mcp`, the operator's own Claude Code, acting for the person on its token |
| `market_data/` | the candle archive, under `/market`: what the gateway saw and does not keep, its indicators, the candle stream (the one WebSocket this process serves), the largest table here, and twelve tools, all reading but `track_pairs` — its own README beside it |
| `polymarket_data/` | the prediction-market archive, under `/polymarket`, and the only door to Polymarket. Five of its tools **write** — the watch list and its groups, never a sample; removing an observation is REST-only |
| `social_data/` | the post archive and the news, under `/social`: what was said, when, and what a model made of it — and headlines from 15 RSS feeds with the delay each arrived with. The door to Truth Social and to those feeds; **nothing on the tool surface writes, and the one REST route that does only marks a headline to keep**; a reading is stamped with its model and overwritten, never versioned; no backfill |
| `telegram_gateway/` | the one door to Telegram, under `/telegram`: two tools (send, and who can be sent to), and bots and destinations that only the operator's `az` reaches. It remembers nothing it sent, and decides nobody is told — its own README beside it |
| `youtube_data/` | the YouTube archive, under `/youtube`: channels and topics the operator follows, their films, transcripts and what a model made of them. **Optional** — mounted only when `YOUTUBE_DATABASE_URL` is set; absent, the process runs without it |
| `alerts/` | who is told what, and when, under `/alerts`: the rules the operator sets (a value a read-only tool reports crossing a level, or an event another package announced), the clock that looks, delivery through the door to Telegram with its retries and caps, and a rule from a sentence a model drafts for the operator to check. **Optional** — mounted only when `ALERTS_DATABASE_URL` is set. Two read-only tools; **no tool writes a rule** — its own README beside it |
| `strategies/` | the strategy engine, under `/strategies`: strategies as **documents** in a formula language parsed and never executed, immutable revisions, and backtests run in a process of their own over the candle archive, reported without a verdict. **Optional** — mounted only when `STRATEGIES_DATABASE_URL` is set. Research only: **no road to an account**. Fourteen tools for the conversation — they save revisions, set labels and queue runs, never set costs — three that only read for the teams, `strategy_signal` among them, and — when the automations package is mounted — three for an automation's run that write only the run's own strategies within a budget per run — its own README beside it |
| `automations/` | skills and what the agent's work left, under `/automations`: skills as **immutable revisions** of `SKILL.md` and its text files, and **artifacts** — documents saved by a run or by the operator's agent, appended, never changed, checked to be self-contained and inert (no script, no frame, nothing fetched from the network), deleted by the operator alone — from the terminal or the iPhone app. A page may be sent as its body alone: the store wraps it in the house style (`automations/house.css`) and draws each `@@FIGn@@` as SVG from the candle archive, which the assembly hands over as a client of `/market` (`automations/candles.py`). **Optional** — mounted only when `AUTOMATIONS_DATABASE_URL` is set. Two tool servers: the one under `/automations/mcp` for the operator's Claude Code and the runner, and `conversation_mcp_server`, mounted nowhere and handed to the conversation (never to a team) — it searches artifacts and reads them as their words a page at a time, reads skills, automations and runs, and creates, updates, deletes and runs an automation — an update or a delete only of the version it read (`updated_at`) — with no skill or artifact write, no other delete and none of the runner's tools. Four lists beside the caller record: REST (the terminal and the iPhone app), **operator actions** (delete an artifact, run, cancel — the terminal and the iPhone app), **writers** (the terminal and Claude Code at the desk — never the agent on the server) and the **runner** (the agent on the server). A run may leave the operator up to five **questions**, each with a default answer and valid seven days, and its automation's next run reads the answers and the operator's **hints** (`questions.py`): marked taken when read, delivered only when that run completes. They are answered from the terminal and from the iPhone app as an operator action, without Face ID. Each run records the tools and the turn limit (1–400) it was claimed with, and a profile that writes strategies is never given the web |
| `workbench/` | the assembly: one settings read, one FastAPI, one lifespan, and `root_access.py`, the caller record of the routes no package owns |

**No package imports another; `workbench/` may import all of them and is the only place that may.** That is
the second form of "no module imports another module", and it is a test rather than an
understanding — `tests/test_layering.py` reads the imports and refuses. The first convenient
dependency gets written in a hurry, and a rule with no failing case is a preference.

## Two of everything that stayed two

- **Two databases**, `agent` and `teams`, migrated in the one lifespan under separate
  advisory-lock keys. Merging the data is a separate decision nobody has taken.
- **Two OpenAI keys**, so the cost of the team experiments shows up on its own line. That
  was always about the invoice and never about the process boundary.
- **Two model catalogues**, `AGENT_MODELS` and `TEAMS_MODELS`. Only the conversation has a
  default: every agent in a saved team revision names its own model.
- **One simulated model**, `AGENT_PROVIDER=sim`: the conversation answers from the scenario file in
  `AGENT_SIM_SCENARIO` instead of OpenAI, with real tools and no network (`agent/simulation.py`). The end-to-end
  stack runs on it; it is refused wherever `DATABASE_USER` is set. Teams always call OpenAI.

Everything else is one setting for the whole process — `workbench/config.py` is the only
code that reads the environment, and both surfaces' own `Settings` are built from it by
argument, with every validator they had.

## One tool server on a network, and seven sources that are not

The model can ask **market-data** for candles, coverage, indicators and levels mid-answer,
read *and move* the demo account through **trading-mcp** — positions, balance and working
orders on the reading side, orders sent, closed, amended and cancelled on the other — and
ask the **prediction-market archive** what a market prices an event at, of its archive or of
the provider live, the **post archive** what was said and what a model made of it, and send the operator a
**Telegram** message. At most sixteen calls per turn, a number in the code rather than a setting.
trading-mcp is configured and fails on its own: absent or unreachable, it costs the model its tools
and nothing else.

The three archives and the door to Telegram are not servers any more. Since
`one-process-per-security-boundary` each is a package of this process, mounted whole under
`/market`, `/polymarket`, `/social` and `/telegram` — and `/youtube`, only when its database is
configured — and its tools reach both registries as functions
(`workbench/local_tools.py`) — same names, descriptions, ceilings and refusals, no address, no
identity, no session. Five of the prediction-market archive's twelve tools write, and what they
write is a watch list and its groups, not an account; nothing on the post archive's four
writes at all. Nothing this system does on Polymarket touches money.

The post archive and the YouTube archive reach the door to Telegram through the gateway's own
application over `httpx.ASGITransport`, as this process
(`workbench/telegram_client.py`) — they say what kind of event it is, the operator's assignments in the terminal say who is told, and a purpose nobody hears is silence that works.

The **team tools** are the other source that is not on a network at all. They keep every
name, description, ceiling and refusal they had as a module; what went is the transport.
They still reach the teams routes through their own contract — `httpx.ASGITransport` on this
application — rather than calling `teams/store/`, because the owner filter, the revision
validation, the daily cost limit and the tool-catalogue check live in those routers, and a
tool reaching past them would be the access policy written a second time.

What travels with a tool call is the **operator's principal**, taken off the chat request
being served. Not their bearer token: a token needs an authenticator to mean anything, and
there is none between the conversation and the routes any more. The identity has already
been through one.

`trading-mcp`'s four writing tools are the reason two things here look different from the
rest of the module. Their trace is written **before** the call is sent and settled after it,
so a turn that dies mid-order still leaves the row — with the outcome recorded as `unknown`,
which is neither a failure nor an absence (`specs/agent-trading`). And nothing here caps an
order's size or counts orders: the account is a demo one, enforced by `trading-mcp` against
the gateway before it opens a port, and that is the guard rather than a number nobody can
raise.

## Claude Code on the server, as a mode of the conversation

`GET /models` ends with `claude-code` (`engine: "claude_code"`, `available` while its channel asks), and a session on it
sends nothing to OpenAI (`agent/claude_code.py`, `openspec/changes/chat-claude-code-engine`). The operator's message is
stored with `relay = 'pending'`; the agent's channel on the server takes it through `/claude-code/mcp` — a tool surface
behind the tool callers' list, the agent's application on it — and answers with `reply`, which lands in the transcript
and on the same SSE stream a turn of the API uses. A message nobody took within a minute is `expired` and never delivered;
each is handed over at most once. The database says what was delivered; the in-process `Relay` only wakes whoever waits,
which holds because this process runs one worker. Nothing is priced: the subscription has no rate per token.

**A conversation keeps the engine it was started on.** `SessionOut.engine` is read off the session's model, and
`PATCH /sessions/{id}` answers 409 to a model of the other engine: the two agents share no context, so a conversation
held by turns is one neither of them has seen whole. Changing between models of the API works as before.

## A team's memory

A team keeps notes between runs — `team_memories`, keyed by the **team** rather than by a
revision or a run, so what one run works out the next one can read whichever revision it
runs on. Inside the revision it would mint a definition per note, and two runs of "the same"
revision would stop being comparable, which is the reason a team would want to remember
anything at all.

Two tools, `memory_read` and `memory_write`, announced by **a source that is this process
itself** — no address, no identity, no session. It is the same shape as the team tools
above, on the other surface: those join the conversation's registry, this one joins the
teams registry beside `market-mcp`, `trading-mcp` and the two archives. Announcing them touches no database
(the descriptors are constants), which is what lets the save-time paths build a registry out
of settings alone and still publish the names; calling them needs the pool, and by then
there is a run. Which agent may read and which may write is the mechanism that was already
there: the names a definition assigns that agent. There is no new field and no second
permission system, so no saved revision had to be rewritten.

Entries are never updated. A correction is the next note, and the only deletion is the
operator's, one entry at a time through `GET`/`DELETE /teams/{id}/memory` — no tool handed
to an agent removes anything, which is deliberate: an agent that could delete would have a
way to wipe its own mistake out of the record. Three ceilings live in the code beside
`ROUND_CEILING` rather than in settings — note length (also a CHECK in migration 0008),
notes returned per read, notes written per run — because they bound the shape in which this
module hands anything to a model, and that is not the operator's budget to move.

## Steps beside agents

A revision may carry `steps` beside `agents`: nodes of the same graph that run a **recipe** from a closed catalogue in
`teams/steps/` instead of a model (`openspec/changes/archive/2026-11-09-team-deterministic-steps`, `docs/zespoly-kroki-deterministyczne.html`).
A step calls its recipe's tools through the run's own plan, so the account in every call, the trading limits, the trade
row written before an order and the `tool_calls` trace are the agents' machinery, not a second copy; it writes no usage
row. Its result is JSON (`decision`, `reason`, `summary`, …) that its successors read as a predecessor's work.

Two recipes. `strategy_execute` keeps the team's own position in line with `strategy_signal`: `decide()` is its whole
judgement, a pure function tested as a table. An order carries `trades.attempt_key` under a partial unique index, so one
signal bar is acted on at most once even by two runs at once. Its own position is the one a `place_order` row of the team
opened — `provider_order_id` is the position's id on capital.com (checked on the live account, 9 November 2026). Its
result carries `trade`: the fill price on entry, both prices and the money on exit — the balance's change, or the last
unrealised result marked `pnl_approximate` when the balance has not moved within three reads.
`telegram_report` tells that result on Telegram in one fixed shape, by no model (`compose()`, a table too), silent on
`no_action` and on a repeat of the same bar (`openspec/changes/archive/2026-11-15-step-telegram-report`).

An agent may carry a `fallback_notice`: when its model fails or a cost limit stops it, the run sends one fixed message
through the agent's own `send_telegram_message`. A used-up daily cost limit holds back the agents of a revision with
steps, not the run: steps cost nothing, and an exit must not wait for tomorrow's budget. The catalogue is
`GET /teams/step-recipes`; the team tools may set a team's demo account, never the live one.

## Who may reach what

`GET /me` answers any verified token with the person's roles. The door (`tc-entra-auth`, `workbench/edge.py`) refuses a
person with no role on every other route, and lets a `viewer` through only on `GET` under `/social` and `/polymarket` — never
a path with an `mcp` segment, which is how the conversation reaches the account. Every package not on that list is closed to
a viewer by omission. `tests/test_roles.py` freezes the `GET`s of the two archives: a new one fails until somebody has read it
as a read. Roles are Entra app roles, managed from the terminal's Users tab through Microsoft Graph with the admin's own
token; this process holds no credential that writes the directory.

## Route surface

Every path is where it was, except the two that collided. `GET /models` and `GET /usage`
existed on both surfaces with different answers, so the teams ones are `/teams/models` and
`/teams/usage` — and `/teams/step-recipes` beside them — registered before `/teams/{team_id}` — a path parameter matches a segment
before FastAPI reads it as an `int`, so order decides, and `tests/test_route_collisions.py`
asserts the behaviour rather than the order.

`POST /transcriptions` takes a voice message (multipart `file`, at most 8 MB) and answers its text, through OpenAI's
`AGENT_TRANSCRIBE_MODEL` (`gpt-transcribe`, languages `pl` and `en`) on `AGENT_OPENAI_API_KEY`. It opens no conversation
and stores nothing: the terminal and the iPhone send the text as an ordinary message, and the recording is gone with the
request (`openspec/changes/agent-voice-messages`).

## Packages it takes

`tc-runtime` (database, migrations, schema check, Easy Auth principal, `GET /models`, and the
response-field rule the teams document is built with), `tc-openai` (the streamed call) and
`tc-mcp-kit` (the upstream-refusal helper, the tool-schema slimmer, and the token each surface
presents to a tool server). All **build-time** path dependencies compiled into this module's
image — no module imports another module.

## Run

```bash
cp .env.example .env   # then fill in AGENT_OPENAI_API_KEY and TEAMS_OPENAI_API_KEY
uv run alembic -c alembic-agent.ini upgrade head
uv run alembic -c alembic-teams.ini upgrade head
uv run uvicorn workbench.app:app --reload --port 8030
```

Two ini files because one `alembic.ini` cannot name two `script_location`s. They exist for
running a chain by hand; the process builds its own configuration in memory and never reads
them.

Needs both databases: `../../compose.yaml` at the repo root starts a PostgreSQL on
`127.0.0.1:55432` (`./scripts/dev.sh` / `./scripts/dev.ps1` create `agent` and `teams`
inside it if they do not exist yet).

`alembic upgrade head` above is the local convenience, not the mechanism: **the process
migrates both of its databases at startup**, so running it by hand only saves the first
start a few seconds. Production has no step of its own at all — a merge to `main` leaves it
serving.

**The lifespan is all-or-nothing.** There is no mode where the conversation serves and the
teams catalogue reports itself unavailable: a half-state nobody exercises is worse than a
failure that shows, and the deploy probe reaches the process rather than the control plane,
so a process that answers is itself the proof that both chains are at head.

Two things hold that up. Each chain runs under its own Postgres advisory lock, so two
instances starting together produce one migration and one waiter rather than a race — and a
process waiting on one database never holds up the other. And they run as the module's
**own** identity, not the server administrator's, which means every table they create
belongs to the role that will read it. That was the half with no check on it before:
`prompt_revisions` was invisible to the app on 15 August 2026, reading as `permission
denied` rather than as a missing table.

`schema_version.py` still runs, immediately after each. It now catches the narrower pair the
migration cannot fix: an upgrade that reported success without arriving, and an image older
than the schema it found — the second being a rollback that moved the code back and left the
database where it was.

Needs no network tool server: each of the two `*_MCP_URL` settings
left unset means no tools from that one, and a server configured but not answering means
the same thing for that turn. Pointing any of them off loopback needs its own `*_SCOPE` set too — the process
refuses to start otherwise, the same way it refuses a remote database with no identity, and
the message names which server it is about. There is no setting for the team tools and there
cannot be: a source in this process has no address to leave unset.

## Deploy

One image, one App Service — and it is still called `app-tradingcenter-agent`. A name there
is an identity rather than a label: the managed identity takes it, `DATABASE_USER` *is* that
identity, and its application id sits on three allow-lists in two other modules. Renaming
buys a hostname and costs new roles in both databases plus three edits elsewhere
(`agent-and-teams-one-workbench/design.md`, D2).

One operator step, exactly once: that role must exist and own the schema in **both**
databases (`scripts/grant-schema-ownership.sql`). One App Service presents one identity, so
the `teams` database needs the role the `agent` database already had.

## Test

```bash
uv run pytest              # unit tests — anything needing a database skips without Docker
uv run pytest -m db        # integration, against two throwaway PostgreSQL containers
uv run ruff check .
uv run pyright
```

Three suites under `tests/`, one per package that has behaviour, and one shared
`conftest.py` — the Docker probe, `--run-live` and the environment a developer's machine has
were a byte-identical copy in two of them.

## Contract

FastAPI serves its own OpenAPI at `/openapi.json`. Each surface's document is generated into
the terminal by `pnpm contract:generate` — `python -m teams.openapi` and `python -m
agent.openapi`, each printing its own routers and prefixes rather than the whole process's —
and `contract:check` in CI fails the day either moves. The turn's event stream is the one
thing neither document describes; `stream.ts` in the terminal is written against `agent-chat`.
