# Contributing

Issues and pull requests are welcome.

## Set up

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

## Before opening a pull request

```bash
ruff check .
ruff format --check .
pytest
```

CI runs the same commands on Python 3.11-3.13 and builds the Docker image.

## Guidelines

- Keep the connector read-only. Changes that write to Centreon (acknowledge,
  downtime, check) need a separate design discussion first.
- Never put real hostnames, IPs, URLs or credentials in code, tests or docs.
  Use `example.test` names and `192.0.2.0/24` addresses.
- Build DOM with `textContent`/`createElement`; do not add `innerHTML` or inline
  scripts (the CSP blocks them).
- Use [Conventional Commits](https://www.conventionalcommits.org/) for messages.
