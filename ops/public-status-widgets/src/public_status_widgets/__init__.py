"""Static widgets and badges for Public Ops Status data."""

from .aggregators import aggregate_status
from .html_renderer import render_embed_page, render_widget_css, render_widget_js
from .loaders import JsonLoadError, load_events, load_status
from .svg_badge import render_overall_badge, render_service_badges

__all__ = [
    "JsonLoadError",
    "aggregate_status",
    "load_events",
    "load_status",
    "render_embed_page",
    "render_overall_badge",
    "render_service_badges",
    "render_widget_css",
    "render_widget_js",
]

__version__ = "0.1.0"

