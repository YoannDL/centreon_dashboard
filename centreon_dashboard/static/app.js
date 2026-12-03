"use strict";
// All DOM is built with createElement/textContent: data from the monitoring API is never parsed as HTML.

const PAGE_SIZE = 25;
const state = { page: 1, total: 0, timer: null };
const $ = (id) => document.getElementById(id);

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined && text !== null) node.textContent = String(text);
  if (className) node.className = className;
  return node;
}

function filterParams() {
  const params = new URLSearchParams();
  const host = $("host-filter").value;
  const search = $("search").value.trim();
  const states = [...document.querySelectorAll("#state-filter input:checked")].map((i) => i.value);
  if (host) params.set("host", host);
  if (search) params.set("search", search);
  if (states.length) params.set("states", states.join(","));
  return params;
}

async function getJSON(url) {
  const response = await fetch(url, { headers: { Accept: "application/json" } });
  let body = null;
  try { body = await response.json(); } catch { /* non-JSON error page */ }
  if (!response.ok) throw new Error((body && body.error) || `Request failed (HTTP ${response.status})`);
  return body;
}

function showError(message) {
  const banner = $("error-banner");
  banner.textContent = message;
  banner.classList.toggle("d-none", !message);
}

function since(iso) {
  if (!iso) return "–";
  const seconds = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000);
  if (Number.isNaN(seconds)) return "–";
  if (seconds < 3600) return `${Math.floor(seconds / 60)}m`;
  if (seconds < 86400) return `${Math.floor(seconds / 3600)}h ${Math.floor((seconds % 3600) / 60)}m`;
  return `${Math.floor(seconds / 86400)}d ${Math.floor((seconds % 86400) / 3600)}h`;
}

function statusBadge(status) {
  return el("span", status, `badge badge-${status}`);
}

function renderRows(services) {
  const body = $("services");
  body.replaceChildren();
  if (!services.length) {
    const row = el("tr");
    const cell = el("td", "No services match these filters.", "text-center text-body-secondary py-4");
    cell.colSpan = 6;
    row.append(cell);
    body.append(row);
    return;
  }
  for (const svc of services) {
    const row = el("tr");
    row.tabIndex = 0;
    const statusCell = el("td");
    statusCell.append(statusBadge(svc.status));
    row.append(
      statusCell,
      el("td", svc.host.name),
      el("td", svc.host.address),
      el("td", svc.name),
      el("td", svc.output, "output"),
      el("td", since(svc.last_change)),
    );
    row.querySelector(".output").title = svc.output;
    row.addEventListener("click", () => openDetail(svc.id));
    row.addEventListener("keydown", (e) => { if (e.key === "Enter") openDetail(svc.id); });
    body.append(row);
  }
}

function renderSummary(summary) {
  for (const node of document.querySelectorAll(".summary-value")) {
    node.textContent = summary[node.dataset.status] ?? 0;
  }
}

function renderPager(meta) {
  state.total = meta.total;
  const pages = Math.max(1, Math.ceil(meta.total / meta.limit));
  const first = meta.total ? (meta.page - 1) * meta.limit + 1 : 0;
  const last = Math.min(meta.page * meta.limit, meta.total);
  $("page-info").textContent = `${first}–${last} of ${meta.total} services · page ${meta.page}/${pages}`;
  $("prev").disabled = meta.page <= 1;
  $("next").disabled = meta.page >= pages;
}

async function loadHosts() {
  const data = await getJSON("/api/hosts");
  const select = $("host-filter");
  const current = select.value;
  select.replaceChildren(el("option", "All hosts"));
  select.firstChild.value = "";
  for (const host of data.result) {
    const option = el("option", host.name);
    option.value = host.name;
    select.append(option);
  }
  select.value = current;
}

async function refresh() {
  const params = filterParams();
  $("export").href = `/api/export.csv?${params}`;
  params.set("page", state.page);
  params.set("limit", PAGE_SIZE);
  try {
    const data = await getJSON(`/api/services?${params}`);
    renderRows(data.result);
    renderSummary(data.summary);
    renderPager(data.meta);
    $("last-updated").textContent = `Updated ${new Date().toLocaleTimeString()}`;
    showError("");
  } catch (err) {
    showError(`Could not load services: ${err.message}`);
  }
}

async function openDetail(id) {
  try {
    const svc = await getJSON(`/api/services/${encodeURIComponent(id)}`);
    $("detail-title").textContent = `${svc.host.name} / ${svc.name}`;
    const list = $("detail-body");
    list.replaceChildren();
    const rows = [
      ["Status", statusBadge(svc.status)],
      ["Host", svc.host.name],
      ["Address", svc.host.address],
      ["Service", svc.name],
      ["Output", svc.output],
      ["Last change", svc.last_change ? new Date(svc.last_change).toLocaleString() : "–"],
      ["Acknowledged", svc.acknowledged ? "Yes" : "No"],
      ["In downtime", svc.in_downtime ? "Yes" : "No"],
    ];
    for (const [label, value] of rows) {
      const dd = el("dd", null, "col-sm-8");
      if (value instanceof Node) dd.append(value); else dd.textContent = value || "–";
      list.append(el("dt", label, "col-sm-4"), dd);
    }
    $("detail").showModal();
  } catch (err) {
    showError(`Could not load service details: ${err.message}`);
  }
}

function setTheme(theme) {
  document.documentElement.dataset.bsTheme = theme;
  $("theme-toggle").textContent = theme === "dark" ? "Light mode" : "Dark mode";
  localStorage.setItem("theme", theme);
}

function scheduleRefresh() {
  clearInterval(state.timer);
  const seconds = Number(document.body.dataset.refreshSeconds) || 0;
  if ($("auto-refresh").checked && seconds > 0) state.timer = setInterval(refresh, seconds * 1000);
}

function resetAndRefresh() {
  state.page = 1;
  refresh();
}

document.addEventListener("DOMContentLoaded", () => {
  const prefersDark = window.matchMedia("(prefers-color-scheme: dark)").matches;
  setTheme(localStorage.getItem("theme") || (prefersDark ? "dark" : "light"));
  $("theme-toggle").addEventListener("click", () =>
    setTheme(document.documentElement.dataset.bsTheme === "dark" ? "light" : "dark"));

  let debounce;
  $("search").addEventListener("input", () => { clearTimeout(debounce); debounce = setTimeout(resetAndRefresh, 300); });
  $("host-filter").addEventListener("change", resetAndRefresh);
  $("state-filter").addEventListener("change", resetAndRefresh);
  $("filters").addEventListener("submit", (e) => e.preventDefault());
  $("prev").addEventListener("click", () => { state.page -= 1; refresh(); });
  $("next").addEventListener("click", () => { state.page += 1; refresh(); });
  $("detail-close").addEventListener("click", () => $("detail").close());
  $("auto-refresh").addEventListener("change", scheduleRefresh);

  loadHosts().catch((err) => showError(`Could not load hosts: ${err.message}`));
  refresh();
  scheduleRefresh();
});
