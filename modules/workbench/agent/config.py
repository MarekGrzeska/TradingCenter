"""Settings, and the one mode switch this module refuses to leave ambiguous: identity off-machine, or password on
loopback, never neither. A tool server's whole setting is optional — unset is a module with no tools."""

from __future__ import annotations

from decimal import Decimal
from typing import Literal
from urllib.parse import parse_qs, urlparse

from pydantic import BaseModel, Field, ValidationInfo, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Same set market-data's config.py checks against — duplicated here as a requirement, not imported,
# because there is no shared library between modules.
_TLS_REQUIRING_SSLMODES = {"require", "verify-ca", "verify-full"}


class ModelCatalogueEntry(BaseModel):
    """One model this module can hand a turn to. Rates are per 1,000,000 tokens and `Decimal` rather than `float`, since
    summing thousands loses the pennies — and required, so a rateless entry stops the module rather than pricing at zero."""

    id: str
    # What OpenAI is actually asked for, kept separate from `id` because the two need not match: `id`
    # is this module's own stable identifier, outliving a model renamed or retired upstream.
    model: str
    display_name: str
    # Lower is cheaper. An explicit field rather than list order, because order in an env-supplied JSON
    # string is easy to get wrong silently.
    cost_rank: int
    input_rate_per_1m: Decimal
    output_rate_per_1m: Decimal

    @field_validator("id", "model", "display_name")
    @classmethod
    def _not_blank(cls, value: str, info: ValidationInfo) -> str:
        if not value.strip():
            raise ValueError(f"model catalogue entry {info.field_name!s} must not be blank")
        return value.strip()

    @field_validator("input_rate_per_1m", "output_rate_per_1m")
    @classmethod
    def _rate_is_positive(cls, value: Decimal, info: ValidationInfo) -> Decimal:
        if value <= 0:
            raise ValueError(
                f"model catalogue entry rate {info.field_name!s} must be positive, got {value}"
            )
        return value


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Out of the repr: a server's URL carries its role's password, and a failed validation prints the model.
    database_url: str = Field(repr=False)
    database_user: str | None = None
    azure_client_id: str | None = None
    azure_client_secret: str | None = None
    azure_tenant_id: str | None = None
    # How long this module waits for another process to finish migrating. Sized for the slow case, not
    # a dead one, which releases its lock with its connection. These tables are small; market-data's are not.
    migration_lock_wait_seconds: float = 300.0

    # Required, with no fallback to an ambient credential: OpenAI has no Entra identity to fall back to.
    # A module that started without this would accept a turn and fail after storing the operator's message.
    openai_api_key: str

    models: list[ModelCatalogueEntry] = Field(default_factory=list)
    default_model_id: str
    # Speech to text for voice messages, on the key above: AgenticEnglish's model, with its `languages` parameter.
    transcribe_model: str = "gpt-transcribe"

    # `sim` answers from the scenario file instead of OpenAI (`agent-simulated-model`): the end-to-end stack's model,
    # refused wherever DATABASE_USER is set. The key above stays required either way.
    provider: Literal["openai", "sim"] = "openai"
    sim_scenario: str | None = None

    # No `MARKET_MCP_*` since `one-process-per-security-boundary`: the candle archive is a package of this
    # process, and its eleven tools arrive as a local source the assembly hands in — no address, no token, no
    # timeout. The same is true of the teams tools, and neither can be unconfigured.

    # Unset means what it means for the two above, with the sharpest consequence: the module runs, reads
    # the archive, builds teams, and cannot see a position or send an order.
    trading_mcp_url: str | None = None
    trading_mcp_scope: str | None = None
    # The gateway's key, which trading-mcp checks of the services that call it on a server — there is no managed
    # identity there to present a scope with. Reaching a host named in `private_hosts` requires it.
    trading_mcp_api_key: str | None = None
    # Hosts on the container network of this machine (`PRIVATE_HOSTS`, comma-separated): reached with the key alone.
    private_hosts: str = ""
    # trading-mcp waits on the gateway for up to 30s, and a ceiling below that would time out this side
    # of an order that had already been sent — the one failure shape this must never produce silently.
    trading_mcp_request_timeout_seconds: float = 35.0

    # Mirrors market-data's own field and reasoning: a request without an identity, accepted because this
    # was left off, opens every session in the database — and every call that costs real money.
    require_authenticated_principal: bool = False

    @property
    def private_host_names(self) -> frozenset[str]:
        return frozenset(h.strip().lower() for h in self.private_hosts.split(",") if h.strip())

    @field_validator("database_url", "openai_api_key", "transcribe_model")
    @classmethod
    def _not_blank(cls, value: str, info: ValidationInfo) -> str:
        if not value.strip():
            raise ValueError(f"{str(info.field_name).upper()} is set but empty")
        return value.strip()

    @field_validator(
        "database_user",
        "trading_mcp_url",
        "trading_mcp_scope",
        "trading_mcp_api_key",
    )
    @classmethod
    def _blank_means_unset(cls, value: str | None) -> str | None:
        # `TRADING_MCP_URL=` left in a .env is the same intent as the line being absent: an empty string
        # is not a value, it is a line someone stopped filling.
        if value is None or not value.strip():
            return None
        return value.strip()

    @model_validator(mode="after")
    def _simulation_stays_local(self) -> Settings:
        if self.provider != "sim":
            return self
        if self.database_user is not None:
            raise ValueError(
                "AGENT_PROVIDER=sim is refused where DATABASE_USER is set — that is a deployment, and its conversation "
                "must not answer from a scenario file"
            )
        if self.sim_scenario is None or not self.sim_scenario.strip():
            raise ValueError("AGENT_PROVIDER=sim needs AGENT_SIM_SCENARIO, the scenario file it answers from")
        return self

    @model_validator(mode="after")
    def _database_mode_is_coherent(self) -> Settings:
        """Same two failures market-data's config.py refuses, duplicated rather than shared — this module
        owns its own database and its own guard on it."""
        parsed = urlparse(self.database_url)
        if self.database_user is not None:
            sslmode = parse_qs(parsed.query).get("sslmode", [None])[0]
            if sslmode not in _TLS_REQUIRING_SSLMODES:
                raise ValueError(
                    f"DATABASE_URL does not require TLS (sslmode={sslmode!r}). With "
                    "DATABASE_USER set this module connects to a database off this "
                    "machine, so the connection MUST be encrypted — set sslmode=require "
                    "(or verify-ca/verify-full)."
                )
            if parsed.username or parsed.password:
                raise ValueError(
                    "DATABASE_URL carries a username or password. With DATABASE_USER set "
                    "this module authenticates with an Entra token fetched at connection "
                    "time — a credential embedded in the URL is not read and should not "
                    "be there."
                )
            return self

        host = (parsed.hostname or "").lower()
        loopback = host == "localhost" or host.startswith("127.") or host == "::1"
        if not (loopback or host in self.private_host_names):
            raise ValueError(
                f"DATABASE_URL points at {host!r} with no DATABASE_USER set. Without an "
                "identity this module only connects to a database on this machine's "
                "loopback, or a host of PRIVATE_HOSTS — a remote database needs DATABASE_USER and an Entra identity."
            )
        if not loopback and not (parsed.username and parsed.password):
            raise ValueError(
                f"DATABASE_URL points at the private host {host!r} without a role and password. On a server "
                "this module connects as its own role, which owns its database — the URL must name it."
            )
        return self

    @model_validator(mode="after")
    def _tool_server_modes_are_coherent(self) -> Settings:
        """The third copy of the rule market-data set for its database: name one mode, or none, never
        both. Run once per server, and every message names the one it is about."""
        self.trading_mcp_url = _checked_server(
            "TRADING_MCP",
            self.trading_mcp_url,
            self.trading_mcp_scope,
            api_key=self.trading_mcp_api_key,
            private_hosts=self.private_host_names,
        )
        return self

    @model_validator(mode="after")
    def _catalogue_is_coherent(self) -> Settings:
        if not self.models:
            raise ValueError(
                "MODELS is empty — the module has no model to offer a session, and "
                "specs/agent-models requires a catalogue a wybierak can be built from."
            )
        ids = [m.id for m in self.models]
        if len(ids) != len(set(ids)):
            raise ValueError(f"MODELS has duplicate model ids: {ids}")
        if self.default_model_id not in ids:
            raise ValueError(
                f"DEFAULT_MODEL_ID {self.default_model_id!r} is not among the configured "
                f"model ids {ids} — a session with no model chosen would have nothing to "
                "fall back to."
            )
        return self


