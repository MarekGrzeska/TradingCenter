# CLAUDE.md

The map, and the traps that actually bite. Anything with another home gets a pointer here
rather than a copy — that is both why this file is short and why it stops drifting. It is a
cost paid in every session, so it has a ceiling with a test: `scripts/tests/test_guide_ceiling.py`.
Raising it is a deliberate edit of that line; history belongs in `docs/` and commit messages.

## What this is

A monorepo of **independent** modules. Every module runs standalone — its own entrypoint,
dependencies, tests and README — and modules cooperate only through a published contract
(HTTP/OpenAPI or MCP).

**One process per security boundary** — the load-bearing rule: a module is a process because it
has a rule of writing nobody else has, and at runtime it reaches another only through a published
contract, never through its package, its database or its identity. Inside a process, packages of
which none imports a neighbour, and one assembly that imports all of them — held by a test that
reads the imports. **Source may be shared at build time through `packages/`**, under three
conditions in `docs/architecture.md` ("What may be shared, and what may not"). If a change seems
to need something a package cannot give it, the change is wrong, not the rule.

| Where | What |
|---|---|
| `modules/capital-gateway` | capital.com: trading, deep history, live stream; the only door to the provider. Demo — and a second process from the same image on the live account (`CAPITAL_ENVIRONMENT=live`), account only, held to `LIVE_ORDER_LIMITS`. |
| `modules/workbench` | one process, eleven packages that never import each other: the conversation (`agent`), the teams (`teams`, `teams_tools`), three archives under `/market`, `/polymarket`, `/social`, the one door to Telegram under `/telegram`, the YouTube archive under `/youtube`, the rules that decide who is told what under `/alerts` and the strategy engine under `/strategies` (strategies as documents, backtests, never an order; a team gets only its three read tools, `strategy_signal` among them) and skills and artifacts under `/automations` — **those last four mounted only when `YOUTUBE_`/`ALERTS_`/`STRATEGIES_`/`AUTOMATIONS_DATABASE_URL` is set**. Six schemas (ten with all), three OpenAI keys. What each package may write: `modules/workbench/README.md`. Every package's tools reach the conversation as functions, not over MCP; over MCP — every `/…/mcp`, `/team-tools/mcp`, `/chart-tools/mcp` and `/claude-code/mcp` — only the operator's Claude Code (`TOOL_CALLER_APPLICATION_IDS`). |
| `modules/trading-mcp` | MCP tools over the gateway's demo account. Network transport only, two named callers: the workbench with the key, and the operator's Claude Code from outside under `/trading/mcp` with a *gateway* token. Environment checked against the gateway, not against a setting; a second instance (`EXPECTED_ENVIRONMENT=live`) under `/trading-live/mcp` fronts the live account. |
| `modules/claude-agent` | the operator's Claude Code in tmux on the server, reached from Telegram and from the terminal's/iPhone app's chat in Claude Code mode (its own channel waits on the workbench's `/claude-code/mcp`): the tool surfaces through Caddy like the desk client, as its own application with the operator's token; no port, no secret of the system, account writes off unless `AGENT_ACCOUNT_WRITES=on`. `modules/claude-agent/README.md`. |
| `modules/terminal` | React+TS · the operator's screen. Consumes the others, publishes nothing. Call it the **terminal**, never a "console" or "dashboard". |
| `modules/pocket` | React+TS · the archive on a phone, and a chat with the workbench beside it. A second consumer, sharing the terminal's generated contract and none of its code. |
| `modules/ios` | React Native (Expo) · the iPhone app: the chart (a WebView page on `packages/tc-chart`), the accounts (read-only, two writes behind Face ID), the agent, alerts and archives. Consumes the others, publishes nothing, **never places an order**; its own Entra registration. `modules/ios/README.md`. |
| `packages/tc-chart` | TypeScript source, the one package without `pyproject.toml`: the chart's drawing primitives, window arithmetic and candle merge, taken with `file:` by `modules/terminal` and the chart page of the iPhone app. `packages/tc-chart/README.md`. |
| `packages/tc-runtime` | database, migrations, schema check, the caller-access machinery, the OpenAPI response rule. |
| `packages/tc-mcp-kit` | caller identity both ways, the upstream-refusal helper, the tool-schema slimmer, mounting a FastMCP at `/mcp`. |
| `packages/tc-entra-auth` | the Entra token check in the process and `EdgeAuth`, for a server with no platform authenticator (`SERVER_MODE`; the gateway, trading-mcp and the workbench). `openspec/changes/move-from-azure-to-vps`. |
| `packages/tc-openai` | the streamed OpenAI call, with tools — taken only by the workbench. Duplication is measured by `scripts/measure-duplication.py`. |
| `deploy/` | the server: Compose (no port: 80/443 are the shared edge's, VpsEdge), tc-front's Caddyfile, Ansible, `deploy.sh` (the one command the deploy key runs), backups. `deploy/README.md`. |
| `infra/` | Terraform · Entra only — the two API audiences, the terminal's and pocket's registrations, CI's identity. State in Azure Storage (`infra/bootstrap/`, a separate root with local state). |
| `openspec/` · `docs/` | specs (the truth) and proposals · architecture and reference, true today. `docs/archive/` is the road, not the state. A new `docs/*.html` copies `docs/style-template.html`. |

In `modules/workbench` only `workbench/` — the assembly — imports the packages, mounting each former
module whole under its prefix (`workbench/assembly.py`); `tests/test_layering.py` generates the
forbidden map from its package list, so a tenth package is one entry there. Why `market-mcp`,
`teams-mcp` and five other modules no longer exist, and why `trading-mcp` still does:
`docs/architecture.md`, "The order path".

## Skills

Procedures live in `.claude/skills/`, paid for only when used: **`db-cost-check`** before anything
touches the database on a timer or per event · **`contract-sync`** after a contract changes ·
**`deploy-watch`** after a merge · **`prod-health`** when production is silent or slow ·
**`system-review`** every few weeks. `openspec-*` for changes.

## Commands

From the module directory; nothing at the repo root builds or tests everything. Every Python
module runs `uv run pytest` · `ruff check .` · `pyright`, the terminal and `pocket` `pnpm test` ·
`lint` · `typecheck` · `contract:check`. What differs is how to start it:

| Module | |
|---|---|
| `capital-gateway` | `uv run uvicorn capital_gateway.app:app --reload --port 8010` |
| `workbench` | `uv run alembic -c alembic-<chain>.ini upgrade head` for `market`, `agent`, `teams`, `polymarket`, `social`, `telegram` (the process runs all six itself, plus `youtube` and `alerts` when configured), then `uv run uvicorn workbench.app:app --reload --port 8030` |
| `trading-mcp` | `uv run python -m trading_mcp` (8060) · plus `uv run python scripts/contract.py check`, its snapshot of the gateway's OpenAPI |
| `terminal` | `pnpm dev` (5173) · `pnpm e2e`: Playwright on a stack of its own, no model paid (`modules/terminal/e2e/README.md`) |
| `pocket` | `pnpm dev` (5174) · `--host` is what a phone on the same Wi-Fi needs |
| `ios` | `pnpm test` · `typecheck` · `contract:check` (Jest; no port — Metro on 8081 only for `pnpm start`, locally) · `pnpm ios` needs Xcode |

- `uv run pytest` alone runs unit tests; anything needing a database **skips** without Docker.
- `-m db` — integration against a throwaway PostgreSQL (testcontainers). CI runs these.
- `-m live --run-live` — needs a real Capital demo session. **Never in CI.**
- `--run-live-trading` (gateway only) **writes**: it opens, amends and closes demo positions.

The whole stack: `./scripts/dev.sh` or `./scripts/dev.ps1`, thin wrappers over `scripts/dev.py`;
`uv run python scripts/dev.py --explain` prints start order, ports and why.

**Ports are fixed: 8010 gateway, 8030 workbench (REST, and each package's REST *and* `/mcp` under
its prefix), 8060 trading-mcp, 5173 terminal, 5174 pocket. 8020, 8040, 8050, 8070, 8080, 8090 and
8100 are nobody's** — a `.env` still pointing at one is a tool server that reads as down. 15173, 18030
and 55442 are the e2e stack's, so it runs beside the dev stack.

## Things that will bite you

**The dev database is the `compose.yaml` container**, on `127.0.0.1:55432`, started first by the
dev scripts — Docker is required to run the stack, not only to test it. Leaving `DATABASE_USER`
unset selects this local mode and narrows every database URL to loopback: a remote host is refused
at startup, by `dev.py` and `config.py` both. Production is the server's own PostgreSQL, reached by
name with each role's password — the host is in `PRIVATE_HOSTS`, the only other place a password URL is
allowed. The dev scripts create
each logical database and role themselves — `docker-entrypoint-initdb.d` only fires on an empty volume.

**Contracts are committed copies** — the terminal's and the pocket's generated TypeScript, and
trading-mcp's snapshot of the gateway's OpenAPI; CI fails on a stale one. After touching a
`contract.py`, an `openapi.py` or a gateway route, run the `contract-sync` skill. Why a **new
indicator** is not a contract change: `modules/workbench/market_data/README.md`.

**Env files are per-module and gitignored**; copy from `.env.example`, which is the list. The
workbench reads one `.env` and a prefix marks what is doubled on purpose — `AGENT_`/`TEAMS_DATABASE_URL`,
`_OPENAI_API_KEY` (teams bill on their own line), `_MODELS`, and `AGENT_DEFAULT_MODEL_ID` (no teams
twin: every agent names its own model) — or what is one package's own (`MARKET_`, `POLYMARKET_`,
`SOCIAL_`, `TELEGRAM_`). Everything else is one setting for the process, read only by
`workbench/config.py`; the gateway quartet (`GATEWAY_BASE_URL`, `_STREAM_URL`, `_API_KEY`, `_SCOPE`)
is the process's. A `.env` from before a fold carries settings read by nothing, or unprefixed ones
that refuse to start; `dev.py` names each at startup (`RETIRED_SETTINGS`).

