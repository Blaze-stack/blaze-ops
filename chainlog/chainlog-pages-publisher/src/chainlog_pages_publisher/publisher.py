from __future__ import annotations

import html
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def publish_site(
    events: list[dict[str, Any]],
    output: Path,
    *,
    title: str,
    description: str,
    source_url: str,
) -> dict[str, Any]:
    output.mkdir(parents=True, exist_ok=True)
    generated_at = datetime.now(timezone.utc).isoformat(timespec="seconds")

    (output / "events.json").write_text(json.dumps({"events": events}, indent=2, sort_keys=True), encoding="utf-8")
    (output / "events.jsonl").write_text(
        "".join(json.dumps(event, sort_keys=True) + "\n" for event in events),
        encoding="utf-8",
    )
    (output / "index.html").write_text(
        render_html(events, title=title, description=description, source_url=source_url, generated_at=generated_at),
        encoding="utf-8",
    )
    (output / "manifest.json").write_text(
        json.dumps(
            {
                "title": title,
                "source_url": source_url,
                "generated_at": generated_at,
                "event_count": len(events),
                "head_hash": first_present(events, "hash"),
            },
            indent=2,
            sort_keys=True,
        ),
        encoding="utf-8",
    )
    return {"output": str(output), "event_count": len(events), "generated_at": generated_at}


def render_html(
    events: list[dict[str, Any]],
    *,
    title: str,
    description: str,
    source_url: str,
    generated_at: str,
) -> str:
    rows = "\n".join(render_event(event) for event in events) or "<p class=\"empty\">No events published yet.</p>"
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{escape(title)}</title>
  <style>
    :root {{ color-scheme: light dark; font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }}
    body {{ margin: 0; background: #f6f7f9; color: #15171a; }}
    header {{ background: #101820; color: white; padding: 32px clamp(16px, 5vw, 56px); }}
    main {{ max-width: 1080px; margin: 0 auto; padding: 28px 16px 48px; }}
    h1 {{ margin: 0 0 10px; font-size: clamp(2rem, 5vw, 4rem); letter-spacing: 0; }}
    p {{ line-height: 1.55; }}
    .meta {{ color: #d7e0ea; margin: 0; }}
    .event {{ background: white; border: 1px solid #dde3ea; border-radius: 8px; padding: 18px; margin: 14px 0; box-shadow: 0 8px 20px rgba(16,24,32,.06); }}
    .event h2 {{ margin: 0 0 8px; font-size: 1.05rem; }}
    .event dl {{ display: grid; grid-template-columns: minmax(110px, 180px) 1fr; gap: 8px 16px; margin: 14px 0 0; }}
    .event dt {{ color: #5b6673; font-weight: 700; }}
    .event dd {{ margin: 0; overflow-wrap: anywhere; }}
    .links a {{ color: #0b63ce; margin-right: 16px; }}
    .empty {{ color: #69717d; }}
    @media (prefers-color-scheme: dark) {{
      body {{ background: #0d1117; color: #e6edf3; }}
      .event {{ background: #161b22; border-color: #30363d; box-shadow: none; }}
      .event dt {{ color: #8b949e; }}
      .links a {{ color: #58a6ff; }}
    }}
  </style>
</head>
<body>
  <header>
    <h1>{escape(title)}</h1>
    <p>{escape(description)}</p>
    <p class="meta">Generated {escape(generated_at)} from {escape(source_url)}.</p>
  </header>
  <main>
    <p class="links"><a href="./events.json">events.json</a><a href="./events.jsonl">events.jsonl</a><a href="./manifest.json">manifest.json</a></p>
    {rows}
  </main>
</body>
</html>
"""


def render_event(event: dict[str, Any]) -> str:
    title = event.get("message") or event.get("summary") or event.get("kind") or event.get("event_type") or "Chainlog event"
    fields = [
        ("Sequence", event.get("sequence") or event.get("event_id")),
        ("Timestamp", event.get("timestamp") or event.get("created_at") or event.get("time")),
        ("Kind", event.get("kind") or event.get("event_type") or event.get("type")),
        ("Actor", event.get("actor")),
        ("Hash", event.get("hash") or event.get("head_hash")),
    ]
    detail = "\n".join(
        f"      <dt>{escape(label)}</dt><dd>{escape(value)}</dd>"
        for label, value in fields
        if value is not None
    )
    return f"""    <article class="event">
      <h2>{escape(title)}</h2>
      <dl>
{detail}
      </dl>
    </article>"""


def first_present(events: list[dict[str, Any]], key: str) -> Any:
    for event in events:
        if event.get(key):
            return event[key]
    return None


def escape(value: Any) -> str:
    return html.escape(str(value), quote=True)
