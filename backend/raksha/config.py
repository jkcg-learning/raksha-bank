"""Load and validate private runtime configuration."""

from functools import lru_cache
from typing import Literal

from cryptography.fernet import Fernet
from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Hold server-only settings loaded from environment or the project env file."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)
    database_url: str = "postgresql+psycopg://raksha:raksha-local@localhost:5432/raksha"
    token_encryption_key: SecretStr
    master_bank_url: str = "https://bank.kyber.vc"
    master_system_token: SecretStr = SecretStr("")
    allowed_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    secure_cookies: bool = False
    chat_require_selection: bool = True
    chat_confirm_strict: bool = True
    security_session_pauses: bool = True
    security_adaptive_scan: bool = True
    llm_provider: Literal["mistral", "openrouter"] = "mistral"
    # "agent": deepagents planner + subagents (default). "classifier": the earlier one-call router.
    chat_engine: Literal["agent", "classifier"] = "agent"
    chat_kill_switch: bool = False
    chat_daily_calls: int = Field(default=40, ge=1, le=2000)
    chat_guest_pool_calls: int = Field(default=200, ge=1, le=2000)
    chat_breaker_epoch: int = Field(default=0, ge=0)
    # Restrict each credential to its own HTTPS origin, even after a provider switch.
    openrouter_api_key: SecretStr = SecretStr("")
    openrouter_endpoint: str = Field(
        default="https://openrouter.ai/api/v1/chat/completions",
        pattern=r"^https://openrouter[.]ai/[a-zA-Z0-9_./-]+$",
    )
    openrouter_model: str = Field(default="mistralai/mistral-small-2603", pattern=r"^\S+$")
    mistral_endpoint: str = Field(
        default="https://api.mistral.ai/v1/chat/completions",
        pattern=r"^https://api[.]mistral[.]ai/[a-zA-Z0-9_./-]+$",
    )
    mistral_api_key: SecretStr = SecretStr("")
    mistral_model: str = "mistral-small-latest"
    mistral_budget_eur: float = Field(default=10, ge=0, le=10)
    mistral_call_reserve_eur: float = Field(default=0.005, ge=0.005)
    bootstrap_file: str = "private/bootstrap.json"
    # Hosted one-off import: the same JSON as the bootstrap file, set as a temporary secret
    # variable, consumed by the pre-deploy step, then deleted. Never logged.
    bootstrap_json: SecretStr = SecretStr("")
    # Number of trusted reverse proxies that append to X-Forwarded-For in front of the API:
    # 0 = use the TCP peer, 1 = local nginx, 3 = Railway (edge adds two). Never trust more hops
    # than really exist, or clients can spoof their address.
    trusted_proxy_hops: int = Field(default=0, ge=0, le=5)
    rate_limits_enabled: bool = True
    # Signup limits. The per-IP ceiling is generous because the venue puts many
    # legitimate users (and the organizer's signup checks) behind one NAT address, so a
    # tight per-IP cap would block real new users. A single browser is still bounded by
    # the per-session cap, and the whole bank by the global cap, which protect the shared
    # master-bank signup path against spam. All three are tunable from the environment.
    signup_ip_per_hour: int = Field(default=60, ge=1, le=10000)
    signup_session_per_hour: int = Field(default=2, ge=1, le=1000)
    signup_global_per_hour: int = Field(default=30, ge=1, le=10000)

    def cipher(self) -> Fernet:
        """Build the authenticated cipher, failing immediately for an invalid key."""
        return Fernet(self.token_encryption_key.get_secret_value().encode())

    @property
    def origins(self) -> set[str]:
        """Return the explicitly allowed website origins."""
        return {value.strip().rstrip("/") for value in self.allowed_origins.split(",")}

    @property
    def model_key(self) -> SecretStr:
        """Use only the explicitly selected provider's credential."""
        return (
            self.openrouter_api_key if self.llm_provider == "openrouter" else self.mistral_api_key
        )


@lru_cache
def settings() -> Settings:
    """Return validated process settings."""
    result = Settings()  # type: ignore[call-arg]
    result.cipher()
    return result
