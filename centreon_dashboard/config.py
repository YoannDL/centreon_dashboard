"""Configuration, read from environment variables only."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from urllib.parse import urlparse

PROVIDERS = ("mock", "centreon")
_TRUE = {"1", "true", "yes", "on"}
_FALSE = {"0", "false", "no", "off"}


class ConfigError(ValueError):
    """Raised when the environment does not describe a usable configuration."""


@dataclass(frozen=True)
class Config:
    provider: str = "mock"
    centreon_url: str = ""
    centreon_api_version: str = "latest"
    centreon_username: str = ""
    centreon_password: str = ""
    centreon_token: str = ""
    # True, False, or a path to a CA bundle (passed to requests as `verify`).
    centreon_verify_tls: bool | str = True
    centreon_timeout: float = 10.0
    cache_ttl: float = 30.0
    refresh_seconds: int = 60

    @classmethod
    def from_env(cls, environ: Mapping[str, str] | None = None) -> Config:
        env = os.environ if environ is None else environ

        def get(name: str, default: str = "") -> str:
            return env.get(name, default).strip()

        cfg = cls(
            provider=get("DASHBOARD_PROVIDER", "mock").lower(),
            centreon_url=get("CENTREON_URL").rstrip("/"),
            centreon_api_version=get("CENTREON_API_VERSION", "latest"),
            centreon_username=get("CENTREON_USERNAME"),
            centreon_password=env.get("CENTREON_PASSWORD", ""),
            centreon_token=get("CENTREON_TOKEN"),
            centreon_verify_tls=_parse_verify(get("CENTREON_VERIFY_TLS", "true")),
            centreon_timeout=_parse_number("CENTREON_TIMEOUT", get("CENTREON_TIMEOUT", "10"), 1, 120),
            cache_ttl=_parse_number("CENTREON_CACHE_TTL", get("CENTREON_CACHE_TTL", "30"), 0, 3600),
            refresh_seconds=int(
                _parse_number("DASHBOARD_REFRESH_SECONDS", get("DASHBOARD_REFRESH_SECONDS", "60"), 0, 3600)
            ),
        )
        cfg.validate()
        return cfg

    def validate(self) -> None:
        if self.provider not in PROVIDERS:
            raise ConfigError(f"DASHBOARD_PROVIDER must be one of {', '.join(PROVIDERS)}")
        if self.provider != "centreon":
            return
        url = urlparse(self.centreon_url)
        if url.scheme not in ("http", "https") or not url.netloc:
            raise ConfigError("CENTREON_URL must be an http(s) URL, e.g. https://centreon.example.test/centreon")
        if not self.centreon_token and not (self.centreon_username and self.centreon_password):
            raise ConfigError("Set CENTREON_TOKEN, or both CENTREON_USERNAME and CENTREON_PASSWORD")
        if not self.centreon_api_version.replace(".", "").isalnum():
            raise ConfigError("CENTREON_API_VERSION must look like 'latest' or '24.10'")


def _parse_verify(value: str) -> bool | str:
    lowered = value.lower()
    if lowered in _TRUE:
        return True
    if lowered in _FALSE:
        return False
    return value  # treated as a CA bundle path


def _parse_number(name: str, value: str, low: float, high: float) -> float:
    try:
        number = float(value)
    except ValueError:
        raise ConfigError(f"{name} must be a number") from None
    if not low <= number <= high:
        raise ConfigError(f"{name} must be between {low:g} and {high:g}")
    return number
