# Chainlog Pages Publisher

Generate a static, GitHub Pages-friendly website from a Chainlog Server.

It fetches `GET /events`, writes a public `events.jsonl` feed, a compact `events.json`, and a clean `index.html` page that can be served from GitHub Pages, Cloudflare Pages, Netlify, or any static host.

## Quickstart

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .

chainlog-pages --chainlog-url http://localhost:8000 --output ./site --title "Public Chainlog"
```

Open `site/index.html` or publish the `site/` folder.

## Commands

```powershell
chainlog-pages --chainlog-url https://chainlog.example.com --output ./public --limit 250
```

Options:

- `--chainlog-url`: base URL for Chainlog Server.
- `--output`: destination directory.
- `--limit`: number of recent events to fetch.
- `--title`: page title.
- `--description`: page description.

## GitHub Pages Flow

```powershell
chainlog-pages --chainlog-url https://chainlog.example.com --output ./docs
git add docs
git commit -m "Publish latest Chainlog snapshot"
git push
```

Then enable GitHub Pages from the `docs/` directory.

## Safety

Chainlog Pages Publisher only republishes events already returned by your Chainlog server. Do not publish secrets, private keys, tokens, or confidential data to Chainlog.