**`TRADING_MCP_URL` is the one tool server on a network, and its *absence* is a working
configuration**: the conversation simply has no account tools — while a team whose agents were
*assigned* those tools refuses to run rather than answer without them. That asymmetry is the trap;
the symptom is the operator asking about positions and the agent saying it cannot see them.
Alerts have the same shape: with no rule in the terminal's Alerts tab (or no `ALERTS_DATABASE_URL`) the archives
collect and read as usual and nobody is told. The archives only say what they read; **who is told is a rule, not a setting**.

**Production's tool surfaces answer two outside clients, both the operator: Claude Code at the desk and the agent on the
server** (`operator-mcp-access`; `modules/claude-agent`, its own registration, delegated token) — the
registration `app-tradingcenter-claude-code`, the `admin` role, and a token from `scripts/mcp_token.py` run as
`headersHelper` (`scripts/claude-mcp.sh install`). The helper never signs in by itself (Claude Code gives it ten
seconds); when it refuses, Claude Code says "Dynamic Client Registration rejected (HTTP 401)" — that is
`mcp_token.py login`, not a dead server. Its writes to the account
leave no trace in the conversation's database — only `trading_mcp.trace` log lines. **The agent's Telegram bot is never
registered in `/telegram`**: the workbench long-polls every bot it holds, and two pollers on one token each lose half.

