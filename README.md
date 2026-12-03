# centreon_dashboard

[![CI](https://github.com/YoannDL/centreon_dashboard/actions/workflows/ci.yml/badge.svg)](https://github.com/YoannDL/centreon_dashboard/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

A small, read-only web dashboard that shows the status of services monitored by
[Centreon](https://www.centreon.com/). It lists every service sorted by severity, with
summary counters, filters, a detail view and CSV export. It's meant as a quick
"what is broken right now" screen for an ops team or a wall display.

It ships with a **demo mode** (deterministic fake data) so you can try it without a
Centreon server, and a **Centreon connector** for the Centreon Web REST API v2.

![Dashboard screenshot (demo data)](docs/screenshot.png)

> **Status of the Centreon connector:** it is written against the official Centreon Web
> OpenAPI specification (version 26.10) and covered by tests that use a fake HTTP
> session. It has **not yet been verified against a live Centreon server**. If you run
> it against one, please open an issue with the result.

> This project is not affiliated with, endorsed by, or sponsored by Centreon.
> "Centreon" is a trademark of its owner and is used here only to describe compatibility.

## Features

- Services sorted by severity (Critical, Warning, Unknown, Pending, OK), paginated
- Summary counters computed over **all** matching services, not just the visible page
- Filter by host, status and free-text search; CSV export of the filtered set
- Service detail dialog, dark mode, auto-refresh, error banner when the backend fails
- Strict Content-Security-Policy, no CDN, no inline scripts, no `innerHTML`
- Config from environment variables only; Docker image runs gunicorn as non-root

## Quick start

Demo mode, no Centreon needed:

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e .
flask --app "centreon_dashboard:create_app()" run
```

Open <http://127.0.0.1:5000>.

With Docker:

```bash
docker build -t centreon-dashboard .
docker run --rm -p 8000:8000 centreon-dashboard                      # demo data
docker run --rm -p 8000:8000 --env-file .env centreon-dashboard     # real Centreon
```

## Connecting to Centreon

Copy `.env.example` to `.env`, then set:

```bash
DASHBOARD_PROVIDER=centreon
CENTREON_URL=https://centreon.example.test/centreon
CENTREON_USERNAME=dashboard-readonly
CENTREON_PASSWORD=...
```

Use a dedicated read-only account, and put the dashboard behind authentication.
See [SECURITY.md](SECURITY.md).

### Configuration

| Variable | Default | Description |
|---|---|---|
| `DASHBOARD_PROVIDER` | `mock` | `mock` (demo data) or `centreon` |
| `CENTREON_URL` | | Centreon web root, e.g. `https://centreon.example.test/centreon` |
| `CENTREON_API_VERSION` | `latest` | Version segment for monitoring endpoints (`latest`, `24.10`, ...) |
| `CENTREON_USERNAME` / `CENTREON_PASSWORD` | | Credentials for `POST /api/login` |
| `CENTREON_TOKEN` | | Static token sent as `X-AUTH-TOKEN` instead of logging in |
| `CENTREON_VERIFY_TLS` | `true` | `true`, `false`, or a path to a CA bundle |
| `CENTREON_TIMEOUT` | `10` | HTTP timeout in seconds |
| `CENTREON_CACHE_TTL` | `30` | Seconds to cache the service list (`0` disables) |
| `DASHBOARD_REFRESH_SECONDS` | `60` | Browser auto-refresh interval (`0` disables) |

### How the connector talks to Centreon

1. `POST {CENTREON_URL}/api/login` with
   `{"security": {"credentials": {"login": ..., "password": ...}}}`; the token is read
   from `security.token`. Skipped when `CENTREON_TOKEN` is set.
2. `GET {CENTREON_URL}/api/{version}/monitoring/resources?types=["service"]&page=N&limit=500`
   with the `X-AUTH-TOKEN` header, following pages until a short page is returned.
3. On HTTP 401 it logs in again once (Centreon expires idle tokens after an hour).

The full service list is cached for `CENTREON_CACHE_TTL` seconds; filtering, sorting
and pagination happen in the dashboard. That keeps the API load to one sweep per TTL
and is fine for a few thousand services.

## HTTP API

| Endpoint | Description |
|---|---|
| `GET /api/services` | `host`, `states` (comma list), `search`, `page`, `limit` (1-500). Returns `result`, `meta`, `summary` |
| `GET /api/services/<host_id>-<service_id>` | One service |
| `GET /api/hosts` | Hosts with service and problem counts |
| `GET /api/export.csv` | Same filters as `/api/services`, all matches |
| `GET /healthz` | Liveness probe |

Invalid parameters return HTTP 400 with `{"error": "..."}`; upstream failures return 502.

## Development

```bash
pip install -e ".[dev]"
ruff check . && ruff format --check .
pytest
```

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE) © Yoann Lutchmeenaraidoo. Bootstrap CSS (vendored under
`centreon_dashboard/static/vendor/`) is © The Bootstrap Authors, MIT licensed.
