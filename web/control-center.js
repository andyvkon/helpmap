"use strict";
const form = document.getElementById("monitor-form");
const token = document.getElementById("monitor-token");
const button = document.getElementById("monitor-load");
const status = document.getElementById("monitor-status");
const result = document.getElementById("metrics");
const number = value => Number.isFinite(value) ? value.toLocaleString("en-US") : "Not available";

function cards(id, items) {
  const target = document.getElementById(id);
  target.replaceChildren();
  for (const [label, value] of items) {
    const card = document.createElement("div");
    const term = document.createElement("dt");
    term.textContent = label;
    const data = document.createElement("dd");
    data.textContent = value;
    card.append(term, data);
    target.append(card);
  }
}

function render(data) {
  document.getElementById("window-note").textContent =
    data.measurement_window + "; " + data.aggregation_scope + ".";
  cards("summary-metrics", [
    ["API responses", number(data.api_responses_observed)],
    ["Observed exceptions", number(data.application_exceptions_observed)],
    ["Control Center authorization denials", number(data.control_center_authorization_denials)],
    ["Process uptime (s)", number(data.uptime_seconds)],
    ["SQLite main file (bytes)", number(data.resource_database_main_file_bytes)],
    ...Object.entries(data.response_latency_bucket_upper_ms).map(([name, value]) => [
      name + " latency upper bucket (ms)", number(value)
    ]),
    ["Responses over 60 s", number(data.latency_overflow_count)]
  ]);
  cards("status-classes", Object.entries(data.http_status_classes).map(([key, value]) => [key, number(value)]));
  const labels = {"401": "401 Unauthorized", "403": "403 Forbidden", "404": "404 Not found",
    "405": "405 Method not allowed", "422": "422 Invalid request", "429": "429 Too many requests"};
  cards("response-indicators", Object.entries(data.response_indicators).map(([key, value]) => [
    labels[key] || key, number(value)
  ]));
  const list = document.getElementById("limitations");
  list.replaceChildren();
  for (const text of [
    ...Object.values(data.definitions),
    data.resource_database_size_note,
    "Visitor analytics: not enabled. Threat detection: not enabled. Host monitoring: not enabled. MFA: not verified."
  ]) {
    const item = document.createElement("li");
    item.textContent = text;
    list.append(item);
  }
  const analytics = data.anonymous_event_analytics;
  const available = analytics && analytics.enabled;
  const heading = document.createElement("li");
  heading.textContent = "Anonymous event analytics: " + (analytics?.status || "not available");
  list.append(heading);
  if (analytics) {
    for (const text of Object.values(analytics.definitions || {})) {
      const item = document.createElement("li");
      item.textContent = text;
      list.append(item);
    }
  }
  if (available) {
    cards("event-counts", Object.entries(analytics.event_counts).map(([key, value]) => [key.replaceAll("_", " "), number(value)]));
    cards("category-counts", Object.entries(analytics.category_counts).map(([key, value]) => [key, number(value)]));
    document.getElementById("analytics-metrics").hidden = false;
    document.getElementById("analytics-suppressed").textContent = number(analytics.small_category_buckets_suppressed) + " small category bucket(s) suppressed.";
  }
  result.hidden = false;
}

function clearMetrics() {
  result.hidden = true;
  for (const id of ["summary-metrics", "status-classes", "response-indicators", "limitations", "event-counts", "category-counts"]) {
    document.getElementById(id).replaceChildren();
  }
  document.getElementById("window-note").textContent = "";
  document.getElementById("analytics-metrics").hidden = true;
  document.getElementById("analytics-suppressed").textContent = "";
}

window.addEventListener("pagehide", () => {
  token.value = "";
  clearMetrics();
  status.textContent = "No private metrics loaded.";
});

form.addEventListener("submit", async event => {
  event.preventDefault();
  clearMetrics();
  button.disabled = true;
  status.textContent = "Loading private aggregate metrics…";
  const credential = token.value;
  token.value = "";
  try {
    const response = await fetch("/api/v2/control-center/summary", {
      method: "GET", headers: {"X-HelpMap-Scoped-Token": credential}, cache: "no-store",
      credentials: "same-origin"
    });
    if (response.status === 401) {
      status.textContent = "Authorization failed. Re-enter a valid Control Center or admin token.";
      return;
    }
    if (!response.ok) throw new Error("Request failed");
    render(await response.json());
    status.textContent = "Metrics loaded. Re-enter token to refresh.";
  } catch {
    status.textContent = "Metrics are unavailable. Please try again.";
  } finally {
    button.disabled = false;
  }
});
