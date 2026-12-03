import csv
import io

import pytest

from centreon_dashboard import create_app
from centreon_dashboard.config import Config
from centreon_dashboard.providers import ProviderError


def svc(sid, host, name, status, output="ok"):
    return {
        "id": sid,
        "host": {"id": int(sid.split("-")[0]), "name": host, "address": "192.0.2.1"},
        "name": name,
        "status": status,
        "output": output,
        "last_change": None,
        "acknowledged": False,
        "in_downtime": False,
    }


SERVICES = [
    svc("1-1", "web-01.example.test", "HTTP", "OK"),
    svc("1-2", "web-01.example.test", "CPU", "CRITICAL", "CPU 99%"),
    svc("2-3", "db-01.example.test", "Disk", "WARNING", '=HYPERLINK("http://example.test")'),
    svc("2-4", "db-01.example.test", "Ping", "OK"),
    svc("3-5", "<img src=x onerror=alert(1)>", "SSH", "UNKNOWN"),
]


class StaticProvider:
    def __init__(self, services=SERVICES, error=None):
        self._services, self._error = services, error

    def services(self):
        if self._error:
            raise self._error
        return self._services


@pytest.fixture
def client():
    return create_app(Config(), StaticProvider()).test_client()


def test_index_has_strict_csp_and_no_inline_script(client):
    response = client.get("/")
    assert response.status_code == 200
    csp = response.headers["Content-Security-Policy"]
    assert "script-src 'self'" in csp and "unsafe-inline" not in csp
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    html = response.get_data(as_text=True)
    assert "<script>" not in html and "cdn." not in html
    assert html.count('src="/static/app.js"') == 1


def test_healthz(client):
    assert client.get("/healthz").get_json() == {"status": "ok"}


def test_services_sorted_by_severity_with_summary_over_all_matches(client):
    body = client.get("/api/services?limit=2").get_json()
    assert [s["status"] for s in body["result"]] == ["CRITICAL", "WARNING"]
    assert body["meta"] == {"page": 1, "limit": 2, "total": 5}
    assert body["summary"] == {"CRITICAL": 1, "WARNING": 1, "UNKNOWN": 1, "PENDING": 0, "OK": 2}


def test_services_pagination(client):
    body = client.get("/api/services?limit=2&page=3").get_json()
    assert len(body["result"]) == 1
    assert body["summary"]["OK"] == 2


def test_services_filters(client):
    body = client.get("/api/services?host=db-01.example.test&states=ok,warning").get_json()
    assert {s["id"] for s in body["result"]} == {"2-3", "2-4"}
    body = client.get("/api/services?search=cpu 99").get_json()
    assert [s["id"] for s in body["result"]] == ["1-2"]


@pytest.mark.parametrize(
    "query",
    ["page=0", "page=abc", "limit=0", "limit=501", "limit=-1", "states=BROKEN", "search=" + "x" * 201],
)
def test_services_rejects_bad_input(client, query):
    response = client.get(f"/api/services?{query}")
    assert response.status_code == 400
    assert "error" in response.get_json()


def test_service_detail(client):
    assert client.get("/api/services/1-2").get_json()["name"] == "CPU"
    assert client.get("/api/services/9-9").status_code == 404
    assert client.get("/api/services/abc").status_code == 400


def test_hosts(client):
    hosts = client.get("/api/hosts").get_json()["result"]
    db = next(h for h in hosts if h["name"] == "db-01.example.test")
    assert db["services"] == 2 and db["problems"] == 1


def test_export_csv_neutralises_formulas_and_applies_filters(client):
    response = client.get("/api/export.csv?host=db-01.example.test")
    assert response.mimetype == "text/csv"
    assert "attachment" in response.headers["Content-Disposition"]
    rows = list(csv.reader(io.StringIO(response.get_data(as_text=True))))
    assert rows[0][0] == "Host"
    assert len(rows) == 3
    assert rows[1][4].startswith("'=HYPERLINK")


def test_provider_error_returns_502_with_safe_message():
    app = create_app(Config(), StaticProvider(error=ProviderError("Could not reach the Centreon API")))
    response = app.test_client().get("/api/services")
    assert response.status_code == 502
    assert response.get_json() == {"error": "Could not reach the Centreon API"}


def test_unexpected_error_does_not_leak_details():
    app = create_app(Config(), StaticProvider(error=RuntimeError("secret internal path /etc/x")))
    response = app.test_client().get("/api/services")
    assert response.status_code == 500
    assert "secret" not in response.get_data(as_text=True)


def test_unknown_route_is_json_404(client):
    response = client.get("/nope")
    assert response.status_code == 404
    assert "error" in response.get_json()


def test_default_mock_provider_is_deterministic_and_uses_reserved_names():
    a = create_app(Config()).test_client().get("/api/services?limit=500").get_json()
    b = create_app(Config()).test_client().get("/api/services?limit=500").get_json()
    assert [(s["id"], s["status"]) for s in a["result"]] == [(s["id"], s["status"]) for s in b["result"]]
    for s in a["result"]:
        assert s["host"]["name"].endswith(".example.test")
        assert s["host"]["address"].startswith("192.0.2.")
