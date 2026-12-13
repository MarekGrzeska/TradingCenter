# Architecture

## The shape

One repository, four processes, no shared runtime. A module is a directory under `modules/`
that runs on its own and publishes a contract, and it is a process because it has a rule of
writing nobody else has: the gateway is the only door to the provider, `trading-mcp` the only
thing that moves an account, and the `workbench` everything else — the conversation, the teams,
three archives and the door to Telegram, as packages of one process — and `claude-agent` the operator's own session, the one process holding no secret of the system ("The agent on the server"). Nothing imports across a process boundary at runtime; source may be
shared at build time through `packages/`, under the conditions in "What may be shared, and what
may not".

```
                  capital.com
                  (REST + WS)
                       │
                       ▼
        ┌──────────────────────────────┐
        │  capital-gateway  8010       │◀──────────────────────────┐
        │  trade · history · stream    │                           │
        └──────────────┬───────────────┘                           │ REST + key
                       │ HTTP + WebSocket, key + identity          │ (demo checked
                       ▼                                           │  before the port)
  ┌────────────────────────────────────────────────────┐   ┌───────┴────────┐
  │  workbench  8030  ·  app-tradingcenter-agent       │──▶│  trading-mcp   │
  │  workbench/ — the assembly, imports all the rest   │   │  8060 · /mcp   │
  │  agent · teams · teams_tools                       │   └────────────────┘
  │  market_data      /market      candles · /ws       │
  │  polymarket_data  /polymarket  the other archive   │──▶ Telegram
  │  social_data      /social      the post archive    │
  │  telegram_gateway /telegram    the door out        │
  │  alerts           /alerts      who is told what    │
  │  strategies       /strategies  backtests, no orders│
  │  ten databases · one identity · one door           │◀── OpenAI ×2
  └───────────┬───────────────────────────┬────────────┘
              │ REST + WS, the operator's │ REST, the operator's token
              ▼          token            ▼
          terminal  5173             pocket  5174
   tabs · agent panel             the archive on a phone · a chat
```

`terminal` and `pocket` are consumers, not peers: they publish no contract of their own and
nothing depends on them. The terminal reads market data through one interface with two
implementations behind it — candles and the live stream from the workbench's `/market`, the
instrument catalogue and the account from `capital-gateway` — composed into a single instance
the views never see through. The charts were not rewritten when the archive arrived, nor when
it changed address on 6 September 2026, which is the whole point of having had the interface
first. Its other reads are the workbench's own surfaces under their prefixes, one base URL and
one token audience for all of them since they are one process. The pocket reads the workbench
alone.

`capital-gateway` stays a process of its own because capital.com counts its rate limit against
the account rather than the process: a second client anywhere spends the same allowance twice,
so the gateway owns the only door to the provider and the archive refuses to start if its
upstream URLs point anywhere else. `trading-mcp` stays one because it is the only thing that
moves an account, with an identity of its own on a list of its own — "The order path" below has
the measurement. The door to Telegram was a process too, until the plan's memory said it had to
fold (stage 4, below).

**The candle archive serves two surfaces, not one.** `market_data/` publishes the REST contract
the terminal reads and, at `/market/mcp`, twelve tools (eleven reading, and `track_pairs` starting collection) handing the same archive on in a
different shape — a chart wants every candle, a model wants a summary, so the read comes out
reduced rather than proxied. Both are the same process reading the same functions: a tool and a
route are two consumers of one layer (`market_data/reads.py`), which is what stops a decision
like "collected beats computed" from being made twice. Those tools stood in a module of their own
until 19 August 2026, and what that module was made of turned out to be mostly the separation
itself; the archive itself stood in a module of its own until 6 September, and so did the other
two archives and the strategy platform — "One process per security boundary" below is that
story, with the numbers. The strategy platform has since been removed (`remove-strategy-platform`, October
2026) to be written again differently; the sections below that name it describe the road, not the state.

A gate in front of an application authorizes the **application**, so admitting a caller for
the tools would admit it to `POST /pairs` and `DELETE /pairs/{symbol}` as well. What
keeps a caller to its surface is each package's own record of caller against route
(`caller_access.py`), with a refusal test for every pair that has no business together — and a
path the record does not name is refused rather than passed. That record is what let the
packages share one process and one identity without sharing a rule of writing.

The conversation reaches OpenAI, the packages' tools as functions in the same process, and one
tool server over the network — the account. The network edge is the one thing in
this diagram with no committed copy of its contract anywhere. Every other arrow has one — the
terminal's six generated contracts, trading-mcp's snapshot of the gateway's document — because
HTTP does not describe itself at call time. MCP does: the tool names, descriptions and argument
schemas arrive in the same session that uses them, so there is no second copy to drift and
nothing to regenerate. The trade is that a tool added on the server's side reaches the model with
no review on the caller's side, which is safe exactly as long as the server's own specification
keeps saying what its tools may write.

