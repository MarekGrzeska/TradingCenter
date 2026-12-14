"""The published surface: FastAPI over skills and artifacts. Only assembly lives here.

A package of the workbench process: the host mounts `create_app()` under `/automations` — when its database is
configured, and not otherwise — and enters `serving` from its own lifespan, because a mounted application's lifespan is
never run.
"""

from __future__ import annotations

import asyncio
import logging
from contextlib import AsyncExitStack, asynccontextmanager, suppress
from datetime import UTC, datetime

import httpx
from fastapi import FastAPI
from tc_runtime import migrate, schema_version
from tc_runtime.db import advisory_lock
from tc_runtime.db import pool as make_pool

from . import alerts, mcp_app, schedule
from .caller_access import RECORD, CallerAccess
from .candles import MarketCandles
from .config import Settings
from .routers import artifacts, meta, questions, skills
from .routers import automations as automations_routes
from .routers import runs as runs_routes
from .runtime import MIGRATION_LOCK_KEY, MIGRATIONS

log = logging.getLogger(__name__)


@asynccontextmanager
async def serving(
    app: FastAPI,
    settings: Settings,
    alerts_client: httpx.AsyncClient | None = None,
    market_client: httpx.AsyncClient | None = None,
):
    """Everything this package needs running, on `app.state`, for as long as the block is open. `alerts_client` is the
    host's client over the alerts package; without it runs end and nobody is told. `market_client` is its client over
    the candle archive; without it a page with figures is refused."""
    app.state.settings = settings
    app.state.candles = None if market_client is None else MarketCandles(market_client)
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
            # One connection held for the whole of it: the advisory lock is session scoped.
            async with pool.acquire() as conn:
                async with advisory_lock(conn, MIGRATION_LOCK_KEY, wait=settings.migration_lock_wait_seconds):
                    await migrate.run(MIGRATIONS)
                await schema_version.verify(conn, MIGRATIONS)
        except Exception as err:
            # Named, because the first thing in the log is otherwise a socket error that says nothing of whose database.
            raise RuntimeError(
                f"the automations database could not be opened or migrated: {type(err).__name__}: {err}"
            ) from err

        app.state.pool = pool
        announcer = alerts.build(pool, alerts_client, settings.terminal_url)
        app.state.alerts = announcer
        if announcer is not None:
            await announcer.start()
            stack.push_async_callback(announcer.stop)
        # A mounted application's lifespan is never run, so the tool surface's task group is started here.
        clock = asyncio.create_task(
            schedule.run_clock(
                pool,
                period_seconds=settings.clock_seconds,
                max_per_day=settings.max_runs_per_day,
                grace_minutes=settings.lost_grace_minutes,
                now=lambda: datetime.now(UTC),
            ),
            name="automations-clock",
        )
        try:
            async with mcp_app.tool_surface_session(app):
                log.info("automations is serving")
                yield
        finally:
            clock.cancel()
            with suppress(asyncio.CancelledError):
                await clock


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Standalone: the settings read from this process's environment, then `serving`."""
    settings = Settings()  # type: ignore[call-arg]
    async with serving(app, settings):
        yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="automations",
        version="0.1.0",
        summary="Skills as immutable revisions, automations that run them on the agent, and the artifacts the runs leave.",
        lifespan=lifespan,
    )
    app.include_router(meta.router)
    app.include_router(skills.router)
    app.include_router(artifacts.router)
    app.include_router(automations_routes.router)
    app.include_router(runs_routes.router)
    app.include_router(questions.router)
    server, tool_app = mcp_app.build_mcp_app(app)
    app.state.mcp_server = server
    # Called as a function by the conversation and never mounted: the boundary is what has an address.
    app.state.conversation_mcp_server = mcp_app.build_conversation_server(app)
    app.mount(mcp_app.MOUNT_PATH, tool_app)

    # The address fix runs before routing, and the caller record before that.
    app.add_middleware(mcp_app.ToolSurfaceAddress)
    app.add_middleware(CallerAccess, state=app.state, record=RECORD)
    return app


app = create_app()