def _checked_server(
    prefix: str,
    url: str | None,
    scope: str | None,
    *,
    api_key: str | None = None,
    private_hosts: frozenset[str] = frozenset(),
) -> str | None:
    """One tool server's mode, refused rather than guessed. Returns the URL with any trailing slash
    removed, or `None` for a server this module simply does not have."""
    if url is None:
        if scope is not None:
            raise ValueError(
                f"{prefix}_SCOPE is set but {prefix}_URL is not — a scope names the "
                "audience of a token for a server this module has no address for. Set "
                "the URL, or unset the scope to run without that server's tools."
            )
        return None

    url = url.rstrip("/")
    host = (urlparse(url).hostname or "").lower()
    is_loopback = host == "localhost" or host.startswith("127.") or host == "::1"

    if host in private_hosts:
        if scope is not None:
            raise ValueError(
                f"{prefix}_SCOPE is set but {prefix}_URL points at {host!r}, a private host of this machine — "
                f"a scope names a token for a remote server; unset {prefix}_SCOPE."
            )
        if not api_key:
            raise ValueError(
                f"{prefix}_URL points at {host!r}, a private host, with no {prefix}_API_KEY — the tool server "
                "admits a service on the internal network only by its key."
            )
        return url

    if scope is not None:
        if is_loopback:
            raise ValueError(
                f"{prefix}_SCOPE is set but {prefix}_URL points at loopback ({url!r}) — "
                f"a scope belongs to a remote tool server; unset {prefix}_SCOPE for "
                "local development, or point the URL at the remote instance it names a "
                "token for."
            )
        return url

    if not is_loopback:
        raise ValueError(
            f"{prefix}_URL points at {host!r} with no {prefix}_SCOPE set. Without a "
            "scope this module only reaches a tool server on this machine's loopback — "
            f"a remote one needs {prefix}_SCOPE and the managed identity it is "
            "requested for."
        )
    return url
