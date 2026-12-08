"""Deterministic demo data (documentation-only IPs and .test host names)."""

from __future__ import annotations

import random
from datetime import UTC, datetime, timedelta

HOSTS = (
    "web-01",
    "web-02",
    "api-01",
    "api-02",
    "db-01",
    "db-02",
    "cache-01",
    "queue-01",
    "lb-01",
    "mail-01",
    "backup-01",
    "monitor-01",
)
# check -> (output when OK, output when not OK); formatted with a 0-100 value.
CHECKS = {
    "Ping": ("rta={:.1f}ms, lost 0%", "rta={:.0f}ms, lost 60%"),
    "CPU": ("CPU usage {:.0f}%", "CPU usage {:.0f}% (threshold 80%)"),
    "Memory": ("Memory usage {:.0f}%", "Memory usage {:.0f}% (threshold 80%)"),
    "Disk /": ("Disk / used {:.0f}%", "Disk / used {:.0f}% (threshold 80%)"),
    "HTTP": ("HTTP/1.1 200 OK - {:.0f} ms", "HTTP/1.1 503 Service Unavailable - {:.0f} ms"),
    "SSH": ("OpenSSH_9.6 - {:.0f} ms", "connection refused after {:.0f} ms"),
}


class MockProvider:
    def __init__(self, seed: int = 42, now: datetime | None = None):
        self._services = _generate(seed, now or datetime.now(UTC))

    def services(self) -> list[dict]:
        return self._services


def _generate(seed: int, now: datetime) -> list[dict]:
    rng = random.Random(seed)  # noqa: S311 - demo data, not security-sensitive
    services = []
    for host_index, short_name in enumerate(HOSTS, start=1):
        host = {
            "id": host_index,
            "name": f"{short_name}.example.test",
            "address": f"192.0.2.{10 + host_index}",
        }
        for service_index, (check, (ok_text, problem_text)) in enumerate(CHECKS.items(), start=1):
            status = rng.choices(
                ("OK", "WARNING", "CRITICAL", "UNKNOWN", "PENDING"),
                weights=(78, 9, 7, 4, 2),
            )[0]
            value = rng.uniform(1, 99)
            if status == "OK":
                output = "OK - " + ok_text.format(value * 0.7)
            elif status in ("WARNING", "CRITICAL"):
                output = f"{status} - " + problem_text.format(80 + value / 5)
            elif status == "UNKNOWN":
                output = "UNKNOWN - check timed out after 30s"
            else:
                output = "Waiting for first check"
            last_change = None if status == "PENDING" else now - timedelta(minutes=rng.randint(1, 60 * 24 * 7))
            services.append(
                {
                    "id": f"{host_index}-{host_index * 100 + service_index}",
                    "host": host,
                    "name": check,
                    "status": status,
                    "output": output,
                    "last_change": last_change.isoformat(timespec="seconds") if last_change else None,
                    "acknowledged": status in ("WARNING", "CRITICAL") and rng.random() < 0.3,
                    "in_downtime": rng.random() < 0.05,
                }
            )
    return services