**The live account is two more containers, off unless `LIVE_TRADING=on`** (`live-account-trading`, Compose profile
`live`). Its gateway runs only on the server, on one `LIVE_ACCOUNT_ID`, and refuses an order outside `LIVE_ORDER_LIMITS`
before the provider; teams reach it by `trading.environment`, the conversation never. Pausing its capital.com API key is
the stop that needs no deploy.

**`trading-mcp` will not start on a wish.** `CAPITAL_GATEWAY_API_KEY` must be the gateway's own
`GATEWAY_API_KEY` — checked on every caller, loopback included — and it asks the gateway whether the
account is a demo one *before* it opens a port. Both dev scripts compare the two files and refuse up
front; otherwise the symptom is the whole stack going down with "a service exited".

**On the server the door is in the process, and the route decides what it asks for**
(`packages/tc-entra-auth`, `SERVER_MODE`). Caddy writes `X-TC-Edge` on every request from outside:
such a request needs a valid Entra token; one without the marker came from another service on the
internal network and needs the shared key (`GATEWAY_API_KEY`, which trading-mcp also checks). Either
way `EdgeAuth` removes whatever `X-MS-CLIENT-PRINCIPAL*` arrived and writes its own, so the caller
records read what they read behind Easy Auth. Locally there is no marker and no `SERVER_MODE`: the
key is the whole credential. **`/ws/stream` checks the key in its handler** and is not carried at the
edge at all; nothing outside calls it.

