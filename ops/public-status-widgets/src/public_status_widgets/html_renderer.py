"""HTML, CSS, and JavaScript renderers for static status widgets."""

from __future__ import annotations

import json
from html import escape
from typing import Any, Mapping


def render_embed_page(
    aggregate: Mapping[str, Any],
    title: str | None = None,
    css_href: str = "status-widget.css",
    js_src: str = "status-widget.js",
) -> str:
    """Render a complete embeddable HTML document."""

    page_title = title or str(aggregate.get("title") or "Public Ops Status")
    data_json = json.dumps(_public_data(aggregate), sort_keys=True, separators=(",", ":"))
    return "\n".join(
        [
            "<!doctype html>",
            '<html lang="en">',
            "<head>",
            '  <meta charset="utf-8">',
            '  <meta name="viewport" content="width=device-width, initial-scale=1">',
            f"  <title>{escape(page_title)}</title>",
            f'  <link rel="stylesheet" href="{escape(css_href)}">',
            "</head>",
            "<body>",
            render_status_widget(aggregate, title=page_title),
            f'  <script type="application/json" id="public-status-data">{_script_safe_json(data_json)}</script>',
            f'  <script src="{escape(js_src)}" defer></script>',
            "</body>",
            "</html>",
            "",
        ]
    )


def render_status_widget(aggregate: Mapping[str, Any], title: str | None = None) -> str:
    """Render the embeddable status widget body."""

    page_title = title or str(aggregate.get("title") or "Public Ops Status")
    overall_status = str(aggregate.get("overall_status") or "unknown")
    overall_label = str(aggregate.get("overall_label") or "Unknown")
    summary = str(aggregate.get("summary") or "")
    updated_at = aggregate.get("updated_at")
    uptime_average = aggregate.get("uptime_average")
    active_count = int(aggregate.get("active_incident_count") or 0)

    services_html = "\n".join(_render_service(service) for service in aggregate.get("services", []))
    if not services_html:
        services_html = '<li class="psw-empty">No services reported.</li>'

    events_html = "\n".join(_render_event(event) for event in aggregate.get("recent_events", []))
    if not events_html:
        events_html = '<li class="psw-empty">No recent incidents or maintenance events.</li>'

    uptime_text = "Not reported" if uptime_average is None else f"{float(uptime_average):.3f}%"
    updated_text = "Not reported" if not updated_at else str(updated_at)

    return f"""  <main class="psw-widget" data-status="{escape(overall_status)}">
    <header class="psw-header">
      <div>
        <p class="psw-eyebrow">Public Ops Status</p>
        <h1>{escape(page_title)}</h1>
      </div>
      <span class="psw-pill" data-status="{escape(overall_status)}">{escape(overall_label)}</span>
    </header>
    <p class="psw-summary">{escape(summary)}</p>
    <section class="psw-metrics" aria-label="Status summary">
      <div>
        <span class="psw-metric-label">Uptime average</span>
        <strong>{escape(uptime_text)}</strong>
      </div>
      <div>
        <span class="psw-metric-label">Active events</span>
        <strong>{active_count}</strong>
      </div>
      <div>
        <span class="psw-metric-label">Updated</span>
        <strong class="psw-time" data-timestamp="{escape(updated_text)}">{escape(updated_text)}</strong>
      </div>
    </section>
    <section class="psw-section" aria-label="Services">
      <h2>Services</h2>
      <ul class="psw-service-list">
{services_html}
      </ul>
    </section>
    <section class="psw-section" aria-label="Recent events">
      <h2>Recent Events</h2>
      <ul class="psw-event-list">
{events_html}
      </ul>
    </section>
  </main>"""


