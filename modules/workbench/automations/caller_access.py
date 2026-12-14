"""Which caller may reach which surface: REST for the operator's screens, `/mcp` for the operator's MCP clients at the desk
and on the server. Which of those may write, and which executes runs, is `roles.py`."""

from __future__ import annotations

from tc_runtime.caller_access import CallerAccess, Record

__all__ = ["OPEN_PATHS", "RECORD", "REST_PATHS", "CallerAccess"]

# Reachable with no identity even where the requirement is on. Asserted by equality.
OPEN_PATHS = frozenset({"/", "/ping"})
# Written out rather than read off `app.routes`: a record derived from the application can never disagree with it.
REST_PATHS: tuple[str, ...] = (
    "/health",
    "/skills",
    "/skills/{name}",
    "/skills/{name}/revisions",
    "/skills/{name}/revisions/{n}",
    "/artifacts",
    "/artifacts/{artifact_id}",
    "/artifact-collections",
    "/catalog",
    "/automations",
    "/automations/{name}",
    "/automations/{name}/runs",
    "/runs",
    "/runs/{run_id}",
    "/runs/{run_id}/cancel",
    "/questions",
    "/questions/{question_id}/answer",
    "/questions/{question_id}/skip",
    "/hints",
    "/hints/{hint_id}",
    "/automations/{name}/hints",
    "/status",
    "/docs",
    "/docs/oauth2-redirect",
    "/redoc",
    "/openapi.json",
)

RECORD = Record(
    open_paths=OPEN_PATHS,
    rest_paths=REST_PATHS,
    tools_prefix="/mcp",
    starting_detail="the automations package is still starting",
)