**Caller records authorize an application, not a person** — every package keeps its own
(`caller_access.py`), and the workbench's root routes keep one too (`workbench/root_access.py`). The
operator's `az` reaches only `/telegram`'s bots and destinations
(`TELEGRAM_REST_CALLER_APPLICATION_IDS`). Every list holds **application** ids from the token's
`azp`/`appid`, never `X-MS-CLIENT-PRINCIPAL-ID`, which names the signed-in *person* — measured by
deploying the opposite and refusing every request the terminal made. A package reading another's
REST goes through `tc_runtime.caller_access.in_process`, never through the door.

**Caller records say which application, the role says which person.** A guest of the tenant can sign in to the terminal's
registration, so `tc-entra-auth` also reads the token's `roles` (`admin` · `viewer`, Entra app roles on the workbench and the
gateway) and refuses a person with none, and a `viewer` anywhere but a `GET` under `/social` and `/polymarket`. Fail-closed:
**Terraform `apply` first** (it assigns the existing operator `admin`), then merge, or the operator is locked out.
`openspec/changes/archive/2026-11-09-admin-panel-users-and-roles`.

**Capital sessions coexist.** What constrains parallel work is the rate budget — 10 req/s counted
against the **account**, so two stacks starve each other. `modules/capital-gateway/README.md`.

**Terraform `apply` is the operator's job, never CI's** — applying would hand the CI principal
Entra directory write access. `infra/bootstrap/` keeps local state that *is* committed; its
storage-account keys are inert by design (`shared_access_key_enabled = false`). Don't "fix" that by rotating.

**Secrets live in the GitHub environment `vps`**, and `.env` on the server is rebuilt from them on
every deploy (`deploy/scripts/assemble_env.py`, names in `deploy/env.required`). A name missing there
stops the deploy before anything is sent. `deploy/scripts/fill-github-environment.sh` fills it.

## Migrations are never the operator's job

**Standing rule, for every schema this repository owns: a merge to `main` must leave production
serving.** No operator step between the merge and a working application. The deployment applies
`alembic upgrade head` against every database the module owns, itself, before the new image serves;
new tables are usable by the app's own role the moment they exist; and the deployment's check fails
when either did not happen — `deploy.sh` waits for every container to be healthy and puts the previous
images back otherwise; a check of "the container runs" is not enough (Azure reported `Running` over a
crash-looping container on 16 August 2026).