def render_widget_css() -> str:
    """Render compact widget CSS."""

    return """html {
  color-scheme: light;
  background: #f6f8fa;
}

body {
  margin: 0;
  font-family: ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  color: #24292f;
  background: #f6f8fa;
}

.psw-widget {
  box-sizing: border-box;
  width: min(100%, 720px);
  margin: 0 auto;
  padding: 20px;
  background: #ffffff;
  border: 1px solid #d0d7de;
  border-radius: 8px;
}

.psw-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
}

.psw-eyebrow {
  margin: 0 0 4px;
  color: #57606a;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0;
  text-transform: uppercase;
}

.psw-header h1 {
  margin: 0;
  font-size: 24px;
  line-height: 1.18;
}

.psw-pill {
  flex: 0 0 auto;
  min-width: 108px;
  padding: 7px 10px;
  border-radius: 999px;
  color: #ffffff;
  background: #6e7781;
  font-size: 13px;
  font-weight: 700;
  text-align: center;
}

.psw-pill[data-status="operational"],
.psw-dot[data-status="operational"] {
  background: #2da44e;
}

.psw-pill[data-status="maintenance"],
.psw-dot[data-status="maintenance"] {
  background: #0969da;
}

.psw-pill[data-status="degraded"],
.psw-dot[data-status="degraded"] {
  background: #bf8700;
}

.psw-pill[data-status="partial_outage"],
.psw-dot[data-status="partial_outage"] {
  background: #bc4c00;
}

.psw-pill[data-status="major_outage"],
.psw-dot[data-status="major_outage"] {
  background: #cf222e;
}

.psw-summary {
  margin: 14px 0 18px;
  color: #57606a;
  line-height: 1.45;
}

.psw-metrics {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
  margin-bottom: 18px;
}

.psw-metrics > div {
  min-width: 0;
  padding: 10px;
  border: 1px solid #d8dee4;
  border-radius: 8px;
  background: #f6f8fa;
}

.psw-metric-label {
  display: block;
  margin-bottom: 3px;
  color: #57606a;
  font-size: 12px;
}

.psw-metrics strong {
  display: block;
  overflow-wrap: anywhere;
  font-size: 15px;
}

.psw-section {
  margin-top: 16px;
}

.psw-section h2 {
  margin: 0 0 8px;
  font-size: 15px;
}

.psw-service-list,
.psw-event-list {
  display: grid;
  gap: 8px;
  padding: 0;
  margin: 0;
  list-style: none;
}

.psw-service,
.psw-event,
.psw-empty {
  border: 1px solid #d8dee4;
  border-radius: 8px;
  background: #ffffff;
}

.psw-service {
  display: grid;
  grid-template-columns: 12px 1fr auto;
  gap: 10px;
  align-items: center;
  padding: 10px;
}

.psw-dot {
  width: 10px;
  height: 10px;
  border-radius: 999px;
  background: #6e7781;
}

.psw-service-name {
  display: block;
  font-weight: 700;
}

.psw-service-detail,
.psw-event-meta {
  display: block;
  margin-top: 2px;
  color: #57606a;
  font-size: 12px;
}

.psw-service-status {
  color: #57606a;
  font-size: 13px;
  font-weight: 700;
  text-align: right;
}

.psw-event {
  padding: 10px;
}

.psw-event[data-active="true"] {
  border-color: #bf8700;
  background: #fff8c5;
}

.psw-event strong {
  display: block;
  margin-bottom: 3px;
}

.psw-event p {
  margin: 6px 0 0;
  color: #57606a;
  line-height: 1.4;
}

.psw-empty {
  padding: 12px;
  color: #57606a;
}

@media (max-width: 560px) {
  .psw-widget {
    border-radius: 0;
    border-left: 0;
    border-right: 0;
  }

  .psw-header,
  .psw-service {
    grid-template-columns: 1fr;
  }

  .psw-header {
    display: grid;
  }

  .psw-pill {
    width: fit-content;
  }

  .psw-metrics {
    grid-template-columns: 1fr;
  }

  .psw-service {
    grid-template-columns: 12px 1fr;
  }

  .psw-service-status {
    grid-column: 2;
    text-align: left;
  }
}
"""


def render_widget_js() -> str:
    """Render small local-only widget JavaScript."""

    return """(() => {
  const dataNode = document.getElementById("public-status-data");
  if (!dataNode) {
    return;
  }

  let payload;
  try {
    payload = JSON.parse(dataNode.textContent || "{}");
  } catch {
    return;
  }

  const formatRelative = (iso) => {
    if (!iso || iso === "Not reported") {
      return iso || "Not reported";
    }
    const date = new Date(iso);
    if (Number.isNaN(date.getTime())) {
      return iso;
    }
    const seconds = Math.round((Date.now() - date.getTime()) / 1000);
    const abs = Math.abs(seconds);
    const unit = abs < 90 ? "second" : abs < 5400 ? "minute" : abs < 129600 ? "hour" : "day";
    const divisor = unit === "second" ? 1 : unit === "minute" ? 60 : unit === "hour" ? 3600 : 86400;
    const value = Math.round(seconds / divisor);
    return new Intl.RelativeTimeFormat(undefined, { numeric: "auto" }).format(-value, unit);
  };

  document.querySelectorAll(".psw-time[data-timestamp]").forEach((node) => {
    const original = node.getAttribute("data-timestamp");
    node.setAttribute("title", original || "");
    node.textContent = formatRelative(original);
  });

  if (payload.active_incident_count > 0) {
    document.documentElement.dataset.publicStatusActive = "true";
  }
})();
"""


def _render_service(service: Mapping[str, Any]) -> str:
    uptime = service.get("uptime")
    latency = service.get("latency_ms")
    details = []
    if isinstance(uptime, (int, float)):
        details.append(f"{float(uptime):.3f}% uptime")
    if isinstance(latency, int):
        details.append(f"{latency} ms")
    detail_text = " | ".join(details) if details else "No metrics reported"
    status = str(service.get("status") or "unknown")
    label = str(service.get("label") or "Unknown")
    name = str(service.get("name") or "Unnamed service")
    return f"""        <li class="psw-service" data-status="{escape(status)}">
          <span class="psw-dot" data-status="{escape(status)}" aria-hidden="true"></span>
          <span>
            <span class="psw-service-name">{escape(name)}</span>
            <span class="psw-service-detail">{escape(detail_text)}</span>
          </span>
          <span class="psw-service-status">{escape(label)}</span>
        </li>"""


def _render_event(event: Mapping[str, Any]) -> str:
    title = str(event.get("title") or "Untitled event")
    service = str(event.get("service") or "All services")
    status = str(event.get("status") or "unknown")
    resolved_statuses = {"resolved", "closed", "completed", "cancelled", "canceled"}
    active = "false" if event.get("resolved_at") or status in resolved_statuses else "true"
    started = str(event.get("started_at") or "Not reported")
    summary = str(event.get("summary") or "")
    summary_html = f"\n          <p>{escape(summary)}</p>" if summary else ""
    return f"""        <li class="psw-event" data-active="{active}">
          <strong>{escape(title)}</strong>
          <span class="psw-event-meta">{escape(service)} | {escape(status)} | <span class="psw-time" data-timestamp="{escape(started)}">{escape(started)}</span></span>{summary_html}
        </li>"""


def _public_data(aggregate: Mapping[str, Any]) -> Mapping[str, Any]:
    return {
        "overall_status": aggregate.get("overall_status"),
        "overall_label": aggregate.get("overall_label"),
        "updated_at": aggregate.get("updated_at"),
        "active_incident_count": aggregate.get("active_incident_count", 0),
    }


def _script_safe_json(data_json: str) -> str:
    return (
        data_json.replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )
