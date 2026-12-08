"""The one place this process reads its environment. What stays doubled carries a prefix and is doubled on purpose:
two schemas, two OpenAI keys so the experiments bill on their own line, and two catalogues. The four packages that
joined this process read what is theirs alone under a prefix of their own: `POLYMARKET_`, `SOCIAL_`,
`MARKET_`, `TELEGRAM_` — and the gateway, which only the archive reaches, is the process's, unprefixed."""

from __future__ import annotations

from typing import Literal

from pydantic import Field, ValidationInfo, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from agent.config import ModelCatalogueEntry as AgentModelCatalogueEntry
from agent.config import Settings as AgentSettings
from alerts.config import Settings as AlertsSettings
from automations.config import Settings as AutomationsSettings
from market_data.config import Settings as MarketSettings
from polymarket_data.config import Settings as PolymarketSettings
from social_data.config import Settings as SocialSettings
from strategies.config import Settings as StrategiesSettings
from teams.config import ModelCatalogueEntry as TeamsModelCatalogueEntry
from teams.config import Settings as TeamsSettings
from telegram_gateway.config import Settings as TelegramSettings
from youtube_data.config import Settings as YoutubeSettings


def _identifiers(raw: str) -> frozenset[str]:
    """A comma-separated setting as a set, with blanks and stray spaces dropped — as every package reads its own."""
    return frozenset(part.strip() for part in raw.split(",") if part.strip())


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # One `DATABASE_USER` for both, a consequence of one App Service rather than a simplification: the process
    # presents one identity, and that role has to exist in both databases — the one operator step this change carries.
    agent_database_url: str = Field(repr=False)
    teams_database_url: str = Field(repr=False)
    database_user: str | None = None
    azure_client_id: str | None = None
    azure_client_secret: str | None = None
    azure_tenant_id: str | None = None
    # How long a starting process waits for another to finish migrating before it gives up. One value for both chains:
    # they are the same size of small, and neither is market-data's candle table.
    migration_lock_wait_seconds: float = 300.0

    # Four for *each* of this process's two pools, so this module's share of the server is eight: a
    # turn holds one connection while the model is answering, and the model is the slow part. Seven
    # databases share one `B_Standard_B1ms` whose `max_connections` is 50 —
    # `scripts/tests/test_pool_budget.py` counts this one twice and refuses a total above 30.
    database_pool_size: int = 4

    agent_openai_api_key: str
    teams_openai_api_key: str

    agent_models: list[AgentModelCatalogueEntry] = Field(default_factory=list)
    agent_default_model_id: str
    agent_transcribe_model: str = "gpt-transcribe"
    agent_provider: Literal["openai", "sim"] = "openai"
    agent_sim_scenario: str | None = None
    teams_models: list[TeamsModelCatalogueEntry] = Field(default_factory=list)

    # No `MARKET_MCP_*` since `one-process-per-security-boundary`: the candle archive is a package of this process,
    # served under `/market`, and its eleven tools reach both surfaces as functions. A `.env` still carrying the
    # pair predates that change.

    trading_mcp_url: str | None = None
    trading_mcp_scope: str | None = None
    # The gateway's own key, shown to trading-mcp on a server — where no managed identity can present a scope.
    trading_mcp_api_key: str | None = None
    trading_mcp_request_timeout_seconds: float = 35.0
    # The live account's tool server (`live-account-trading`), handed to the teams surface alone: the conversation never
    # reaches the live account, whatever this file holds (`agent-trading`).
    live_trading_mcp_url: str | None = None
    live_trading_mcp_api_key: str | None = None
    # Hosts on the container network of this machine, comma-separated: reached with the key alone, no token.
    private_hosts: str = ""

    # No `SOCIAL_MCP_*` either: the post archive is a package of this process too, since the same change — and no
    # `TELEGRAM_MCP_*` since stage 4, when the door to Telegram became the last of them.

    # No `TEAMS_MCP_*`: the teams tools are a layer in this process now, so a `.env` from before this change carries
    # three settings that are read by nothing.

    run_timeout_seconds: float = 900.0
    scheduler_enabled: bool = True
    scheduler_poll_interval_seconds: float = 15.0
    scheduler_failure_threshold: int = 3

    require_authenticated_principal: bool = False

    # A server with no platform authenticator in front (`move-from-azure-to-vps`): the process verifies the Entra token
    # of whatever came through the edge proxy itself (`tc-entra-auth`), then lets its own records decide as before.
    # Audiences are comma-separated. Nothing calls the workbench from inside the network, so no internal key opens it.
    server_mode: bool = False
    entra_tenant_id: str | None = None
    entra_audiences: str = ""

    # The prediction-market archive and the post archive are packages of this process
    # (`one-process-per-security-boundary`): each its own database under its own name, and the two caller lists
    # both route records read. Everything else each needs is read under `POLYMARKET_` or `SOCIAL_` by
    # `for_polymarket` and `for_social`, or is the one setting the whole process shares.
    polymarket_database_url: str = Field(repr=False)
    social_database_url: str = Field(repr=False)
    # The candle archive's database — the largest table this repository has, and the one migration whose lock
    # wait is the archive's own (`market_data.config`), not this process's 300 seconds.
    market_database_url: str = Field(repr=False)
    # The archive's only upstream, and the one door out of this process to the provider. Unprefixed: the settings
    # market-data read as a process, with the same three refusals (`market_data.config`) — never capital.com itself.
    gateway_base_url: str = "http://localhost:8010"
    gateway_stream_url: str = "ws://localhost:8010/ws/stream"
    gateway_api_key: str
    gateway_scope: str | None = None
    # Who may reach every package's `/mcp` from outside (the operator's own MCP client; the conversation calls the tools
    # in this process), and which browsers reach `/polymarket` and `/social` over REST.
    tool_caller_application_ids: str = ""
    rest_caller_application_ids: str = ""

    # The door to Telegram, a package of this process since stage 4 of `one-process-per-security-boundary`: its
    # database — bots, their tokens, and who receives — and the operator's own account session, unprefixed as it
    # always was. All three or none; none is a gateway that sends and refuses to create bots. Everything else it
    # reads is its own, under `TELEGRAM_`, and that includes the REST caller list: its bots and destinations answer
    # the operator's `az` alone, never the browsers the other packages share one list for.
    telegram_database_url: str = Field(repr=False)
    # The YouTube archive: the one package whose absence is a working configuration. Unset, the process runs without
    # it — no routes, no tools, no database — which is what production does until its own change enables it.
    youtube_database_url: str | None = Field(default=None, repr=False)
    # The alerts package, optional for the same reason: unset, the process runs without it, and the archives that publish
    # events simply do not. Production sets it in the same deploy that ships the package.
    alerts_database_url: str | None = Field(default=None, repr=False)
    # The strategy engine, optional for the same reason: unset, the process runs without it. Research only — nothing in it
    # reaches an account, so nothing else in the process depends on it being here.
    strategies_database_url: str | None = Field(default=None, repr=False)
    # The automations package, optional for the same reason: unset, the process runs without skills or artifacts.
    automations_database_url: str | None = Field(default=None, repr=False)
    telegram_api_id: int | None = None
    telegram_api_hash: str | None = None
    telegram_session_key: str | None = Field(default=None, repr=False)

    @field_validator(
        "youtube_database_url", "alerts_database_url", "strategies_database_url", "automations_database_url"
    )
    @classmethod
    def _blank_optional_database_means_absent(cls, value: str | None) -> str | None:
        # `YOUTUBE_DATABASE_URL=` left in a .env is the line not being there, not a database named "".
        if value is None or not value.strip():
            return None
        return value.strip()

    @field_validator("database_pool_size")
    @classmethod
    def _pool_is_usable(cls, value: int) -> int:
        if value < 1:
            raise ValueError(f"DATABASE_POOL_SIZE must be at least 1; got {value}")
        return value

    @field_validator(
        "agent_database_url",
        "teams_database_url",
        "polymarket_database_url",
        "social_database_url",
        "market_database_url",
        "telegram_database_url",
        "gateway_api_key",
        "agent_openai_api_key",
        "teams_openai_api_key",
    )
    @classmethod
    def _not_blank(cls, value: str, info: ValidationInfo) -> str:
        # Named per surface rather than as "DATABASE_URL", because there are two of each and a message that does not
        # say which sends the reader to the wrong line of the same file.
        if not value.strip():
            raise ValueError(f"{str(info.field_name).upper()} is set but empty")
        return value.strip()

    @field_validator(
        "database_user",
        "trading_mcp_url",
        "trading_mcp_scope",
        "telegram_api_hash",
        "telegram_session_key",
        "gateway_scope",
        "entra_tenant_id",
        "trading_mcp_api_key",
        "live_trading_mcp_url",
        "live_trading_mcp_api_key",
    )
    @classmethod
    def _blank_means_unset(cls, value: str | None) -> str | None:
        # `TRADING_MCP_URL=` left in a .env is the same intent as the line being absent. Both surfaces' own settings
        # say this too; it has to happen here as well, because what reaches them is what this class hands over.
        if value is None or not value.strip():
            return None
        return value.strip()

    @model_validator(mode="after")
    def _server_mode_is_coherent(self) -> Settings:
        if not self.server_mode:
            return self
        if not self.require_authenticated_principal:
            # Every record lets a caller through when this is off; a server must never be that.
            raise ValueError(
                "SERVER_MODE needs REQUIRE_AUTHENTICATED_PRINCIPAL=true — the records admit anybody without it"
            )
        if self.entra_tenant_id is None or not self.audiences:
            raise ValueError(
                "SERVER_MODE needs ENTRA_TENANT_ID and ENTRA_AUDIENCES — without them no token could be checked"
            )
        return self

    @property
    def tool_caller_ids(self) -> frozenset[str]:
        return _identifiers(self.tool_caller_application_ids)

    @property
    def audiences(self) -> list[str]:
        return [part.strip() for part in self.entra_audiences.split(",") if part.strip()]

    @field_validator("telegram_api_id", mode="before")
    @classmethod
    def _blank_id_means_unset(cls, value: object) -> object:
        # Before parsing, because `TELEGRAM_API_ID=` is not an integer and is the example file's own line.
        return None if isinstance(value, str) and not value.strip() else value

    def for_conversation(self) -> AgentSettings:
        """The conversation surface's own settings, with every one of its validators run. Every field is
        passed, so nothing falls back to the environment and a stray `DATABASE_URL` cannot shadow it."""
        return AgentSettings(
            database_url=self.agent_database_url,
            database_user=self.database_user,
            private_hosts=self.private_hosts,
            azure_client_id=self.azure_client_id,
            azure_client_secret=self.azure_client_secret,
            azure_tenant_id=self.azure_tenant_id,
            migration_lock_wait_seconds=self.migration_lock_wait_seconds,
            openai_api_key=self.agent_openai_api_key,
            models=self.agent_models,
            default_model_id=self.agent_default_model_id,
            transcribe_model=self.agent_transcribe_model,
            provider=self.agent_provider,
            sim_scenario=self.agent_sim_scenario,
            # No market server and no teams server: both are reached in this process, and the fields they
            # used to fill are gone from `agent.config.Settings` with them.
            trading_mcp_url=self.trading_mcp_url,
            trading_mcp_scope=self.trading_mcp_scope,
            trading_mcp_api_key=self.trading_mcp_api_key,
            trading_mcp_request_timeout_seconds=self.trading_mcp_request_timeout_seconds,
            require_authenticated_principal=self.require_authenticated_principal,
        )

    def for_teams(self) -> TeamsSettings:
        """The teams surface's own settings — same treatment, its own validators."""
        return TeamsSettings(
            database_url=self.teams_database_url,
            database_user=self.database_user,
            private_hosts=self.private_hosts,
            azure_client_id=self.azure_client_id,
            azure_client_secret=self.azure_client_secret,
            azure_tenant_id=self.azure_tenant_id,
            migration_lock_wait_seconds=self.migration_lock_wait_seconds,
            openai_api_key=self.teams_openai_api_key,
            models=self.teams_models,
            trading_mcp_url=self.trading_mcp_url,
            trading_mcp_scope=self.trading_mcp_scope,
            trading_mcp_api_key=self.trading_mcp_api_key,
            trading_mcp_request_timeout_seconds=self.trading_mcp_request_timeout_seconds,
            live_trading_mcp_url=self.live_trading_mcp_url,
            live_trading_mcp_api_key=self.live_trading_mcp_api_key,
            live_trading_mcp_request_timeout_seconds=self.trading_mcp_request_timeout_seconds,
            run_timeout_seconds=self.run_timeout_seconds,
            require_authenticated_principal=self.require_authenticated_principal,
            scheduler_enabled=self.scheduler_enabled,
            scheduler_poll_interval_seconds=self.scheduler_poll_interval_seconds,
            scheduler_failure_threshold=self.scheduler_failure_threshold,
        )

    def for_polymarket(self) -> PolymarketSettings:
        """The archive's own settings: what the process shares is passed by hand, what is the archive's alone is read
        under `POLYMARKET_` — the same `.env` this class reads, or none where this class reads none."""
        return PolymarketSettings(
            _env_prefix="POLYMARKET_",  # pyright: ignore[reportCallIssue]
            _env_file=self.model_config.get("env_file"),  # pyright: ignore[reportCallIssue]
            database_url=self.polymarket_database_url,
            database_user=self.database_user,
            private_hosts=self.private_hosts,
            azure_client_id=self.azure_client_id,
            azure_client_secret=self.azure_client_secret,
            azure_tenant_id=self.azure_tenant_id,
            migration_lock_wait_seconds=self.migration_lock_wait_seconds,
            require_authenticated_principal=self.require_authenticated_principal,
            tool_caller_application_ids=self.tool_caller_application_ids,
            rest_caller_application_ids=self.rest_caller_application_ids,
        )

    def for_social(self) -> SocialSettings:
        """The post archive's own settings, the same way: shared things by hand, its own under `SOCIAL_`. The
        destination is the process's, passed through; the door itself is a client the host builds."""
        return SocialSettings(
            _env_prefix="SOCIAL_",  # pyright: ignore[reportCallIssue]
            _env_file=self.model_config.get("env_file"),  # pyright: ignore[reportCallIssue]
            database_url=self.social_database_url,
            database_user=self.database_user,
            private_hosts=self.private_hosts,
            azure_client_id=self.azure_client_id,
            azure_client_secret=self.azure_client_secret,
            azure_tenant_id=self.azure_tenant_id,
            migration_lock_wait_seconds=self.migration_lock_wait_seconds,
            require_authenticated_principal=self.require_authenticated_principal,
            tool_caller_application_ids=self.tool_caller_application_ids,
            rest_caller_application_ids=self.rest_caller_application_ids,
        )

    def for_market(self) -> MarketSettings:
        """The candle archive's own settings, the same way: shared things by hand, the gateway quartet from this
        process, its own — pool, backfill depth, tracked-pair ceiling, ticket TTL — under `MARKET_`. Its lock wait
        is not this process's: an index over the candle table outlasts a start-up, and the archive says how long."""
        return MarketSettings(
            _env_prefix="MARKET_",  # pyright: ignore[reportCallIssue]
            _env_file=self.model_config.get("env_file"),  # pyright: ignore[reportCallIssue]
            database_url=self.market_database_url,
            database_user=self.database_user,
            private_hosts=self.private_hosts,
            azure_client_id=self.azure_client_id,
            azure_client_secret=self.azure_client_secret,
            azure_tenant_id=self.azure_tenant_id,
            gateway_base_url=self.gateway_base_url,
            gateway_stream_url=self.gateway_stream_url,
            gateway_api_key=self.gateway_api_key,
            gateway_scope=self.gateway_scope,
            require_authenticated_principal=self.require_authenticated_principal,
            tool_caller_application_ids=self.tool_caller_application_ids,
            rest_caller_application_ids=self.rest_caller_application_ids,
        )

    def for_telegram(self) -> TelegramSettings:
        """The door to Telegram's own settings, the same way: shared things by hand, the account session by hand
        because its names predate the prefix, and the rest — the bot surface, the ceilings, the pool, the REST caller
        list — under `TELEGRAM_`. The tool list is the process's: nobody outside it calls `/telegram/mcp`."""
        return TelegramSettings(
            _env_prefix="TELEGRAM_",  # pyright: ignore[reportCallIssue]
            _env_file=self.model_config.get("env_file"),  # pyright: ignore[reportCallIssue]
            database_url=self.telegram_database_url,
            database_user=self.database_user,
            private_hosts=self.private_hosts,
            azure_client_id=self.azure_client_id,
            azure_client_secret=self.azure_client_secret,
            azure_tenant_id=self.azure_tenant_id,
            migration_lock_wait_seconds=self.migration_lock_wait_seconds,
            require_authenticated_principal=self.require_authenticated_principal,
            tool_caller_application_ids=self.tool_caller_application_ids,
            telegram_api_id=self.telegram_api_id,
            telegram_api_hash=self.telegram_api_hash,
            telegram_session_key=self.telegram_session_key,
        )

    def for_youtube(self) -> YoutubeSettings:
        """The YouTube archive's own settings, the same way. Only asked for when `youtube_enabled()` said yes, so a
        missing database here is a caller that skipped the question — refused by name rather than by pydantic."""
        if self.youtube_database_url is None:
            raise ValueError(
                "YOUTUBE_DATABASE_URL is not set, so the YouTube archive is not part of this process — "
                "there is no settings object to build for it."
            )
        return YoutubeSettings(
            _env_prefix="YOUTUBE_",  # pyright: ignore[reportCallIssue]
            _env_file=self.model_config.get("env_file"),  # pyright: ignore[reportCallIssue]
            database_url=self.youtube_database_url,
            database_user=self.database_user,
            private_hosts=self.private_hosts,
            azure_client_id=self.azure_client_id,
            azure_client_secret=self.azure_client_secret,
            azure_tenant_id=self.azure_tenant_id,
            migration_lock_wait_seconds=self.migration_lock_wait_seconds,
            require_authenticated_principal=self.require_authenticated_principal,
            tool_caller_application_ids=self.tool_caller_application_ids,
            # Not the process's list, which holds the pocket: this package's REST writes and spends. Read as
            # YOUTUBE_REST_CALLER_APPLICATION_IDS, like `/telegram`'s.
        )


    def for_alerts(self) -> AlertsSettings:
        """The alerts package's own settings, the same way, and asked for only when `alerts_enabled()` said yes."""
        if self.alerts_database_url is None:
            raise ValueError(
                "ALERTS_DATABASE_URL is not set, so the alerts package is not part of this process — "
                "there is no settings object to build for it."
            )
        return AlertsSettings(
            _env_prefix="ALERTS_",  # pyright: ignore[reportCallIssue]
            _env_file=self.model_config.get("env_file"),  # pyright: ignore[reportCallIssue]
            database_url=self.alerts_database_url,
            database_user=self.database_user,
            private_hosts=self.private_hosts,
            azure_client_id=self.azure_client_id,
            azure_client_secret=self.azure_client_secret,
            azure_tenant_id=self.azure_tenant_id,
            migration_lock_wait_seconds=self.migration_lock_wait_seconds,
            require_authenticated_principal=self.require_authenticated_principal,
            tool_caller_application_ids=self.tool_caller_application_ids,
            # Not the process's REST list either: this package's REST writes the rules that decide who is told.
            # Read as ALERTS_REST_CALLER_APPLICATION_IDS.
        )


    def for_strategies(self) -> StrategiesSettings:
        """The strategy engine's own settings, the same way, and asked for only when `strategies_enabled()` said yes."""
        if self.strategies_database_url is None:
            raise ValueError(
                "STRATEGIES_DATABASE_URL is not set, so the strategy engine is not part of this process — "
                "there is no settings object to build for it."
            )
        return StrategiesSettings(
            _env_prefix="STRATEGIES_",  # pyright: ignore[reportCallIssue]
            _env_file=self.model_config.get("env_file"),  # pyright: ignore[reportCallIssue]
            database_url=self.strategies_database_url,
            database_user=self.database_user,
            private_hosts=self.private_hosts,
            azure_client_id=self.azure_client_id,
            azure_client_secret=self.azure_client_secret,
            azure_tenant_id=self.azure_tenant_id,
            migration_lock_wait_seconds=self.migration_lock_wait_seconds,
            require_authenticated_principal=self.require_authenticated_principal,
            tool_caller_application_ids=self.tool_caller_application_ids,
            # Not the process's REST list: the pocket reads archives, and this package is the operator's research.
            # Read as STRATEGIES_REST_CALLER_APPLICATION_IDS.
        )

    def for_automations(self) -> AutomationsSettings:
        """The automations package's own settings, asked for only when `automations_enabled()` said yes."""
        if self.automations_database_url is None:
            raise ValueError(
                "AUTOMATIONS_DATABASE_URL is not set, so the automations package is not part of this process — "
                "there is no settings object to build for it."
            )
        return AutomationsSettings(
            _env_prefix="AUTOMATIONS_",  # pyright: ignore[reportCallIssue]
            _env_file=self.model_config.get("env_file"),  # pyright: ignore[reportCallIssue]
            database_url=self.automations_database_url,
            database_user=self.database_user,
            private_hosts=self.private_hosts,
            azure_client_id=self.azure_client_id,
            azure_client_secret=self.azure_client_secret,
            azure_tenant_id=self.azure_tenant_id,
            migration_lock_wait_seconds=self.migration_lock_wait_seconds,
            require_authenticated_principal=self.require_authenticated_principal,
            tool_caller_application_ids=self.tool_caller_application_ids,
            # Its REST, operator-action, writer and runner lists are its own: AUTOMATIONS_REST_CALLER_APPLICATION_IDS,
            # …_OPERATOR_ACTION_…, …_WRITER_…, …_RUNNER_….
        )


class _YoutubeSwitch(BaseSettings):
    """The one setting the assembly reads at import time, alone: whether to mount the YouTube archive is decided before
    `Settings()` — which refuses to build without the other seven databases — has anywhere to run."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    youtube_database_url: str | None = None


def youtube_enabled() -> bool:
    """Whether this process serves the YouTube archive: its database is configured, and nothing else decides it."""
    configured = _YoutubeSwitch().youtube_database_url
    return configured is not None and bool(configured.strip())


class _AlertsSwitch(BaseSettings):
    """The same one setting for the alerts package, read alone and at import time."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    alerts_database_url: str | None = None


def alerts_enabled() -> bool:
    """Whether this process serves the alerts package: its database is configured, and nothing else decides it."""
    configured = _AlertsSwitch().alerts_database_url
    return configured is not None and bool(configured.strip())


class _StrategiesSwitch(BaseSettings):
    """The same one setting for the strategy engine, read alone and at import time."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    strategies_database_url: str | None = None


def strategies_enabled() -> bool:
    """Whether this process serves the strategy engine: its database is configured, and nothing else decides it."""
    configured = _StrategiesSwitch().strategies_database_url
    return configured is not None and bool(configured.strip())


class _AutomationsSwitch(BaseSettings):
    """The same one setting for the automations package, read alone and at import time."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    automations_database_url: str | None = None


def automations_enabled() -> bool:
    """Whether this process serves the automations package: its database is configured, and nothing else decides it."""
    configured = _AutomationsSwitch().automations_database_url
    return configured is not None and bool(configured.strip())
