"""JSON and CSV endpoints."""

from __future__ import annotations

import csv
import io
import re

from flask import Blueprint, Response, current_app, jsonify, request

from .providers import STATUSES

bp = Blueprint("api", __name__, url_prefix="/api")

SERVICE_ID = re.compile(r"^\d{1,10}-\d{1,10}$")
MAX_SEARCH = 200
MAX_LIMIT = 500


class BadRequest(ValueError):
    pass


@bp.errorhandler(BadRequest)
def _bad_request(exc: BadRequest):
    return jsonify(error=str(exc)), 400


def _services() -> list[dict]:
    return current_app.extensions["dashboard_provider"].services()


def _int_arg(name: str, default: int, low: int, high: int) -> int:
    raw = request.args.get(name, "")
    if raw == "":
        return default
    if not raw.isdigit() or not low <= int(raw) <= high:
        raise BadRequest(f"'{name}' must be an integer between {low} and {high}")
    return int(raw)


def _filtered() -> list[dict]:
    host = request.args.get("host", "")
    search = request.args.get("search", "").strip().lower()
    if len(host) > 255 or len(search) > MAX_SEARCH:
        raise BadRequest("filter value too long")
    raw_states = request.args.get("states", "")
    states = {s.strip().upper() for s in raw_states.split(",") if s.strip()}
    if not states <= set(STATUSES):
        raise BadRequest(f"'states' must be a comma-separated list of {', '.join(STATUSES)}")

    def keep(svc: dict) -> bool:
        if host and svc["host"]["name"] != host:
            return False
        if states and svc["status"] not in states:
            return False
        if search:
            haystack = f"{svc['host']['name']} {svc['host']['address']} {svc['name']} {svc['output']}".lower()
            return search in haystack
        return True

    rank = {status: i for i, status in enumerate(STATUSES)}
    matches = [svc for svc in _services() if keep(svc)]
    matches.sort(key=lambda s: (rank[s["status"]], s["host"]["name"], s["name"]))
    return matches


@bp.get("/services")
def list_services():
    page = _int_arg("page", 1, 1, 100_000)
    limit = _int_arg("limit", 25, 1, MAX_LIMIT)
    matches = _filtered()
    summary = dict.fromkeys(STATUSES, 0)
    for svc in matches:
        summary[svc["status"]] += 1
    start = (page - 1) * limit
    return jsonify(
        result=matches[start : start + limit],
        meta={"page": page, "limit": limit, "total": len(matches)},
        summary=summary,
    )


@bp.get("/services/<service_id>")
def get_service(service_id: str):
    if not SERVICE_ID.match(service_id):
        raise BadRequest("service id must look like '<host_id>-<service_id>'")
    for svc in _services():
        if svc["id"] == service_id:
            return jsonify(svc)
    return jsonify(error="service not found"), 404


@bp.get("/hosts")
def list_hosts():
    hosts: dict[str, dict] = {}
    for svc in _services():
        entry = hosts.setdefault(svc["host"]["name"], {**svc["host"], "services": 0, "problems": 0})
        entry["services"] += 1
        entry["problems"] += svc["status"] != "OK"
    return jsonify(result=sorted(hosts.values(), key=lambda h: h["name"]))


@bp.get("/export.csv")
def export_csv():
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["Host", "Address", "Service", "Status", "Output", "Last change", "Acknowledged", "In downtime"])
    for svc in _filtered():
        writer.writerow(
            _safe_cell(v)
            for v in (
                svc["host"]["name"],
                svc["host"]["address"],
                svc["name"],
                svc["status"],
                svc["output"],
                svc["last_change"] or "",
                svc["acknowledged"],
                svc["in_downtime"],
            )
        )
    return Response(
        out.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": 'attachment; filename="services.csv"'},
    )


def _safe_cell(value) -> str:
    """Neutralise spreadsheet formulas (CSV/formula injection)."""
    text = str(value)
    if text and text[0] in "=+-@\t\r":
        return "'" + text
    return text
