# alerts

Who is told what, and when. The rules the operator sets in the terminal's **Alerts** tab or on the iPhone — or an agent of
the operator's writes through a tool — the clock that
looks at them, and the delivery through the door to Telegram and straight to Apple's push service. A package of the workbench, served under **`/alerts`** — **mounted only when
`ALERTS_DATABASE_URL` is set**; absent, the process runs without it and the archives collect and read as before and tell
nobody. Its own database `alerts`, its own migration chain (`alembic-alerts.ini`, lock key 8120), seven tools at `/mcp` —
two that read, one that proposes, four that write. Specified by `openspec/changes/alerts-package` (and, once archived, the `alerts-*` specs).

```bash
# from modules/workbench
uv run alembic -c alembic-alerts.ini upgrade head    # the process runs it itself too
uv run pytest tests/alerts                            # anything needing a database skips without Docker
```

## A rule

`source` + channels + `template` + a rhythm. The channels are a Telegram `destination` (+ `bot`), `push_enabled`, or both;
a rule with neither is refused, by the form and by the database (`rules_tell_somebody`). The `bot` is the @name to tell through; empty means the recipient's only bot, and a recipient with several bots makes a rule that did not choose one a defect, never a guess. The source is one of two kinds, and they are not two flavours of one thing:

- **a value** — a read-only tool of this process (`get_last_price`, an indicator, a prediction market's price) is asked
  again and again, and the rule goes off on the step from *no* to *yes*, not on every look that finds yes. The first look
  only sets a baseline, a look that could not learn the value is a third thing (never a *no*), a crossing inside the
  cool-down is a line of history and not a message, and nothing here calls a model;
- **an event** — a package announced a type of event with the schema of its attributes (`youtube.film.read`,
  `social.post.read`, `social.news.arrived`, `teams.run.finished`, `automations.run.finished`) and publishes one when it happens; the rule's filter is a list of terms on
  those attributes, all of which must hold.

A rule is **checked when it is saved** against what exists — the tool, its arguments, the field of its answer, the event
type, the attribute and the comparison its type allows, the recipient, the slots of the template — and refused with every
reason at once, each with the field it belongs to. A value rule that passes is then **looked at once**: a tool that
refuses the call (a formula it cannot read, a pair nobody collects) refuses the rule; a tool that is down or a closed
market does not, and the answer says why there is no value (`checked_on_save`). The same checks a draft.

**A price against an indicator** is a value rule over `formula_value`, the strategies package's one tool in the catalogue:
`{symbol, resolution, formula}` in the strategy language, computed on the price still being built, read at `value` —
`abs(close - ema(12))` lte 20 is "within 20 points of EMA 12", `close - ema(12)` gt 0 "crosses above", `(close - ema(20)) /
atr(14)` gte 1.5 "1.5 ATR above". Without the strategies package there is no such rule, and a draft says so.

**A price against a drawing** (a level, a zone, a trend line on the chart) is a value rule over `drawing_distance`, which
the assembly builds over the conversation's drawings (`workbench/chart_tools.py`): `{symbol, drawing_id}`, read at
`abs_distance`, `distance`, `distance_pct`, `above`, `below` or `inside` — `above` gt 0 fires when the price crosses the
drawing upwards. The conversation writes these rules, since it reads the drawings; a draft has no ids and says so.

**Who wrote it.** Every write goes through `writing.py`, from a REST route as `operator` and from a tool as `agent`; a rule
carries `created_by` and `updated_by`, and the screens badge an agent's. Every write an agent makes pushes the operator a
note (`notice.py`: no fire, no ceiling, no retry; its outcome is in the tool's answer). A value rule keeps the last number
it read (`last_value`, `last_value_at`), written in the update a look already makes.

## What reaches a phone

A rule going off is written as a **fire** before the door is asked, leased while it is sent, and then: delivered; tried
again after the wait the door named (or a doubling one) for `ALERTS_RETRY_WINDOW_HOURS` and let go unsent after that;
refused for good (unknown or blocked recipient — not asked twice); throttled (a rule tells at most `ALERTS_MAX_PER_HOUR`
times an hour, and the operator hears *once* that it was cut). Delivery is at least once: a crash between Telegram taking a
message and the fire being marked tells twice, never zero times. A one-time rule switches itself off when its message is
delivered, and takes its "already told" back if the message never arrives. A message longer than one Telegram takes
(16 000 characters at most) goes as several of 3 500, cut at a paragraph, a line or a word; the fire counts the parts
that arrived (`parts_sent`), so a retry sends only the rest, and it is delivered after the last.

**Push** is a second way to tell, per rule (`push_enabled`), independent of Telegram: the fire records `push_state` beside
its own `state`, and one failing never holds the other. A rule with no `destination` tells through push alone: its `state`
follows the push (delivered, or undeliverable with `push: <reason>`), the door to Telegram is never asked, the hourly cap
still holds and the one throttle notice goes as a push. Phones are registered at `POST /devices` (a token again is the same
device, refreshed) and switched off at `DELETE /devices/{id}` or when Apple calls the token dead. The sender speaks HTTP/2 to
APNs itself, signed with the `.p8` key (`ALERTS_APNS_KEY`, `_KEY_ID`, `_TEAM_ID`, `_TOPIC`, all four or none — the key on
one line, newlines as `\n`). Without them the package runs as before and a fire that asked for push says "brak APNs".
The message is the rule's name, the text cut to 150 characters and the fire's own link,
`tradingcenter://alerts/fires/<id>`, with or without an alarm; never a token or an amount.

**The archive** is `fires` itself (`openspec/changes/alert-inbox`): `GET /fires?before=<id>&limit=≤50` pages every rule's
fires back by primary key (`next` is the next `before`; the excerpt is 200 characters), `GET /fires/{id}` gives one whole.
A fire keeps its rule's name (`rule_name`) and the place it points at (`target`: the artifact an event names, else the
chart of the instrument the rule's arguments or the event's attributes name, else none), so deleting a rule leaves its
fires — `rule_id` becomes null, and one still pending is let go as abandoned. Both routes are the operator's, like `/rules`.

**Alarm** (`alarm`, only with `push_enabled`; refused otherwise, and held by a check on the table) changes the push, not
the path: time-sensitive, the app's `marimba.caf` instead of the default sound, `mutable-content` and `alarm.fire` with the
fire's id. The iPhone's notification extension turns that into an AlarmKit alarm, one per fire however often the push
lands (`modules/ios/README.md`); everything else — the cap, the retries, `push_state` — is the plain push's.

**Starting an automation** is the third channel (`automation`, `automation_input`): each field of the automation's input
is a template over the slots the message uses, filled when the rule goes off and stored on the fire. Delivery asks the
automations package for a run under the key `alerts:fire:<id>` — one fire, one run, however often it asks — through a
client the assembly hands in (`POST /automations/runs`, refused from outside the process). The fire keeps
`automation_state` (`started` with the run's id, `refused` with why) apart from Telegram and push; a refusal is final, a
package that did not answer is asked again. Cool-down and the hourly cap hold a run as they hold a message, and a rule
on `automations.run.finished` may not start one — that would be a loop, refused when written. Without the automations
package a rule that names one is refused on save and every fire of one already written says so.

## Who calls it

| | |
|---|---|
| the terminal and the iPhone app (`ALERTS_REST_CALLER_APPLICATION_IDS`) | `GET /catalog` (everything a rule can be made of), `GET/POST /rules`, `PUT/PATCH/DELETE /rules/{id}`, `GET /rules/{id}/history`, `GET /fires`, `GET /fires/{id}`, `POST /drafts`, `GET /state` |
| the packages of this process, as this process | `PUT /event-types/{name}` and `POST /events`. **Only these two refuse the operator's application** — an event accepted from the internet is a message on the phone written by a stranger |
| the conversation, as functions, and the operator's Claude Code under `/alerts/mcp` | `alert_rules` and `alert_fires` (read-only), `propose_alert_change` (what a described change would make of a rule; costs tokens, so not read-only), and `create_alert_rule`, `replace_alert_rule`, `switch_alert_rule`, `delete_alert_rule` (the rule's name must match) — any rule, the operator's too |
| the teams, as functions | the first three only (`mcp_app.build_team_server`): a team runs without the operator and reads strangers' text, so it never writes a rule |

The producers keep their own *already told* marker and write it only after this package accepts an event; the same
occurrence published twice (`type` + `source_key`) is one event and one alert.

## A rule from a sentence

`POST /drafts {sentence}` shows a model what exists (read-only tools with their numeric fields, event types, recipients, the
pairs the archive follows) and asks for one structured answer. The answer goes through the same validation as a saved
rule and comes back as a **proposal** — a rule to fill the form with, and every reason it is wrong; nothing is stored but
the tokens, which have a daily ceiling. It has its own key (`ALERTS_OPENAI_API_KEY`); without one everything else works. `push_enabled` is the form's switch: on,
a sentence that names no recipient is a push-only rule — the channel is the screen's choice, never the model's.
With `rule_id` the sentence is a change to that rule: the model also sees it, and the proposal is the whole rule as it
would then stand (bot, hourly ceiling and switch carried over); the operator saves it with `PUT`, an agent with
`replace_alert_rule`.

## Configuration

`ALERTS_DATABASE_URL` (all-or-nothing, like the other packages) and everything else under `ALERTS_`: the clock's tick, the
shortest interval a rule may look at (`MIN_INTERVAL_SECONDS`), the retry window, the hourly cap, the events' retention, the
draft's model and daily ceiling, and the REST caller list — its own, because these routes decide who is told what. The
workbench's `.env.example` is the list. The package needs from the host a tool surface (`alerts.catalog.ToolSource`) and a
client over the door to Telegram; it imports neither, which is what `tests/test_layering.py` holds.

## What it does not do

It does not decide whether a price is *right*, and it does not look at a value faster than `MIN_INTERVAL_SECONDS`: a rule
sees the price at each look, so a spike that returns between two looks is not caught (`get_last_price` carries no high/low
of a forming period, on purpose). It tells through the door to Telegram and APNs only, and a rule cannot run a team — the next change this package is the
right place for.
