# Public Status Widgets

Static embeddable widgets and badge SVGs for Public Ops Status and Chainlog monitor data.

`public-status-widgets` reads local status JSON and Chainlog-style events JSON, aggregates the current service state, and writes small HTML/CSS/JS widgets plus SVG badges that can be hosted from GitHub Pages or linked from a README. It does not call live services, mutate remote systems, or print secrets.

## What It Builds

The CLI build command writes:

- `index.html` - a GitHub Pages-ready status page.
- `status-widget.html` - the same embeddable widget page, suitable for iframes.
- `status-widget.css` - compact widget styling.
- `status-widget.js` - optional progressive enhancement for relative event times.
- `badges/status.svg` - overall README badge.
- `badges/services/<service>.svg` - one badge per service.
- `embed-snippets.md` - copy-ready GitHub Pages and README snippets.

## Install

From this project directory:

```powershell
python -m pip install .
```

For editable local development:

```powershell
python -m pip install -e .
```

The package exposes the console script:

```powershell
public-status-widgets --help
```

You can also run the CLI without installing by setting `PYTHONPATH`:

```powershell
$env:PYTHONPATH = ".\src"
python -m public_status_widgets.cli --help
```

## Inputs

### Status JSON

Status JSON should describe the public page and services. The loader accepts a compact, local-only schema:

```json
{
  "page": {
    "name": "Public Ops",
    "url": "https://example.github.io/status/"
  },
  "updated_at": "2026-06-18T14:25:00Z",
  "summary": {
    "status": "degraded",
    "message": "Queue workers are recovering from elevated latency."
  },
  "services": [
    {
      "name": "API",
      "status": "operational",
      "uptime": 99.98,
      "latency_ms": 118
    }
  ]
}
```

Supported service statuses:

- `operational`
- `maintenance`
- `degraded`
- `partial_outage`
- `major_outage`
- `unknown`

The loader also accepts common aliases such as `ok`, `up`, `degraded_performance`, `partial outage`, `major outage`, and `down`.

### Chainlog Events JSON

Events can be provided as either a root array or as an object with an `events` array:

```json
{
  "events": [
    {
      "id": "inc-2026-06-18-queue",
      "type": "incident",
      "service": "Queue",
      "status": "monitoring",
      "severity": "minor",
      "title": "Elevated queue latency",
      "summary": "Workers caught up after a deploy queue burst.",
      "started_at": "2026-06-18T13:10:00Z",
      "resolved_at": null
    }
  ]
}
```

Active incidents are events that are not marked `resolved`, `closed`, `completed`, `cancelled`, or `canceled`.

Example fixtures are included in `examples/status.json` and `examples/chainlog-events.json`.

## Build Widgets

```powershell
public-status-widgets build `
  --status examples/status.json `
  --events examples/chainlog-events.json `
  --out dist `
  --title "Public Ops Status"
```

Without installing:

```powershell
$env:PYTHONPATH = ".\src"
python -m public_status_widgets.cli build `
  --status examples/status.json `
  --events examples/chainlog-events.json `
  --out dist `
  --title "Public Ops Status"
```

## Embed Examples

### GitHub Pages iframe

After publishing the generated `dist` directory to GitHub Pages:

```html
<iframe
  src="https://ORG.github.io/REPO/status-widget.html"
  title="Public Ops Status"
  width="420"
  height="520"
  loading="lazy"
  style="border:0;max-width:100%;"
></iframe>
```

### README Overall Badge

```markdown
![Public Ops Status](https://ORG.github.io/REPO/badges/status.svg)
```

### README Service Badge

```markdown
![API status](https://ORG.github.io/REPO/badges/services/api.svg)
```

### Direct Widget Link

```markdown
[Open public status](https://ORG.github.io/REPO/)
```

## Output Preview

The generated widget includes:

- Overall status and summary.
- Service status rows with uptime and latency.
- Uptime average across reported services.
- Active incident count.
- Recent incident or maintenance events.

The generated badge colors are intentionally conservative:

- Operational: green.
- Maintenance: blue.
- Degraded: yellow.
- Partial outage: orange.
- Major outage: red.
- Unknown: gray.

## Development

Run the standard library test suite from this directory:

```powershell
python -m unittest discover -s tests
```

Run a local sample build:

```powershell
$env:PYTHONPATH = ".\src"
python -m public_status_widgets.cli build --status examples/status.json --events examples/chainlog-events.json --out dist --title "Public Ops Status"
```

## Safety

This project is designed for static, local generation:

- No network calls.
- No service mutation.
- No token handling.
- No secret printing.
- No hidden remote side effects.

