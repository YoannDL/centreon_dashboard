import json

import pytest
import requests

from centreon_dashboard.config import Config
from centreon_dashboard.providers import ProviderError
from centreon_dashboard.providers import centreon as centreon_module
from centreon_dashboard.providers.centreon import CentreonProvider

BASE = "https://centreon.example.test/centreon"
RESOURCES = f"{BASE}/api/latest/monitoring/resources"


class FakeResponse:
    def __init__(self, status_code=200, body=None, text=None):
        self.status_code = status_code
        self._body = body
        self._text = text

    def json(self):
        if self._text is not None:
            return json.loads(self._text)
        return self._body


class FakeSession:
    """Plays back queued responses and records every request."""

    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = []
        self.headers = {}

    def request(self, method, url, **kwargs):
        self.calls.append({"method": method, "url": url, **kwargs})
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def resource(service_id, host_id=7, status="CRITICAL"):
    return {
        "type": "service",
        "id": service_id,
        "host_id": host_id,
        "service_id": service_id,
        "name": f"svc-{service_id}",
        "parent": {"id": host_id, "name": "web-01.example.test", "fqdn": "192.0.2.7"},
        "status": {"code": 2, "name": status, "severity_code": 1},
        "information": "CRITICAL - down",
        "last_status_change": "2026-01-01T10:00:00+00:00",
        "is_acknowledged": True,
        "is_in_downtime": False,
    }


def login_ok(token="tok-1"):
    return FakeResponse(200, {"contact": {"id": 1}, "security": {"token": token}})


def page(items):
    return FakeResponse(200, {"result": items, "meta": {"page": 1, "limit": 500, "total": len(items)}})


def make(session, **overrides):
    values = {
        "provider": "centreon",
        "centreon_url": BASE,
        "centreon_username": "reader",
        "centreon_password": "secret-pw",
        "cache_ttl": 30,
        **overrides,
    }
    return CentreonProvider(Config(**values), session=session)


def test_login_then_list_services_with_token_header():
    session = FakeSession(login_ok(), page([resource(1)]))
    services = make(session).services()

    login, listing = session.calls
    assert login["method"] == "POST" and login["url"] == f"{BASE}/api/login"
    assert login["json"] == {"security": {"credentials": {"login": "reader", "password": "secret-pw"}}}
    assert listing["url"] == RESOURCES
    assert listing["params"]["types"] == '["service"]'
    assert listing["headers"] == {"X-AUTH-TOKEN": "tok-1"}
    for call in session.calls:
        assert call["verify"] is True and call["timeout"] == 10.0 and call["allow_redirects"] is False

    assert services == [
        {
            "id": "7-1",
            "host": {"id": 7, "name": "web-01.example.test", "address": "192.0.2.7"},
            "name": "svc-1",
            "status": "CRITICAL",
            "output": "CRITICAL - down",
            "last_change": "2026-01-01T10:00:00+00:00",
            "acknowledged": True,
            "in_downtime": False,
        }
    ]


def test_follows_pagination(monkeypatch):
    monkeypatch.setattr(centreon_module, "PAGE_SIZE", 2)
    session = FakeSession(login_ok(), page([resource(1), resource(2)]), page([resource(3)]))
    services = make(session).services()
    assert [s["id"] for s in services] == ["7-1", "7-2", "7-3"]
    assert [c["params"]["page"] for c in session.calls[1:]] == [1, 2]


def test_relogs_in_once_on_401():
    session = FakeSession(login_ok("old"), FakeResponse(401), login_ok("new"), page([resource(1)]))
    assert len(make(session).services()) == 1
    assert session.calls[-1]["headers"] == {"X-AUTH-TOKEN": "new"}


def test_gives_up_after_second_401():
    session = FakeSession(login_ok(), FakeResponse(401), login_ok(), FakeResponse(401))
    with pytest.raises(ProviderError, match="rejected the credentials"):
        make(session).services()


def test_static_token_skips_login_and_never_relogs():
    session = FakeSession(page([resource(1)]))
    make(session, centreon_token="static", centreon_username="", centreon_password="").services()
    assert [c["method"] for c in session.calls] == ["GET"]
    assert session.calls[0]["headers"] == {"X-AUTH-TOKEN": "static"}

    session = FakeSession(FakeResponse(401))
    with pytest.raises(ProviderError, match="rejected"):
        make(session, centreon_token="static").services()
    assert len(session.calls) == 1


def test_bad_credentials():
    with pytest.raises(ProviderError, match="rejected the credentials"):
        make(FakeSession(FakeResponse(401))).services()


def test_network_error_message_does_not_leak_internals():
    error = requests.ConnectionError("HTTPSConnectionPool(host='10.1.2.3', port=443) password=secret-pw")
    with pytest.raises(ProviderError) as exc:
        make(FakeSession(error)).services()
    assert str(exc.value) == "Could not reach the Centreon API"
    assert exc.value.__cause__ is None and exc.value.__suppress_context__


def test_server_error_and_bad_json():
    with pytest.raises(ProviderError, match="HTTP 500"):
        make(FakeSession(login_ok(), FakeResponse(500))).services()
    with pytest.raises(ProviderError, match="Unexpected response"):
        make(FakeSession(login_ok(), FakeResponse(200, text="<html>"))).services()
    with pytest.raises(ProviderError, match="Unexpected response"):
        make(FakeSession(login_ok(), FakeResponse(200, {"oops": 1}))).services()
    with pytest.raises(ProviderError, match="Unexpected response"):
        make(FakeSession(FakeResponse(200, {"security": {}}))).services()


def test_cache_ttl(monkeypatch):
    clock = [1000.0]
    monkeypatch.setattr(centreon_module.time, "monotonic", lambda: clock[0])
    session = FakeSession(login_ok(), page([resource(1)]), page([resource(1), resource(2)]))
    provider = make(session, cache_ttl=30)
    assert len(provider.services()) == 1
    clock[0] += 10
    assert len(provider.services()) == 1  # cached
    clock[0] += 30
    assert len(provider.services()) == 2  # refreshed, token reused
    assert [c["method"] for c in session.calls] == ["POST", "GET", "GET"]


def test_tls_settings_are_passed_through():
    session = FakeSession(login_ok(), page([]))
    make(session, centreon_verify_tls="/etc/ssl/ca.pem", centreon_timeout=3).services()
    assert all(c["verify"] == "/etc/ssl/ca.pem" and c["timeout"] == 3 for c in session.calls)


def test_unknown_status_is_mapped_to_unknown():
    session = FakeSession(login_ok(), page([resource(1, status="WEIRD")]))
    assert make(session).services()[0]["status"] == "UNKNOWN"
