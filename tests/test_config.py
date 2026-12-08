import pytest

from centreon_dashboard.config import Config, ConfigError

CENTREON = {
    "DASHBOARD_PROVIDER": "centreon",
    "CENTREON_URL": "https://centreon.example.test/centreon/",
    "CENTREON_USERNAME": "reader",
    "CENTREON_PASSWORD": "pw",
}


def test_defaults_use_mock_provider():
    cfg = Config.from_env({})
    assert cfg.provider == "mock"
    assert cfg.centreon_verify_tls is True
    assert cfg.refresh_seconds == 60


def test_centreon_config_parses_and_strips_trailing_slash():
    cfg = Config.from_env({**CENTREON, "CENTREON_TIMEOUT": "5", "CENTREON_CACHE_TTL": "0"})
    assert cfg.centreon_url == "https://centreon.example.test/centreon"
    assert cfg.centreon_timeout == 5
    assert cfg.cache_ttl == 0


@pytest.mark.parametrize(
    ("value", "expected"),
    [("true", True), ("1", True), ("FALSE", False), ("no", False), ("/etc/ssl/ca.pem", "/etc/ssl/ca.pem")],
)
def test_verify_tls_parsing(value, expected):
    assert Config.from_env({**CENTREON, "CENTREON_VERIFY_TLS": value}).centreon_verify_tls == expected


def test_static_token_is_enough():
    env = {"DASHBOARD_PROVIDER": "centreon", "CENTREON_URL": "https://c.example.test", "CENTREON_TOKEN": "t"}
    assert Config.from_env(env).centreon_token == "t"


@pytest.mark.parametrize(
    "env",
    [
        {"DASHBOARD_PROVIDER": "nagios"},
        {**CENTREON, "CENTREON_URL": "ftp://centreon.example.test"},
        {**CENTREON, "CENTREON_URL": ""},
        {**CENTREON, "CENTREON_PASSWORD": ""},
        {**CENTREON, "CENTREON_TIMEOUT": "abc"},
        {**CENTREON, "CENTREON_TIMEOUT": "0"},
        {**CENTREON, "CENTREON_API_VERSION": "../x"},
        {"DASHBOARD_REFRESH_SECONDS": "-5"},
    ],
)
def test_invalid_config_is_rejected(env):
    with pytest.raises(ConfigError):
        Config.from_env(env)


def test_errors_do_not_echo_secrets():
    with pytest.raises(ConfigError) as exc:
        Config.from_env({**CENTREON, "CENTREON_PASSWORD": "", "CENTREON_TOKEN": ""})
    assert "pw" not in str(exc.value)
