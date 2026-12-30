"use strict";
const form = document.getElementById("monitor-form");
const token = document.getElementById("monitor-token");
const button = document.getElementById("monitor-load");
const status = document.getElementById("monitor-status");
const result = document.getElementById("metrics");
let exportData=null;
const windowInput=document.getElementById("analytics-window"),customWindow=document.getElementById("custom-window");
windowInput.addEventListener("change",()=>{const custom=windowInput.value==="custom";customWindow.hidden=!custom;document.getElementById("custom-window-label").hidden=!custom;customWindow.required=custom;});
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
  const mapLabels={nearby:"ZIP / city / map-center search",viewport:"Viewport points",viewport_counts:"Viewport counts",state_coverage:"State coverage",national_statistics:"National statistics",legacy_list:"Legacy list"};
  const mapRows=Object.entries(mapLabels).filter(([key])=>Object.hasOwn(data.map_read_group_metrics||{},key)).map(([key,label])=>{
    const item=data.map_read_group_metrics[key];
    const p95=item.success_latency_p95_upper_ms==null?(item.success_latency_overflow_count>0?"Above 60 s":"Not available"):number(item.success_latency_p95_upper_ms)+" ms";
    return [label,number(item.successful_responses)+" successful / "+number(item.responses)+" responses · "+number(item.responses_429)+" HTTP 429 · "+number(item.exceptions)+" exceptions · p95 "+p95];
  });
  cards("map-read-metrics",mapRows.length?mapRows:[["Map operation metrics","Not available"]]);
  cards("security-signals",Object.entries(data.passive_security_signals||{}).map(([k,v])=>[k.replaceAll("_"," "),number(v)]));
  const workerLabels={worker_user_cpu_seconds:"Worker user CPU (cumulative seconds)",worker_system_cpu_seconds:"Worker system CPU (cumulative seconds)",worker_peak_rss_bytes:"Peak worker RSS (MiB)",worker_current_rss_bytes:"Current worker RSS (MiB)",worker_python_threads:"Active Python threads",worker_open_fd_count:"Open worker descriptors (approx.)",data_volume_total_bytes:"Data filesystem total (GiB)",data_volume_available_bytes:"Data filesystem available (GiB)"};
  const worker=data.worker_process_health;
  document.getElementById("worker-health-note").textContent=data.worker_process_health_note||"Not available";
  cards("worker-health",worker?Object.entries(workerLabels).map(([key,label])=>{
    const value=worker[key],divisor=key.startsWith("data_volume")?1073741824:key.endsWith("_bytes")?1048576:1;
    return [label,Number.isFinite(value)?number(Math.round(value/divisor*100)/100):"Not available"];
  }):[]);
  const host=data.host_snapshot;
  document.getElementById("host-status").textContent="Status: "+(host?.status||"not available");
  cards("host-metrics",host?.status==="fresh"?Object.entries(host.metrics).map(([k,v])=>[k.replaceAll("_"," "),typeof v==="boolean"?(v?"Yes":"No"):number(v)]):[]);
  const list = document.getElementById("limitations");
  list.replaceChildren();
  for (const text of [
    ...Object.values(data.definitions),
    data.resource_database_size_note,
    "Visitor identification: not enabled. Security indicators are passive; exact-IP controls are separate and owner-restricted. Host snapshot: "+(data.host_monitoring||"not enabled")+". MFA: not verified."
  ]) {
    const item = document.createElement("li");
    item.textContent = text;
    list.append(item);
  }
  const visit=data.visit_metrics;
  document.getElementById("visit-metrics-note").textContent=visit?.definition||"Not available";
  cards("visit-metrics",visit?.status==="enabled"?[
    ["Opt-in sessions",visit.sessions===null?"Suppressed":number(visit.sessions)],
    ["Estimated active minutes",visit.active_minutes===null?"Suppressed":number(visit.active_minutes)],
    ["Visitor region","Unknown (not inferred)"],
    ...(visit.page_action_device||[]).map(r=>[r.event.replaceAll("_"," ")+" · "+r.bucket,number(r.count)])
  ]:[["Status",visit?.status||"Not available"]]);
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
    cards("language-counts",Object.entries(analytics.language_counts||{}).map(([key,value])=>[key,number(value)]));
    cards("viewport-counts",Object.entries(analytics.viewport_counts||{}).map(([key,value])=>[key,number(value)]));
    cards("arrival-counts",Object.entries(analytics.arrival_counts||{}).map(([key,value])=>[key.replaceAll("_"," "),number(value)]));
    cards("selected-state-counts",Object.entries(analytics.selected_state_counts||{}).map(([key,value])=>[key,number(value)]));
    cards("daily-counts",(analytics.daily_activity_counts||[]).map(row=>[row.utc_date,row.events===null?"Suppressed":number(row.events)]));
    cards("comparison-counts",Object.entries(analytics.previous_event_counts||{}).map(([key,value])=>[key.replaceAll("_"," "),number(value)]));
    document.getElementById("comparison-note").textContent=analytics.comparison_available?"Previous equal reporting window. A zero count is not a unique visitor count.":"Comparison unavailable: preceding window exceeds retained aggregates.";
    exportData=analytics;document.getElementById("analytics-export").disabled=false;
    document.getElementById("analytics-metrics").hidden = false;
    document.getElementById("analytics-suppressed").textContent = number(analytics.small_category_buckets_suppressed) + " small category bucket(s), "+number(analytics.small_context_buckets_suppressed||0)+" small context bucket(s) suppressed.";
  }
  result.hidden = false;
}

