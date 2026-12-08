# Security

## Deployment model

This dashboard has **no built-in authentication or authorisation**. Anyone who can
reach it can see every service status it can read from Centreon.

- Run it behind a reverse proxy that enforces authentication (SSO/OIDC, mTLS,
  or at minimum basic auth over HTTPS), or on a network only trusted users can reach.
- Give it a **dedicated, read-only Centreon account** (or an API token tied to one),
  limited by Centreon ACLs to the hosts and services it should show.
- Keep `CENTREON_VERIFY_TLS=true`. If Centreon uses an internal CA, point
  `CENTREON_VERIFY_TLS` at the CA bundle instead of disabling verification.
- Pass credentials through environment variables or your orchestrator's secret
  store. Never commit a `.env` file.

## What the app does to limit risk

- Read-only: the connector only calls `POST /api/login` and
  `GET /api/{version}/monitoring/resources`.
- Strict Content-Security-Policy (no inline scripts, no third-party origins);
  Bootstrap CSS is vendored, nothing is loaded from a CDN.
- The browser builds the page with `textContent` only, so data coming from
  monitored hosts (plugin output, names) is never interpreted as HTML.
- Query parameters are validated (HTTP 400 on bad input); CSV export neutralises
  spreadsheet formulas.
- Upstream errors are reported with generic messages; credentials, tokens and
  internal URLs are not returned to the browser or written to logs.
- The container runs as a non-root user under gunicorn (no Flask debug server).

## Reporting a vulnerability

Please use GitHub's private vulnerability reporting ("Report a vulnerability"
under the repository's **Security** tab) rather than opening a public issue.
