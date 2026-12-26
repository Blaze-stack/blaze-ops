"""Command line interface for static status widget generation."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Iterable, List, Optional

from .aggregators import aggregate_status
from .html_renderer import render_embed_page, render_widget_css, render_widget_js
from .loaders import JsonLoadError, load_events, load_status
from .svg_badge import render_overall_badge, render_service_badges


def build_widgets(
    status_path: str | Path,
    events_path: str | Path | None,
    out_dir: str | Path,
    title: str | None = None,
    max_incidents: int = 5,
) -> List[Path]:
    """Build widget assets and return the written file paths."""

    status = load_status(status_path)
    events = load_events(events_path)
    aggregate = aggregate_status(status, events, max_incidents=max_incidents)
    if title:
        aggregate["title"] = title

    output = Path(out_dir)
    badges_dir = output / "badges"
    service_badges_dir = badges_dir / "services"
    service_badges_dir.mkdir(parents=True, exist_ok=True)

    written: List[Path] = []
    written.append(_write_text(output / "index.html", render_embed_page(aggregate, title=title)))
    written.append(
        _write_text(output / "status-widget.html", render_embed_page(aggregate, title=title))
    )
    written.append(_write_text(output / "status-widget.css", render_widget_css()))
    written.append(_write_text(output / "status-widget.js", render_widget_js()))
    written.append(_write_text(badges_dir / "status.svg", render_overall_badge(aggregate)))

    for slug, svg in render_service_badges(aggregate).items():
        written.append(_write_text(service_badges_dir / f"{slug}.svg", svg))

    written.append(_write_text(output / "embed-snippets.md", _render_snippets(aggregate)))
    return written


def main(argv: Optional[Iterable[str]] = None) -> int:
    parser = _make_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.command == "build":
        try:
            written = build_widgets(
                status_path=args.status,
                events_path=args.events,
                out_dir=args.out,
                title=args.title,
                max_incidents=args.max_incidents,
            )
        except JsonLoadError as exc:
            parser.error(str(exc))
        except OSError as exc:
            parser.error(f"Could not write output: {exc}")

        print(f"Wrote {len(written)} files to {Path(args.out)}")
        for path in written:
            print(f"- {path}")
        return 0

    parser.print_help()
    return 0


def _make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="public-status-widgets",
        description="Generate static Public Ops Status widgets and SVG badges.",
    )
    subparsers = parser.add_subparsers(dest="command")

    build = subparsers.add_parser("build", help="Build static widgets and badges.")
    build.add_argument("--status", required=True, help="Path to status JSON.")
    build.add_argument("--events", help="Path to Chainlog events JSON.")
    build.add_argument("--out", default="dist", help="Output directory. Defaults to dist.")
    build.add_argument("--title", help="Display title for the generated widget.")
    build.add_argument(
        "--max-incidents",
        type=int,
        default=5,
        help="Maximum recent events to render. Defaults to 5.",
    )
    return parser


def _write_text(path: Path, content: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(content)
    return path


def _render_snippets(aggregate: dict) -> str:
    title = str(aggregate.get("title") or "Public Ops Status")
    services = aggregate.get("services", [])
    first_service = services[0] if services else {"name": "API", "slug": "api"}
    return f"""# Embed Snippets

Replace `ORG` and `REPO` with the GitHub Pages owner and repository.

## GitHub Pages iframe

```html
<iframe
  src="https://ORG.github.io/REPO/status-widget.html"
  title="{title}"
  width="420"
  height="520"
  loading="lazy"
  style="border:0;max-width:100%;"
></iframe>
```

## README overall badge

```markdown
![{title}](https://ORG.github.io/REPO/badges/status.svg)
```

## README service badge

```markdown
![{first_service.get("name")} status](https://ORG.github.io/REPO/badges/services/{first_service.get("slug")}.svg)
```
"""


if __name__ == "__main__":
    raise SystemExit(main())