**The terminal's token stopped being one token on 22 August 2026.** It had asked Entra for
`market-data`'s scope and presented that to the workbench and the gateway too — the gateway
accepting that audience as a third one was infrastructure bent to fit the client rather than
the client taught to ask. `polymarket-screen-opens-the-archive` spent the pre-authorizations that
had stood unused in `infra/entra.tf`: one `Identity` per audience off one MSAL session, so a
leaked token opens one module rather than four. Stage 3 took the count down again from the other
side: the archive's audience became the workbench's, because the archive became the workbench.

**The two surfaces of the workbench sit beside each other, not one under the other.** Same
edges out to OpenAI and the tools, a database each, a key each — and no import between them.
What differs is what they store. One keeps a conversation; the other keeps the *definition* of a
team — agents, their roles and the dependencies between them — as data in a revision that never
changes once written, so a run months apart from another can be compared against the same
definition rather than against a memory of it. They were two modules until 20 August 2026, and
what separated them turned out to be mostly the separation: twin tool clients, twin registries,
twin providers, twin catalogues, twelve settings that existed twice, and a whole third module —
`teams-mcp` — whose only reason to exist was that the conversation built teams at a neighbour's
address.

That merge is where the rule this repository is built on changed shape. It read "no module
imports another module", and the workbench needed a second form of it inside one process. Since
6 September 2026 the second form is the first: **one process per security boundary; inside it,
packages of which none imports a neighbour, and one assembly that imports all of them** —
`workbench/` — held by a test that reads the imports (`tests/test_layering.py`), not by an
understanding. The first convenient dependency is written in a hurry, and a rule with no failing
case is a preference. Between processes the old sentence holds unchanged.

## Where it runs

**Since 14 October 2026 the whole system is one server** (`openspec/changes/move-from-azure-to-vps`): Docker Compose
with Caddy (tc-front), the three processes and PostgreSQL 17 holding the eight databases (`deploy/`). Nothing of it
publishes a port: 80/443 and the certificates belong to the shared edge of every project on the machine (VpsEdge, its
own repository), which forwards this project's names to tc-front; the applications and the database sit on internal
networks, the database's with no route out. The boundary between
processes is unchanged — it is still one process per rule of writing, reached only through a contract — but what checks
a caller moved into the processes themselves: `packages/tc-entra-auth` verifies the Entra token of anything that came
through the edge, and takes the shared key from anything that came from another service, then writes the identity the
caller records already read. Entra stays for sign-in (the registrations in `infra/`); everything else Azure ran is gone.

Where the sections below speak of App Services, Easy Auth, managed identities or Application Insights, they describe the
road to here: the processes, packages and records are the same, the platform around them is not.

## The prediction-market archive

`polymarket-data` arrived on 22 August 2026 and is `market-data`'s shape rather than the
gateway's: one module, its own database, the REST contract the terminal reads and nine MCP
tools at `/mcp`, in one process. It is drawn apart from the diagram above because it touches
none of it — a different provider, a different kind of price, and no arrow to `capital-gateway`
at all.

```
                  polymarket.com
              gamma (metadata) + clob (prices)
                        │  public, no credential to present
                        ▼
        ┌──────────────────────────────┐
        │  polymarket-data             │
        │  archive · sampling · backfill│
        │  REST  ·  MCP tools at /mcp  │
        └──────┬───────────────┬───────┘
      events,  │               │  the same archive,
      history, │               │  reduced for a model
      changes  │               │  — and a watch list it may change
               │  ┌────────────┘
               ▼  ▼
          terminal   workbench
        (the tab,    (the third tool server)
         REST)
```

**Why there is no gateway in front of it**, when capital.com has one: that boundary is not
about being an upstream, it is about where reading stops and money starts. `trading-mcp`
exists so a write to the account has its own process, its own identity and its own demo
check — and `capital-gateway` exists because capital.com counts a rate budget against the
*account*, so a second client anywhere spends the same allowance twice. Neither holds here.
Polymarket's two surfaces are public, need no credential, and this system buys and sells
nothing on them. A second application would cost an App Service, an identity and a deploy
with no argument for it. If that ever changes — if anything here starts trading there — the
gateway/tools boundary is drawn then, and drawn for the reason it exists.

**The two surfaces have two callers, and that is enforced twice.** The workbench presents a
managed identity and reaches `/mcp`; the terminal presents the operator's own token and
reaches the REST contract. Neither reaches the other's, and the platform's gate cannot draw
that line — it authorizes an application, not a route — so the module keeps the record
itself (`polymarket_data/caller_access.py`). The line does not fall between reading and
writing, because the tool caller writes the watch list by design. It falls at **removing
collected history**, which is REST-only and is the one act here nobody can undo.

**Why it is not a widening of `market-data`.** A prediction market is not an instrument, its
price is not a candle, and its provider is not capital.com. `market-data`'s only door to the
outside is the gateway, and that is the property that keeps the candle archive's integrity
answerable; hanging a second provider off it would cost exactly that.

