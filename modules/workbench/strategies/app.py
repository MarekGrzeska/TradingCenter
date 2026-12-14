"""The published surface: FastAPI over strategies and their runs. Only assembly lives here.

A package of the workbench process: the host mounts `create_app()` under `/strategies` — when its database is configured,
and not otherwise — and enters `serving` from its own lifespan, because a mounted application's lifespan is never run.
"""

from __future__ import annotations

import logging
from contextlib import AsyncExitStack, asynccontextmanager

import httpx
from fastapi import FastAPI
from tc_runtime import migrate, schema_version
from tc_runtime.db import advisory_lock
from tc_runtime.db import pool as make_pool

from . import mcp_app
from .archive import Archive
from .automation_runs import AutomationRuns
from .caller_access import RECORD, CallerAccess
from .config import Settings
from .queue import RunQueue
from .routers import costs, language, meta, runs, strategies
from .runtime import MIGRATION_LOCK_KEY, MIGRATIONS

log = logging.getLogger(__name__)


@asynccontextmanager
async def serving(
    app: FastAPI,
    settings: Settings,
    *,
    market: httpx.AsyncClient | None = None,
    automation_runs: httpx.AsyncClient | None = None,
):
    """Everything this package needs running, on `app.state`, for as long as the block is open. `market` is the host's
    client over the candle archive's REST contract; without it documents can be written but not checked against what
    the archive holds, nor run. `automation_runs` is its client over the automations package, which says whether a run
    may use a research tool; without it every research tool refuses."""
    app.state.settings = settings
    app.state.archive = Archive(market)
    app.state.automation_runs = None if automation_runs is None else AutomationRuns(automation_runs)

    async with AsyncExitStack() as stack:
        try:
            pool = await stack.enter_async_context(
                make_pool(
                    settings.database_url,
                    user=settings.database_user,
                    client_id=settings.azure_client_id,
                    client_secret=settings.azure_client_secret,
                    tenant_id=settings.azure_tenant_id,
                    max_size=settings.database_pool_size,
                )
            )
            # One connection held for the whole of it: the advisory lock is session scoped, so handing the connection
            # back to the pool in between would release it early.
            async with pool.acquire() as conn:
                async with advisory_lock(conn, MIGRATION_LOCK_KEY, wait=settings.migration_lock_wait_seconds):
                    await migrate.run(MIGRATIONS)
                await schema_version.verify(conn, MIGRATIONS)
        except Exception as err:
            # Named, because the first thing in the log is otherwise a socket error that says nothing of whose database.
            raise RuntimeError(
                f"the strategies database could not be opened or migrated: {type(err).__name__}: {err}"
            ) from err

        app.state.pool = pool
        # After the migration: the queue's first act is marking what a previous process left running.
        app.state.queue = RunQueue(pool, app.state.archive, settings)
        await app.state.queue.start()
        # The tool surface's session manager: a mounted application's lifespan is never run, so the task group has to be
        # started here or every call under `/mcp` fails.
        async with mcp_app.tool_surface_session(app):
            log.info("strategies is serving")
            try:
                yield
            finally:
                await app.state.queue.stop()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Standalone: the settings read from this process's environment, then `serving`."""
    settings = Settings()  # type: ignore[call-arg]
    async with serving(app, settings):
        yield


def create_app(*, research_tools: bool = False) -> FastAPI:
    """`research_tools`: an automation's run may write strategies here — only where the automations package is part of
    the process to say which runs may."""
    app = FastAPI(
        title="strategies",
        version="0.1.0",
        summary="Strategies as documents, and backtests of them over the candle archive — research, never an order.",
        lifespan=lifespan,
    )
    app.include_router(meta.router)
    app.include_router(language.router)
    app.include_router(strategies.router)
    app.include_router(runs.router)
    app.include_router(costs.router)
    # The tools: the operator's MCP clients and the runner reach them under `/mcp`; the conversation is handed the same
    # tools but the research ones, which act only in a run's name.
    server, tool_app = mcp_app.build_mcp_app(app, research_tools=research_tools)
    app.state.mcp_server = server
    app.state.conversation_mcp_server = mcp_app.build_server(app) if research_tools else server
    app.mount(mcp_app.MOUNT_PATH, tool_app)
    # The three of them a team may call, for the teams registry — the same functions, fewer of them.
    app.state.team_mcp_server = mcp_app.build_team_server(app)
    app.state.alert_mcp_server = mcp_app.build_alert_server(app)

    # In front of the whole application, and in this order: the address fix runs before routing, and the caller record
    # before that, so nothing decides who may call after routing has begun.
    app.add_middleware(mcp_app.ToolSurfaceAddress)
    app.add_middleware(CallerAccess, state=app.state, record=RECORD)
    return app


app = create_app()
