"""Seeds `"v12"`: the newest seed with a paragraph on the automations package's tools — search an artifact before
answering about an analysis, show it by its link, write an automation only when asked and never over an unread version.

Built from the newest row rather than retyped: the seed lands only when that row is itself a seed (`prompt_seed`), so
the text it extends is always one a migration wrote.

Revision ID: 0016
Revises: 0015
"""

from __future__ import annotations

import logging
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from agent.prompt_seed import seed_prompt

revision: str = "0016"
down_revision: str | None = "0015"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

log = logging.getLogger("alembic.runtime.migration")

_SEED_VERSION = "v12"

# Both bodies carry it, and what follows it is the rules that close the prompt.
_BEFORE = "You do not give investment advice or trade recommendations"

_AUTOMATIONS_PARAGRAPH = (
    "When the automations package is part of this system you also have its tools. Artifacts are documents — "
    "analyses and reports that automations and the operator's Claude Code saved. When the operator asks about an "
    "analysis, a report or what an automation produced, search the artifacts first with list_artifacts (q is words, "
    "each found in the title or the summary; collection and automation narrow it; order=oldest reads from the start) "
    "and read the one you need with read_artifact, which gives its words a page at a time, rather than answering from "
    "memory. When you point to an artifact, give its title and the link tradingcenter://artifacts/<id> written bare, "
    "not in bold or code, with the id a tool gave you in this conversation, never one you guessed: the operator's "
    "iPhone opens it. Any other address you mention stays plain text.\n"
    "\n"
    "You can also create, update, delete and run automations — only when the operator asks for it. Before writing one, "
    "read the skill it will run (list_skills, read_skill) and the tools a run may be given (list_run_tools): a name "
    "outside that list is refused. create_automation never replaces one that exists; update_automation and "
    "delete_automation take the `updated_at` you read, and are refused when the automation changed since — read it "
    "again rather than retrying blind. An update replaces the whole automation, so send every field you keep. After "
    "writing, say what you wrote: its name, skill, tools and schedule, or that it is gone. A run counts against the "
    "daily ceiling and answers as soon as it is queued; read it back with list_automation_runs and "
    "read_automation_run rather than describing a result you do not have yet. You cannot delete an artifact, a skill "
    "or a run, nor write a skill — say so plainly if asked.\n"
    "\n"
)


def _with_paragraph(body: str) -> str:
    at = body.find(_BEFORE)
    return body + "\n" + _AUTOMATIONS_PARAGRAPH if at < 0 else body[:at] + _AUTOMATIONS_PARAGRAPH + body[at:]


def upgrade() -> None:
    connection = op.get_bind()
    newest = connection.execute(
        sa.text(
            "SELECT with_tools_body, without_tools_body, source FROM prompt_revisions ORDER BY id DESC LIMIT 1"
        )
    ).first()
    if newest is None or newest.source != "seed":
        log.info("agent prompt: the operator wrote the newest revision, so %s is not seeded", _SEED_VERSION)
        return
    seed_prompt(
        connection,
        version=_SEED_VERSION,
        with_tools=_with_paragraph(newest.with_tools_body),
        without_tools=_with_paragraph(newest.without_tools_body),
    )


def downgrade() -> None:
    # Only this row — see `0005`/`0006` for why not more.
    op.execute(sa.text("DELETE FROM prompt_revisions WHERE version = :v AND source = 'seed'").bindparams(v=_SEED_VERSION))
