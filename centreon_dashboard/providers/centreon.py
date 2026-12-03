"""Read-only connector for the Centreon Web REST API v2.

Endpoints used (Centreon Web OpenAPI 26.10):
  POST {root}/api/login                                 -> security.token
  GET  {root}/api/{version}/monitoring/resources?types=["service"]&page=N&limit=M
The token is sent in the X-AUTH-TOKEN header.
"""

from __future__ import annotations

import logging
import threading
import time

import requests

from ..config import Config
from . import STATUSES, ProviderError

log = logging.getLogger(__name__)

PAGE_SIZE = 500
MAX_PAGES = 200  # hard stop: 100k services


class CentreonProvider:
    def __init__(self, cfg: Config, session: requests.Session | None = None):
        self._cfg = cfg
        self._session = session or requests.Session()
        self._session.headers.update({"Accept": "application/json", "User-Agent": "centreon-dashboard"})
        self._static_token = bool(cfg.centreon_token)
        self._token = cfg.centreon_token or None
        self._cache: list[dict] | None = None
        self._cache_at = 0.0
        # ponytail: one lock serialises refreshes; fine for a dashboard, not for a busy API proxy.
        self._lock = threading.Lock()

    def services(self) -> list[dict]:
        with self._lock:
            if self._cache is not None and time.monotonic() - self._cache_at < self._cfg.cache_ttl:
                return self._cache
            self._cache = self._fetch_all()
            self._cache_at = time.monotonic()
            return self._cache

    # -- HTTP ---------------------------------------------------------------

    def _fetch_all(self) -> list[dict]:
        url = f"{self._cfg.centreon_url}/api/{self._cfg.centreon_api_version}/monitoring/resources"
        services: list[dict] = []
        for page in range(1, MAX_PAGES + 1):
            body = self._get(url, {"types": '["service"]', "page": page, "limit": PAGE_SIZE})
            items = body.get("result")
            if not isinstance(items, list):
                raise ProviderError("Unexpected response from the Centreon API")
            services.extend(_normalise(item) for item in items if isinstance(item, dict))
            if len(items) < PAGE_SIZE:
                return services
        log.warning("Centreon: stopped after %d pages", MAX_PAGES)
        return services

    def _get(self, url: str, params: dict) -> dict:
        if self._token is None:
            self._login()
        response = self._send("GET", url, params=params, headers={"X-AUTH-TOKEN": self._token})
        if response.status_code == 401 and not self._static_token:
            self._login()  # token expired (idle > 1h): log in again, once
            response = self._send("GET", url, params=params, headers={"X-AUTH-TOKEN": self._token})
        if response.status_code in (401, 403):
            raise ProviderError("Centreon rejected the credentials")
        return _json(response)

    def _login(self) -> None:
        if self._static_token:
            raise ProviderError("Centreon rejected the credentials")
        payload = {
            "security": {"credentials": {"login": self._cfg.centreon_username, "password": self._cfg.centreon_password}}
        }
        response = self._send("POST", f"{self._cfg.centreon_url}/api/login", json=payload)
        if response.status_code in (400, 401, 403):
            raise ProviderError("Centreon rejected the credentials")
        token = (_json(response).get("security") or {}).get("token")
        if not isinstance(token, str) or not token:
            raise ProviderError("Unexpected response from the Centreon API")
        self._token = token

    def _send(self, method: str, url: str, **kwargs) -> requests.Response:
        try:
            return self._session.request(
                method,
                url,
                timeout=self._cfg.centreon_timeout,
                verify=self._cfg.centreon_verify_tls,
                allow_redirects=False,
                **kwargs,
            )
        except requests.RequestException as exc:
            # Log the exception type only: messages can contain URLs and, for some adapters, headers.
            log.warning("Centreon request failed: %s", type(exc).__name__)
            raise ProviderError("Could not reach the Centreon API") from None


def _json(response: requests.Response) -> dict:
    if not 200 <= response.status_code < 300:
        log.warning("Centreon returned HTTP %s", response.status_code)
        raise ProviderError(f"Centreon API returned HTTP {response.status_code}")
    try:
        body = response.json()
    except ValueError:
        raise ProviderError("Unexpected response from the Centreon API") from None
    if not isinstance(body, dict):
        raise ProviderError("Unexpected response from the Centreon API")
    return body


def _normalise(item: dict) -> dict:
    parent = item.get("parent") or {}
    status = (item.get("status") or {}).get("name")
    host_id = item.get("host_id") or parent.get("id")
    service_id = item.get("service_id") or item.get("id")
    return {
        "id": f"{host_id}-{service_id}",
        "host": {"id": host_id, "name": parent.get("name") or "", "address": parent.get("fqdn") or ""},
        "name": item.get("name") or "",
        "status": status if status in STATUSES else "UNKNOWN",
        "output": item.get("information") or "",
        "last_change": item.get("last_status_change"),
        "acknowledged": bool(item.get("is_acknowledged")),
        "in_downtime": bool(item.get("is_in_downtime")),
    }
