"""The roles a caller record cannot say, because they reach the same surface: who may write a skill or an artifact
outside a run, who executes runs, and which screens may delete an artifact and run or cancel a run without being a
writer. Checked here on every call, whatever the client was configured to offer."""

from __future__ import annotations

from enum import Enum

from mcp.server.fastmcp.exceptions import ToolError
from starlette.requests import Request
from tc_mcp_kit.tool_call import request_header
from tc_runtime.caller_access import IN_PROCESS_CALLER, PRINCIPAL_HEADER, calling_application

from .config import Settings


class Role(str, Enum):
    WRITER = "writer"
    RUNNER = "runner"
    OPERATOR_ACTION = "operator-action"


def _ids(settings: Settings, role: Role) -> frozenset[str]:
    if role is Role.WRITER:
        return settings.writer_ids
    if role is Role.RUNNER:
        return settings.runner_ids
    return settings.operator_action_ids


def admits(settings: Settings, role: Role, application: str | None) -> bool:
    """Locally nothing stands in front and every caller is the operator; on a server `None` is a refusal."""
    if not settings.require_authenticated_principal:
        return True
    return application is not None and application in _ids(settings, role)


def require_in_tool(settings: Settings, role: Role) -> None:
    """For a tool call: the application its request was issued to, read off the HTTP request behind the call."""
    raw = request_header(PRINCIPAL_HEADER.decode())
    application = calling_application({PRINCIPAL_HEADER: raw.encode()}) if raw else None
    if not admits(settings, role, application):
        raise ToolError(f"this caller may not do that here: it needs the {role.value} role of the automations package")


def request_admits(request: Request, role: Role) -> bool:
    """For a REST route: this process asking itself is admitted, as the caller record admits it."""
    if request.scope.get(IN_PROCESS_CALLER):
        return True
    return admits(request.app.state.settings, role, calling_application(dict(request.scope.get("headers", []))))