The two surfaces divide the same way the archive's do, and the division is sharper here
because **five of the twelve tools write**. What they write is the list of observations and how
it is grouped — the same thing an operator clicks — so the rule `market-data-tools` states outright ("the set
only reads") is deliberately not inherited, and is named in the specification rather than
left to be discovered in the code. The line that *is* hard sits elsewhere and is the one the
caller record enforces: **no tool deletes collected history.** That is a REST route, and the
one act in the module nobody can undo.

## The post archive

`social-data` arrived on 31 August 2026 with the same shape again — one module, its own
database, a REST contract two front ends read and four MCP tools at `/mcp` — and one addition
the two archives before it do not have: it keeps **what a model made of** each row beside the
row.

```
                  a public feed
              (trumpstruth.org, one source of several to come)
                        │  public, no credential to present
                        ▼
        ┌──────────────────────────────┐
        │  social-data                 │
        │  collect · translate · score │
        │  REST  ·  MCP tools at /mcp  │
        └──────┬───────────────┬───────┘
      posts,   │               │  the same posts, reduced for
      state    │               │  a model — excerpt, then the text
               │  ┌────────────┘
               ▼  ▼
     terminal · pocket   workbench
       (the tab and       (the fourth tool server)
        the phone screen)
```

**The reading is stored, not decided at question time**, and that is the decision the module
turns on. A score computed when somebody asks cannot be filtered on, gives two answers to the
same sentence in two conversations, and is paid for per question rather than once per post. So
the module holds it — stamped with the model and the moment, which is what makes it a fact
about what a model said rather than an opinion the module has. Re-reading overwrites: the
history here is the post, and nobody reconstructs what a model thought last week about a post
from last month. The judgement that stays the workbench's is the other one — whether any of it
changes a position.

**Nothing on the tool surface writes, and on REST one route does: `PUT /news/keep`.** It marks a
headline to survive the 28-day retention and changes nothing else — the exception is named in
`social-data-api`, not slipped in. `polymarket-data` publishes writing tools because it has
a list of observations an operator curates and a model may add to; here the source is collected
whole and there is nothing to add. The caller record (`social_data/caller_access.py`) still
splits the two surfaces for the reason it does there: the platform authorizes an application,
not a route.

**The archive starts where it started.** The feed answers questions about the past, so a
backfill was available and was not taken: `collecting_since` is written once, and an archive
that begins at a known moment is worth more than one beginning wherever the first pass reached.

## The door out

`telegram-gateway` arrived on 31 August 2026 as a module, and is the first thing here whose effect is
**outside** this system. Everything before it collects, decides or shows; this one makes a phone
buzz. Since stage 4 it is `telegram_gateway/`, a package under `/telegram` — the drawing below is its
callers before that, and the only change is that every arrow into it is in-process now but the operator's.

```
   workbench            social-data          strategy
   (the fifth tool       (a post over          (a decision
    server, /mcp)         its threshold)        that changed)
        │                     │                    │
        │  a model sends      │  REST, managed identity
        ▼                     ▼                    ▼
        ┌──────────────────────────────────────────────┐
        │  telegram-gateway                            │
        │  send · destinations · bots                  │
        │  REST  ·  two MCP tools at /mcp              │
        └───────┬──────────────────────────┬───────────┘
       bot API  │                          │  MTProto, only for
       (sending)│                          │  the creator bot
                ▼                          ▼
             Telegram                  @BotFather
```

**It remembers nothing it sent**, and that is the decision the module turns on. There is no queue,
no retry and no message table: a caller gets Telegram's own answer and decides what to do with it.
The price is real and is paid in the callers — `social-data` and `strategy` each keep an *already
told* marker of their own, written **after** a success, so a failed send leaves no marker and the
next pass tries again. That absence is the whole retry mechanism this system has. The alternative,
an idempotency key with a lifetime, is a message history under a worse name.

**Two surfaces of Telegram, and only one of them can create a bot.** The bot API is stateless and
authorised by a token; creating a bot means talking to @BotFather, which is an ordinary bot on a
chat, and only a *user account* may talk to a bot. So half this module needs a personal Telegram
session — and the absence of that session is a working configuration, in the shape
`MARKET_MCP_URL` set: without it the module sends and refuses to create, naming what is missing.
Sending never travels the account session even where one is configured: a notification sent as the
operator is indistinguishable from one the operator wrote, and it spends a private account's
budget.

**A model may send and may not create or bind.** The tool surface publishes two tools; creating a
bot, deleting one and binding a destination are REST-only. It is the line `polymarket-data` drew
around deleting history, one step further out: a message can be taken back by saying the next
thing, and a bot created outlives the conversation that asked for it — and still counts against
the account's ceiling of twenty.

**A destination is a name, not a chat id.** The caller writes to `operator-primary`. Taking a
`chat_id` per caller would be simpler by one table and would put the same number in three `.env`
files, all invalidated the day the bot is replaced. The name survives that; the number does not.
A bot cannot open a conversation, so the name becomes an address only when a person taps
`t.me/<bot>?start=<nonce>` — one tap, and it cannot be reduced to zero.

## One process per security boundary

Stage 2 of `one-process-per-security-boundary` landed on 5 September 2026, and the three
sections above describe three *packages* now, not three modules. Each keeps everything it
had — its database and migration chain, its REST contract, its `/mcp`, its caller record, its
loop and its heartbeat — and lost exactly one thing: its own process. The workbench mounts
each whole under a prefix and enters its `serving` from its own lifespan, because a mounted
application's lifespan never runs; the tools each published reach the conversation and the
teams as functions, so `POLYMARKET_MCP_URL`, `SOCIAL_MCP_URL` and `STRATEGY_MCP_URL` no
longer exist.

```
   ┌───────────────────────── app-tradingcenter-agent ─────────────────────────┐
   │  workbench/  — the assembly, the only package that imports the others     │
   │  agent  ·  teams  ·  teams_tools                                          │
   │  market_data      under /market        (capital-gateway, lock key 8020)   │
   │  polymarket_data  under /polymarket    (Polymarket, lock key 8070)        │
   │  social_data      under /social        (Truth Social, lock key 8090)      │
   │  strategy         under /strategy      (the archive in-process, key 8080) │
   │  six databases, one identity, one Easy Auth registration                  │
   └───────────────────────────────────────────────────────────────────────────┘
        │ /mcp, managed identity              │ REST + key, the same identity
        ▼                                     ▼
    trading-mcp                          capital-gateway
```

**Stage 3, 5 September 2026: the candle archive joined.** `market-data` was the last module with a
database outside the workbench, and the one every other package read. It is `market_data/` now,
mounted whole under `/market`: the REST contract, the twelve tools, and `/market/ws/candles` — the
one WebSocket this process serves, outside Easy Auth and behind the archive's own one-time ticket,
which is why the App Service has `websockets_enabled` now. The gateway quartet became the process's
settings, `MARKET_MCP_URL` went the way of the other four, and the terminal asks for the workbench's
scope where it asked for the archive's. The strategy platform stopped reaching the archive over
HTTP the same day (3b): it is handed a client over the archive's own application
(`workbench/archive_client.py`, `httpx.ASGITransport`), and the request names *this process* on the
ASGI scope — `tc_runtime.caller_access.in_process`, a key no header from the network can set — so
the archive's route record admits it without an application id, a token, or a hop through the
platform's door to reach itself. The alternative, the workbench on its own `allowed_applications`,
is a cycle Terraform refuses to plan.

The rule between packages is the module rule in a second form: none of them imports another,
and `workbench/` alone imports all of them — `tests/test_layering.py` reads the imports and
refuses. What is *shared* is the process and its identity: one App Service, one managed
identity on every caller list, one Easy Auth registration, one door to Telegram for both callers
that notify. What is *not* shared is any of the data: seven databases, seven chains, seven
advisory-lock keys that are the ports the packages used to listen on.

Three things were measured on the way and are worth keeping. The working set of the whole
process with all three packages inside is 357–375 MB, against 393 + 290 + 273 + 263 MB for the
four App Services it replaced. The loop metrics of a mounted package reach Application Insights
only if the *host* configures telemetry — the packages stopped exporting the minute their own
processes went, and both loop alerts sat without data until the workbench called
`telemetry.configure` (#248). And a caller record written for an application alone reads the
path *within* its mount, or every route under the prefix is refused — Starlette leaves the
prefix in `path` and puts it in `root_path` (#249); local runs, with the requirement off, never
show either.

**Gate 3 and the hour on B2, 6 September 2026.** Four App Services on the plan from ~04:20 UTC; the
workbench served `/market` from ~13:00, after nine hours in which the host's role had ownership of
`market_data` and no `CONNECT` to it — the ownership script grants schema and objects, and a database
changing hands needs the grant separately (`scripts/grant-schema-ownership.sql` carries the note).
With four processes the working set of the workbench was 377–409 MB and the plan read 48–49% on B3.
The hour on B2 (20:45–21:50 UTC, a Sunday with BTC the only open market): `MemoryPercentage` 79–83%,
no restart, 148 seconds until all four answered after the tier change. Below the 85% the plan had set,
so B2 stays, `sku_name` reads it since 5.1, and stage 4 — telegram-gateway into the host — was written
and skipped. A week with open markets is what the plan's alert at 92% is still watching.

**Stage 4, 23 September 2026: the door to Telegram joined.** The week that followed read steady peaks of
86–90% — but it was also the week the database ran out of CPU credits, and queued requests weigh on
memory. After the database was fixed the peaks sat at 84%, touching 85% only while a deploy ran two
containers side by side. On that borderline the operator chose to fold: one App Service, one Easy Auth
registration, one identity and ~230 MB fewer. The post archive and the strategy platform (since removed) reach
`POST /telegram/messages` the way the platform reaches the archive (`workbench/telegram_client.py`), and
the operator's `az` — the one caller that is a person — is admitted to the whole workbench by Easy
Auth and answered by `/telegram`'s bots and destinations alone: the root routes keep a caller record
of their own since that day (`workbench/root_access.py`). Folding also found a leak: the standalone
module never installed its own redaction filter, and `httpx` had logged 61 027 request lines with a
whole bot token to Application Insights. The package installs it in `serving`, and the host quiets
`httpx` besides.

## Who is calling, and as what

Two questions, answered in two places. *Which application* is the caller records' (`caller_access.py` in every package, the
workbench's `root_access.py`): they hold application ids from `azp`/`appid`. *Which person, and as what* is the door's
(`tc-entra-auth`): the token's `roles` claim, an Entra app role on the workbench's and the gateway's registration. The split
exists because the terminal and the pocket are public single-page clients: any guest of the tenant can sign in to either and get
a token whose application is on the list. A person with no role is refused on every route but `GET /me`; a `viewer` reads
under `/social` and `/polymarket` and nothing else — the conversation's tools reach the account, so the agent is closed to them
whole. The roles are managed in the directory through Microsoft Graph by the terminal's Users tab, with the admin's own
delegated token: no process of this system holds a credential that writes the directory, which is what keeps this from being a
new security boundary. A role change reaches a person when their token next renews. (`openspec/changes/archive/2026-11-09-admin-panel-users-and-roles`.)

## The agent on the server

`claude-agent` is the fourth process (`openspec/changes/archive/2026-11-09-operator-agent-on-telegram`): the operator's Claude Code in one tmux
session, on the subscription, reached from a phone through a Telegram bot of its own. It is a process because its rule is
the opposite of the others' — it holds a subscription login and a bot token and **no secret of the system** — and it reaches
the system exactly the way the operator's Claude Code at the desk does: `https://API_HOST/…/mcp` through Caddy, with an Entra
token. No port, no `edge`, `services` or `data`; a network of its own with a way out and nothing of this project on it.

The token is the operator's, delegated, issued to the registration `app-tradingcenter-vps-agent` after a device-code sign-in.
Delegated rather than an application token, because the team tools own what they create by the token's `oid`: an
application's `oid` would hand the agent a catalogue of its own, invisible in the terminal. Its own registration, so the two
caller lists that admit it (`TOOL_CALLER_APPLICATION_IDS`, `EXTERNAL_CALLER_APPLICATION_IDS`) and every `trading_mcp.trace`
line name it apart from the desk client — and dropping it from those lists closes every surface to it without a new image.
Its bot is never one of `/telegram`'s: the workbench long-polls every bot it holds, and Telegram allows one poller per token.

## The order path

The workbench's teams surface has one more edge than the diagram above draws, and it is
drawn apart because the picture is a straight line while the read path is a fan — folding it
in would cross three arrows to say something simpler than any of them:

```
        ┌──────────────────────────────┐
        │  capital-gateway             │  the only door to the provider,
        │  trade · history · stream    │  for orders as much as for candles
        └──────────────▲───────────────┘
                       │ HTTP · caller key on every request, loopback included
                       │ demo confirmed by asking, not by configuration
        ┌──────────────┴───────────────┐
        │  trading-mcp                 │
        │  MCP tools · account · orders│
        └──────────────▲───────────────┘
                       │ MCP (streamable HTTP) · two named callers
        ┌──────────────┴───────────────┐
        │  workbench (teams surface)   │   and, from outside under `/trading/mcp`,
        └──────────────────────────────┘   the operator's Claude Code
```

The second caller came on 26 October 2026 (`operator-mcp-access`): the operator's own Claude Code, through the edge, with
an Entra token for the **gateway's** API issued to `app-tradingcenter-claude-code`, for an `admin`. The list is still a
list — `EXTERNAL_CALLER_APPLICATION_IDS`, checked by the door (`EdgeConfig.token_applications`) — and the workbench still
comes with the key over the internal network. What the outside caller does not get is the conversation's trace in a
database: its writes are two log lines each in `trading_mcp.trace`, before and after.

Since 7 November 2026 (`live-account-trading`) the path exists twice: the same two images run a second time as
`gateway-live` and `trading-mcp-live`, in the Compose profile `live`. The gateway is told `CAPITAL_ENVIRONMENT=live`
rather than left to infer it from an address, runs only on the server, stands on one account and refuses an order
outside its per-symbol size limits before the provider sees it; the tool server expects `live` and does not start in
front of anything else. Callers: the operator's Claude Code and the agent under `/trading-live/mcp`, the teams whose
revision says `trading.environment: live`, and the terminal for reading and closing everything (`/live/*` on the gateway
host). The conversation is none of them. On the network the workbench reaches the live tool server (`live-tools`) and
never the live gateway (`live-core`), because the tool server shows its callers the same key it shows the gateway.

A module of its own rather than a switch on something that reads. The archive's tools stay
read-only to the letter, and the tool server that writes is a separate deployable with a
separate identity, so "which module may move the account" is answered by a list of callers
rather than by a flag inside a process that also serves candles.

### Why it stays that way — decided 20 August 2026, by measurement

Two tool servers stopped being modules a day apart: `market-mcp` mounted as `/mcp` inside
`market-data` on 19 August 2026, and `teams-mcp` dissolved into the workbench as a function
call on the 20th. Both paid. `trading-mcp` was put to the same question and the answer came
out the other way, so the reason is written here rather than left as "proxy by principle" —
the arithmetic is in `docs/rachunek-po-refactorze.html`, card C.

The line count is close to a wash: the fold deletes ~790 hand-written lines of scaffolding
and writes back ~570, because Easy Auth authorizes an application and not a path, so the
gateway would need the route-by-route record `market-data` had to write for exactly this
reason (`caller_access.py`, 221 lines and 348 of tests on the day it landed). The fold
that justified this direction ran 1 260 out against 569 back. This one is near one to one.

What decides it is three things no line count shows.

**~~The probe dies and nothing replaces it.~~ — withdrawn on 20 August 2026, the same day it
was written.** The argument had two halves. The first stands: `trading-mcp` refuses to open a
port until the gateway has told it the account is a demo one, so its `/health` 200 proves it
reached the gateway, with the shared key, and was believed — the most a probe proves anywhere
here. The second was false. The gateway was said to be unprobeable, its `ip_restriction`
admitting only the service plan's own outbound addresses; **there is no such restriction, on this
app or on any other in the resource group.** `az webapp config access-restriction show` answers
`Allow` / "Allow all" for all four, `ip_restriction` appears nowhere in `infra/`, and the
gateway's `/` answered a laptop on the first try. `deploy-gateway.yml` probes it now, so the fold
would not have taken a probe away from anything. Read this argument as one point about
`trading-mcp`'s own probe, not as two.

**The demo guard stops being two answers.** The gateway derives its environment from the
host it is bound to and refuses to start elsewhere; `trading-mcp` refuses to listen until
it has read that answer over the wire. In one process the second collapses into the first.

**A fault in a tool would take the archive's feed with it.** `market-data` fills every
candle through the gateway. Today a crash in an order tool kills a process nothing else
depends on. The two folds that worked had the opposite shape — the tools moved into the
module they already could not survive without.

One premise of the question was wrong, and it argues the other way, so it is recorded too —
and it was wrong by more than the day's correction assumed. The gateway was described as sitting
behind "a list of two addresses"; the correction written here first said it sits behind one list
of the *plan's* addresses. It sits behind no list at all. Every caller that knows the hostname
reaches it, and the one thing holding the workbench out — or anybody else — is that they do not
hold `GATEWAY_API_KEY`. So the fold would not open a closed network boundary — it would
change which credential closes it, from a static key two apps share to an enumerated list
of named applications. That is the better mechanism, and it is available to the gateway
**without** the fold. Whether to give it one is a separate question, and an infrastructure
change, so it goes through a proposal on its own merits.

The rule that comes out of the measurement is narrower than the one it replaces, and it is
mechanical enough to apply to the next tool server without measuring again: **a tool server
standing in front of the owner of its own data folds into it; a tool server standing in
front of a different security boundary does not.** `market-mcp` and `teams-mcp` were the
first kind. `trading-mcp` is the second — the gateway is not the owner of the account, it
is the only door to a provider that owns it, and the whole point of a second module here is
that the door and the list of who may knock are not the same artifact.

**One more, and it points the other way — and it is no longer a network edge at all.** The
tools that build and correct a team from the chat put the *catalogue* behind MCP, and they
live inside the workbench:

```
        ┌───────────────────────────────────────────────┐
        │  workbench                                    │
        │                                               │
        │   conversation ──▶ team tools ──▶ teams routes│
        │                    (MCP names,    (owner filter,
        │                     ceilings,      limits,     │
        │                     refusals)      validation) │
        │                        │                      │
        │                        └─ ASGI, no socket ─────┤
        │      the operator's principal travels with it, │
        │      taken off the chat request being served   │
        └───────────────────────────────────────────────┘
```

The arrow into the teams routes is the one worth reading twice, for two reasons.

**It goes through the routes rather than around them.** The owner filter, the revision
validation, the daily cost limit and the tool-catalogue check live there, and a tool
reaching past them into the store would be the access policy written a second time — which
is exactly what the requirement "a tool set does not extend what the operator can already
do" forbids.

**It carries a person, not a service.** Every other edge in this system is a module proving
*itself* to the next one; this one carries the identity of the operator who asked. The
catalogue filters every statement by owner, so a call acting on the process's own identity
would create teams nobody can see — existing, costing money, impossible to open in the
terminal. What travels changed with the merge and is worth stating: not the operator's
bearer token, which needed an authenticator in the middle to mean anything, but the
principal Easy Auth already put on the incoming request. One credential fewer in flight,
the same answer at the other end.

The demo-only guarantee lives here and nowhere else that can be turned off: `trading-mcp`
asks `capital-gateway` what environment it is bound to and refuses to open a port unless
the answer is the demo one. It is not a setting of its own — a module that decided this
from its own configuration would be a module an environment variable could aim at real
money. Everything the operator *can* change — how large an order may be, how many a run or
a day may place — lives one module up, in a team revision, where every one of them is
optional and an absent one means no limit at all. That split is the rule worth carrying to
the next ceiling anyone adds: **a number the operator must not be able to change belongs in
`trading-mcp`; a budget that is theirs belongs in the revision.**

## What may be shared, and what may not

**Nothing is shared at runtime.** A module reaches another only through a published
contract — HTTP described by OpenAPI, MCP, or typed events. No module imports another
module's package, reads another module's database, or runs on another module's identity.
That boundary is the architecture and it does not move. What did move, on 6 September 2026,
is where it sits: between processes, one per rule of writing, with the packages inside a
process held apart by a test instead ("One process per security boundary").

**Source may be shared at build time, under conditions.** Two modules may depend on a
package under `packages/`, which is resolved into each module's own lock and compiled
into each module's own image. Nothing is published to a registry and nothing is versioned:
there is one copy in the repository, and an image carries whichever copy was there when it
was built. A module still deploys, tests and rolls back alone.

Three conditions, and a candidate that fails any of them stays copied:

1. **Measured, not assumed.** The code is already a hand-maintained copy — at least 70%
   identical line for line between two modules. `scripts/measure-duplication.py` is what
   answers this, and a proposal to share something says what it printed.

   Code that does not exist yet cannot be measured, and the condition read literally said
   a new shared thing must first be written out three times and wait for someone to notice.
   So there is a second route to the same condition: the code is **new**, and it has more
   than one consumer and is identical for every one of them from the first day. A proposal
   taking that route names the consumers, and conditions 2 and 3 carry the whole weight —
   which is where they were carrying it anyway. `tc_mcp_kit.tool_schemas` (18 August 2026)
   is the first thing to arrive this way: one rule for slimming a published tool schema,
   for the three modules that publish one. The second is `packages/tc-chart`
   (`ios-app`): the chart's drawing primitives, window arithmetic and candle merge, written
   for the terminal and taken, unchanged, by the iPhone app's chart page — the first
   TypeScript package, taken with `file:` and not through a lock of `uv`. The terminal
   moved onto it in the same change, so there was never a second copy to measure. Its
   `lightweight-charts` is a peer at one pinned version, and the colours arrive as CSS
   custom properties, which is how condition 2 holds without an `if (ios)`.
2. **Every difference is an argument.** What differs between the copies has to become a
   parameter, not a branch on which module is calling. A shared file with a switch per
   consumer is the base class this rule used to forbid, wearing a different hat.
3. **Every consumer is tested on every change.** A change under `packages/` runs the test
   job of each module that depends on it (`.github/workflows/checks.yml`). Sharing source
   converts a visible drift into an invisible regression unless this holds.

**A package does not get a capability spec, and that is measured rather than assumed.**
The question was opened on 20 August 2026, because `openspec/specs/` holds nothing for
`packages/` while three specs each state that a module presents an identity rather than a
password, migrates itself under an advisory lock and owns what its migrations create — all
of it code that now lives once, in `tc-runtime`. The titles do repeat: 22 of them, over 33
of 389 requirement statements.

The requirements do not. Comparing bodies rather than titles across every repeated one:
**one paragraph is shared by all the homes of a title, against 103 that are not**, and ten
scenario names are shared against 86, of which only three have identical bodies. Even
`agent` and `teams`, two surfaces of one process, share four paragraphs against sixty.

The reason is visible in any one of them. `market-data`'s "Migruje dokładnie jeden proces
naraz" is the workbench's plus a paragraph and a scenario: the wait must exceed the longest
migration *because the candle table is the largest thing here*, which is why it is 1500
seconds against 300. A package-level requirement either drops that reason or is a third
body written from scratch. So the rule is: **a package earns a spec when the requirement it
satisfies is the same for every consumer — and here it is the same rule with a different
reason each time, which is a different requirement.** What repeats is the naming, and that
is a naming collision rather than duplication: OpenSpec addresses a requirement by its
title, and three of these titles mean three different things.

### Why the rule changed

It used to read: no shared library at all, because shared code is coupling no contract
records, and duplication is at least visible in a diff. The reasoning was sound and the
price turned out to be higher than the argument assumed. Measured on 18 August 2026:
**959 lines** of production Python existed only as hand-maintained copies of each other,
and four separate bugs had been fixed in one copy and not the other — one of them the
retry on the order path, fixed in one of them and missing from the other for a day. Those
two are one module since `agent-and-teams-one-workbench`, and their remaining twins went the
way a package could not take them: by ceasing to have a second copy.

The old rule protected independent deploy, test and deletion. A build-time package
protects all three as well, because the coupling is resolved before an image exists. What
it does not protect on its own is the fourth thing the old rule gave for free — that a
change cannot break a module its author was not looking at — and that is what condition 3
buys back, in CI rather than in production.

### The second time, and what the number does not say

The rule was applied again on 2 September 2026, after four modules were added in twelve days
and each was written by copying the shape of the one before it. `measure-duplication.py`,
repaired the same day to see them at all, printed **40 pairs at or above 70%, about 3 197
lines existing only as a copy**. Five things moved:

| Into | What | Was |
|---|---|---|
| `tc_runtime.caller_access` | the record's machinery — the claim reader, the surface split, the ASGI layer | 5 copies, 995 lines |
| `tc_runtime.openapi` | making a response model's fields required, and printing the same bytes twice | 6 copies |
| `tc_mcp_kit.mounted_server` | mounting one FastMCP under `/mcp`, with the three notes each way it broke in production | 5 copies |
| `tc_mcp_kit.outbound_identity` | the token a module presents when calling another one | 7 copies in 6 modules |
| `tc_runtime.db` | `connect`, the one function market-data still held alone | 1 copy |

Afterwards: **29 pairs, about 949 lines.** What is left is not a backlog, and this is the
part the number does not say on its own. A module's `caller_access.py` is now its paths and
its reason; its `mcp_app.py` is its name and its instructions; its `openapi.py` is which
document it publishes. Two such files still read as 80% identical, because an import block, an
`__all__` and a three-line function are most of a forty-line file — and the 20% that differs
is the entire content. Condition 2 is what stops the rest: making *those* differences into
parameters means one module built from a table of five modules' data, which is the base class
condition 2 exists to refuse. **The measurement is a candidate list, not a verdict.**

`capital-gateway` is out of all of it, also on the measurement: its own `caller_access.py` is
58 lines and 22% identical to the rest, because its door is a shared key rather than a record
of applications, and Easy Auth in front of it validates nothing.

**What this costs, stated plainly.** A module is no longer deleted by deleting its
directory alone: its entry comes out of the packages' consumer lists too, and a package
with no consumers left goes with it. And the build context of a containerised module is
the repository root rather than its own directory, because uv resolves the path
dependency while installing the lock.

## Module anatomy

```
modules/<name>/
  <package>/        the code
  tests/            its own suite, runnable with no other module present
  pyproject.toml    its own dependencies
  README.md         what / run / test / contract, on one screen
  .env.example      what it needs configured
```

A module is deleted by deleting its directory, plus its line in the dependency list of
any package under `packages/` — see the section above. If anything *else* breaks, the
something else was reaching past a contract.

## What a contract is

HTTP described by OpenAPI, a CLI, or typed events. Whatever it is, it is **published** —
a consumer depends on the contract, never on the implementation.

Where a contract cannot be described by the tool at hand, the gap is stated rather than
left for a reader to discover. `capital-gateway` publishes OpenAPI for its routes and
documents its WebSocket messages in its README, because OpenAPI has no vocabulary for
WebSocket payloads, and a test asserts the path is absent from the schema so the omission
stays deliberate.

## Ownership of data

A module owns its storage. `capital-gateway` deliberately owns none: it is a window onto a
provider, not an archive. The archive is `market-data`, a module whose job that is — giving
one candle two origins, with only one of them reachable, is worse than not storing it at all.

It is also the first module here with state that cannot be recreated by restarting it, and
that changes what a module directory contains: `migrations/` alongside the code, the schema
written as the statements a deployment runs. Rebuilding three years of minute candles for a
hundred instruments costs roughly 27 hours of provider calls, which is what turns backups
from a good habit into a requirement.

`polymarket-data`'s archive is the same kind of thing and unrecreatable for a harder reason:
the provider's price history reaches back only so far, and a market that resolved stops being
queryable at all. What was not collected while it mattered cannot be collected afterwards at
any price in provider calls — which is why deleting it is a REST route no tool can reach, and
why the module records the oldest moment it could actually get rather than the edge of the
window it asked for.

## Relationship to TradingHub

TradingHub is the previous ecosystem and still runs. Its modules move here one at a time;
`capital-gateway` supersedes its `broker-gateway`, which stays where it is until retiring
it is a separate, deliberate decision.

Prior art there is worth reading before rebuilding something. It is not worth importing.
