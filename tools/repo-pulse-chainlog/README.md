# repo-pulse-chainlog

`repo-pulse-chainlog` is a read-only Python CLI/service for keeping a growing GitHub repository fleet understandable. It audits one or more repositories through public GitHub REST endpoints, optionally using `GITHUB_TOKEN` for higher rate limits or private org visibility, then records a local SQLite/JSON history and emits public-safe `repo.pulse` events to JSONL, Chainlog, and Discord.

It never mutates GitHub repositories. It does not execute shell commands, clone repositories, push branches, close issues, comment on PRs, or print tokens.

## What It Checks

- Open issues and pull requests.
- Recent commits on the default branch.
- Branch freshness when branch commit metadata is available.
- Latest GitHub Actions workflow runs when available.
- A compact repo health level: `low`, `medium`, or `high`.
- Public-safe event payloads suitable for logs, Discord, and Chainlog ingestion.

## Install

From this project folder:

```powershell
python -m pip install -e .
```

Python 3.9 or newer is supported.

For development and tests:

```powershell
python -m pip install -e ".[dev]"
python -m pytest
```

The console script is:

```powershell
repo-pulse-chainlog --help
```

You can also run it without installing:

```powershell
python -m repo_pulse_chainlog.cli --help
```

## GitHub Token Setup

The tool works against public repositories without a token, but unauthenticated GitHub REST calls have a low shared rate limit. For normal fleet monitoring, set a read-only token in the environment:

```powershell
$env:GITHUB_TOKEN = "ghp_REDACTED"
```

Use a fine-grained token with read-only access only. The token is read from the environment name in config, defaults to `GITHUB_TOKEN`, and is never included in events, stdout, SQLite payloads, or JSON history.

## Configuration

Start from the example:

```powershell
Copy-Item config.example.json config.json
```

Example repository entries:

```json
{
  "repos": [
    { "slug": "octocat/Hello-World" },
    {
      "owner": "python",
      "name": "cpython",
      "stale_branch_days": 180,
      "max_branches": 25
    }
  ]
}
```

Important config sections:

- `github.token_env`: environment variable containing an optional GitHub token.
- `github.base_url`: GitHub REST API base URL. Defaults to `https://api.github.com`.
- `defaults.recent_commit_days`: window used for recent commit counts.
- `defaults.stale_branch_days`: threshold for stale branch detection.
- `history.sqlite_path`: local SQLite history database.
- `history.json_path`: JSONL run history.
- `outputs.json_events_path`: JSONL file for public-safe `repo.pulse` events.
- `outputs.chainlog.url_env`: environment variable containing the Chainlog webhook URL.
- `outputs.discord.webhook_url_env`: environment variable containing the Discord webhook URL.

Paths in config are resolved relative to the config file location.

## Commands

Audit configured repositories once:

```powershell
repo-pulse-chainlog once --config config.json
```

Audit specific repositories without editing config:

```powershell
repo-pulse-chainlog once --repo octocat/Hello-World --repo python/cpython
```

Run as a lightweight service loop:

```powershell
repo-pulse-chainlog loop --config config.json --interval 900
```

Limit loop runs during testing:

```powershell
repo-pulse-chainlog loop --config config.json --interval 5 --max-runs 2
```

Export stored history:

```powershell
repo-pulse-chainlog export --config config.json --kind metrics --limit 20
repo-pulse-chainlog export --config config.json --kind events --limit 20
```

## Chainlog Output

Set the Chainlog endpoint in an environment variable:

```powershell
$env:CHAINLOG_WEBHOOK_URL = "https://chainlog.example.invalid/events"
$env:CHAINLOG_TOKEN = "REDACTED_OPTIONAL_BEARER_TOKEN"
```

Each Chainlog POST sends one public-safe event:

```json
{
  "type": "repo.pulse",
  "version": "1.0",
  "repo": { "full_name": "octocat/Hello-World" },
  "summary": {
    "risk": "low",
    "open_issues": 3,
    "open_pull_requests": 1,
    "recent_commits": 2
  }
}
```

The optional Chainlog token is sent as an `Authorization: Bearer ...` header and is never written to logs or history.

## Discord Output

Set a Discord webhook URL in the configured environment variable:

```powershell
$env:DISCORD_WEBHOOK_URL = "https://discord.com/api/webhooks/REDACTED"
```

Discord receives a compact message and embed per repo pulse. The webhook URL itself is treated as a secret and is never printed.

## Rate-Limit Notes

GitHub applies separate rate limits for unauthenticated and authenticated REST calls. This tool uses a small bounded number of calls per repository:

- Repository metadata.
- First page of open issues.
- First page of open pull requests.
- Recent commits on the default branch.
- First page of branches.
- One commit lookup per inspected branch, up to `max_branches`.
- First page of workflow runs.

For large fleets, use a token, keep `max_branches` bounded, and prefer loop intervals of several minutes or longer. If a branch or workflow endpoint is unavailable or rate-limited, the audit records an unavailable signal instead of failing the whole run.

## Event Safety

`repo.pulse` events include only public-safe metadata:

- Repository owner/name, public GitHub URLs, counts, timestamps, risk level, and status signals.
- No tokens.
- No webhook URLs.
- No issue titles, commit messages, author emails, private clone URLs, or branch protection secrets.

## Development

Run tests with mocked API responses:

```powershell
python -m pytest
```

The tests do not make live network calls.
