"""SVG badge rendering for README and GitHub Pages usage."""

from __future__ import annotations

from html import escape
from typing import Any, Dict, Mapping

from .aggregators import STATUS_META


def render_overall_badge(aggregate: Mapping[str, Any]) -> str:
    """Render the overall status badge SVG."""

    return render_badge(
        label="status",
        message=str(aggregate.get("overall_label") or "Unknown"),
        color=str(aggregate.get("overall_color") or STATUS_META["unknown"]["color"]),
    )


def render_service_badges(aggregate: Mapping[str, Any]) -> Dict[str, str]:
    """Render one badge SVG per service, keyed by service slug."""

    badges: Dict[str, str] = {}
    for service in aggregate.get("services", []):
        slug = str(service.get("slug") or "service")
        badges[slug] = render_badge(
            label=str(service.get("name") or "service"),
            message=str(service.get("label") or "Unknown"),
            color=str(service.get("color") or STATUS_META["unknown"]["color"]),
        )
    return badges


def render_badge(
    label: str,
    message: str,
    color: str,
    label_color: str = "#555",
) -> str:
    """Render a simple Shields-style flat SVG badge."""

    label_width = _text_width(label)
    message_width = _text_width(message)
    total_width = label_width + message_width
    label_center = label_width / 2
    message_center = label_width + (message_width / 2)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{total_width}" height="20" role="img" aria-label="{escape(label)}: {escape(message)}">
  <title>{escape(label)}: {escape(message)}</title>
  <linearGradient id="s" x2="0" y2="100%">
    <stop offset="0" stop-color="#fff" stop-opacity=".7"/>
    <stop offset=".1" stop-color="#aaa" stop-opacity=".1"/>
    <stop offset=".9" stop-color="#000" stop-opacity=".3"/>
    <stop offset="1" stop-color="#000" stop-opacity=".5"/>
  </linearGradient>
  <clipPath id="r"><rect width="{total_width}" height="20" rx="3" fill="#fff"/></clipPath>
  <g clip-path="url(#r)">
    <rect width="{label_width}" height="20" fill="{escape(label_color)}"/>
    <rect x="{label_width}" width="{message_width}" height="20" fill="{escape(color)}"/>
    <rect width="{total_width}" height="20" fill="url(#s)"/>
  </g>
  <g fill="#fff" text-anchor="middle" font-family="Verdana,Geneva,DejaVu Sans,sans-serif" text-rendering="geometricPrecision" font-size="110">
    <text aria-hidden="true" x="{label_center * 10}" y="150" fill="#010101" fill-opacity=".3" transform="scale(.1)" textLength="{(label_width - 10) * 10}">{escape(label)}</text>
    <text x="{label_center * 10}" y="140" transform="scale(.1)" textLength="{(label_width - 10) * 10}">{escape(label)}</text>
    <text aria-hidden="true" x="{message_center * 10}" y="150" fill="#010101" fill-opacity=".3" transform="scale(.1)" textLength="{(message_width - 10) * 10}">{escape(message)}</text>
    <text x="{message_center * 10}" y="140" transform="scale(.1)" textLength="{(message_width - 10) * 10}">{escape(message)}</text>
  </g>
</svg>
"""


def _text_width(text: str) -> int:
    return max(44, (len(text) * 7) + 12)