function clearMetrics() {
  result.hidden = true;
  for (const id of ["summary-metrics", "status-classes", "response-indicators", "map-read-metrics", "limitations", "event-counts", "category-counts", "language-counts", "viewport-counts", "arrival-counts", "selected-state-counts", "daily-counts", "comparison-counts", "host-metrics", "worker-health", "security-signals", "visit-metrics"]) {
    document.getElementById(id).replaceChildren();
  }
  document.getElementById("window-note").textContent = "";
  document.getElementById("analytics-metrics").hidden = true;
  document.getElementById("visit-metrics-note").textContent="";
  document.getElementById("analytics-suppressed").textContent = "";
  document.getElementById("worker-health-note").textContent="";document.getElementById("host-status").textContent="";document.getElementById("comparison-note").textContent="";exportData=null;document.getElementById("analytics-export").disabled=true;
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
    const response = await fetch("/api/v2/control-center/summary?window_hours="+encodeURIComponent(windowInput.value==="custom"?customWindow.value:windowInput.value), {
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

// Export only the already authorized, suppressed aggregate summary, not raw rows or identifiers.
document.getElementById("analytics-export").addEventListener("click",()=>{
  if(!exportData?.enabled)return;
  const rows=[["window_hours","dimension","bucket","count"]];
  const h=exportData.window_hours;
  for(const [k,v] of Object.entries(exportData.event_counts||{}))rows.push([h,"event",k,v]);
  for(const [k,v] of Object.entries(exportData.category_counts||{}))rows.push([h,"category",k,v]);
  for(const [k,v] of Object.entries(exportData.language_counts||{}))rows.push([h,"language",k,v]);
  for(const [k,v] of Object.entries(exportData.viewport_counts||{}))rows.push([h,"viewport",k,v]);
  for(const [k,v] of Object.entries(exportData.arrival_counts||{}))rows.push([h,"arrival",k,v]);
  for(const [k,v] of Object.entries(exportData.selected_state_counts||{}))rows.push([h,"selected_state",k,v]);
  for(const d of exportData.daily_activity_counts||[])rows.push([h,"utc_day",d.utc_date,d.events===null?"suppressed":d.events]);
  for(const [k,v] of Object.entries(exportData.previous_event_counts||{}))rows.push([h,"previous_event",k,v]);
  const csv=rows.map(r=>r.map(v=>'"'+String(v).replaceAll('"','""')+'"').join(",")).join("\r\n");
  const url=URL.createObjectURL(new Blob([csv],{type:"text/csv;charset=utf-8"}));const a=document.createElement("a");a.href=url;a.download="HelpMap_aggregate_analytics.csv";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
});
