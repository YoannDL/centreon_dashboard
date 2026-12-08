"""Data providers.

A provider exposes one method, ``services()``, returning every monitored service
as a list of dicts with this shape::

    {
        "id": "12-34",              # "<host_id>-<service_id>"
        "host": {"id": 12, "name": "web-01.example.test", "address": "192.0.2.10"},
        "name": "HTTP",
        "status": "CRITICAL",       # one of STATUSES
        "output": "plugin output",
        "last_change": "2026-01-01T10:00:00+00:00" or None,
        "acknowledged": False,
        "in_downtime": False,
    }
"""

from __future__ import annotations

from ..config import Config

# Ordered from most to least severe; the index is the sort key.
STATUSES = ("CRITICAL", "WARNING", "UNKNOWN", "PENDING", "OK")


class ProviderError(RuntimeError):
    """A provider failed. The message is safe to show to end users."""


def make_provider(cfg: Config):
    if cfg.provider == "centreon":
        from .centreon import CentreonProvider

        return CentreonProvider(cfg)
    from .mock import MockProvider

    return MockProvider()