Each module does this in its own `lifespan`, under a Postgres advisory lock keyed per module (in the
workbench 8020, 8030, 8050, 8070, 8090, 8100, YouTube's 8110, alerts' 8120 and strategies' 8130 — the port each package used to have, then the next free number), with
its own identity. Reasoning: `openspec/changes/archive/…-modules-migrate-their-own-database`.

Each role owns its database from the start: `deploy/postgres/ensure-databases.sh` creates both on every
deploy, so there is no operator step left between a new database and its first migration.

## How much test is enough

Measured 19 August 2026: as many lines of test as of production code, ~18% with no assertion of
its own. These rules stop the fifth copy; they do not lower the bar (`docs/bilans-testow.html`).

1. **A domain rule is tested once, at the lowest layer that holds it.** Above it — HTTP, the tool
   surface, the view — one test that the state reaches the wire, not the whole matrix again.
2. **Don't test other people's libraries.** The exception is a *security* rule expressed through
   one: a credential in a URL, a missing TLS, a remote host without a user.
3. **No test of implementation.** Not `getsource`, `__mro__` or `signature`, not a private
   attribute, not a re-render count, not a regex over Tailwind classes.
4. **A CRUD view gets three tests**: happy path, one error, one refusal. Sort order is a unit test
   of the sorting function, never through the DOM; "the text appears" is not a test.
5. **A shared package is tested once, in `packages/`** — a consumer gets at most one integration
   test that the real pairing works. Twin files across the workbench's surfaces are one parameterised file.
6. **`@pytest.mark.db` only where the test reads or writes the database.** Input-validation
   permutations are unit tests.
7. **Setup belongs in a fixture, data in a builder.**
8. **No performance tests in the unit suite, and no character budget on a single description.** A
   ceiling belongs on an aggregate surface with headroom — the tool surface, this file.

None of this touches where a miss is silent corruption, a second position or a leaked secret rather
than a red CI: archive integrity, trading-mcp's write path, the demo guard and every refusal to
start, fail-closed authorization, secrets never reaching a response or a log, the Capital session's
one-login/one-retry, the workbench's layering and route-collision tests, migrations under their
lock, cost limits and the trading trace, and the contracts — trading-mcp's OpenAPI snapshot, the
terminal's wire↔domain mappers, the indicator golden file.

## Workflow

**First decide whether this is an OpenSpec change at all.** Open one when the work will change a
requirement (`openspec/specs/**`), a contract between modules (`market_data/contract.py`,
`capital_gateway/dtos.py`, the terminal's generated contract), infrastructure (`infra/**`), or
**an architectural rule this file calls load-bearing** — today: "one process per security
boundary", and the three conditions under which source may be shared at build time. Otherwise:
branch, tests, pull request. Bug fixes, behaviour-preserving refactors, UI adding no requirement,
documentation, CI and tooling all take that path. The test is mechanical — name the files the work will touch.

`/opsx:explore` · `/opsx:propose` · `/opsx:apply` · `/opsx:archive`, and
`openspec validate <change> --strict`.

**Only `proposal.md` is unconditional.** The others are written when there is something for them to
hold, and skipping one is a line in the proposal saying which and why. An archived change keeps three
artifacts: `scripts/trim-openspec-archive.sh` drops the delta specs and the ticked `tasks.md`, and
`--check` in CI catches the archive where it was not run.

**Language convention, and it is not the obvious one:** OpenSpec artifacts are **Polish prose**
with **English structure** — headers, `### Requirement:`, `#### Scenario:`, `**WHEN**`/`**THEN**`
and RFC 2119 keywords stay literal English because the CLI parses them; Polish "MUSI" does not
satisfy the validator. Everything else — code, comments, identifiers, commit messages, READMEs,
this file — stays **English**.

**Comments carry the reason, not the narration.** One saying what the name and the body already
say is deleted; an unreadable fragment is fixed with a name, a split or a simpler construction,
never with a paragraph beside it. A comment stays only for **why this and not the obvious
alternative**, a **library or platform trap**, or a **design decision** in one sentence. Two lines
is the ceiling; more is a document that landed in the wrong file.

## CI

`checks.yml` runs one job per module on every PR and push to `main`, **only for the modules the diff
can have broken** — a `changes` job works that out first; `live` tests stay out. Three jobs are not a
module: `scripts`, `infra` and `openspec`. Two pairings pull in a job you would not expect: anything
under `modules/workbench/` runs the terminal's job (`contract:check` over the generated contracts is
the check for those seams), and anything under `capital-gateway` runs trading-mcp's, which holds a
committed snapshot of the gateway's whole OpenAPI document.

**There is no branch protection on this repository** — a skipped job blocks nothing.

`deploy-vps.yml` deploys **after a green `checks` run of the same commit** (`workflow_run`), gated by
`scripts/deploy_gate.py`: it builds the three images and both front ends, sends the server `.env`,
its files and the built front ends over SSH, and `deploy.sh release` rolls back by itself if the new
containers are not healthy; `scripts/vps_probe.py` then asks the server and the public addresses.
After a merge the `deploy-watch` skill follows it. `workflow_dispatch` is the door around the gate.
`terraform.yml` plans on infra PRs; there is no apply in CI — everything left in `infra/` is Entra.

Parallel work: use `git worktree` rather than a second clone — but the dev database container, the
Capital session and the fixed ports are shared across worktrees, so only one agent at a time can run
the stack or touch migrations.
