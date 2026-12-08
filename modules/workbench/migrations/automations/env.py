"""The automations chain. The whole of how alembic reaches a database is one copy in `workbench/alembic_env.py`;
this file says which of the databases this chain is."""

from __future__ import annotations

from workbench.alembic_env import automations_settings, run

run(automations_settings)
