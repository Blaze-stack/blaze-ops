# chainlog-github-action

Reusable GitHub Action for posting workflow, release, and deployment events to Chainlog Server. It builds a public-safe event, optionally hashes matching files with SHA-256, and posts the payload to `{chainlog-url}/events`.

The action does not print bearer tokens or file contents. Artifact entries include only the relative path, SHA-256 digest, and byte size.

## Inputs

| Input | Required | Description |
| --- | --- | --- |
| `chainlog-url` | yes | Base URL for Chainlog Server, such as `https://chainlog.example.com`. |
| `kind` | yes | Event kind, for example `workflow`, `release`, or `deploy`. |
| `message` | yes | Human-readable event message. |
| `actor` | no | Event actor. Defaults to `${{ github.actor }}`. |
| `metadata-json` | no | Public-safe JSON object to include with the event. Defaults to `{}`. |
| `files` | no | Newline- or comma-separated file paths/globs to hash with SHA-256. |
| `token` | no | Optional bearer token for protected Chainlog deployments. |

## Push Workflow

```yaml
name: Chainlog push

on:
  push:
    branches: [main]

jobs:
  chainlog:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: your-org/chainlog-github-action@v1
        with:
          chainlog-url: ${{ vars.CHAINLOG_URL }}
          token: ${{ secrets.CHAINLOG_TOKEN }}
          kind: workflow
          message: Build completed for ${{ github.ref_name }}
          metadata-json: |
            {
              "repository": "${{ github.repository }}",
              "commit": "${{ github.sha }}"
            }
          files: |
            package-lock.json
            dist/**/*.zip
```

## Release Workflow

```yaml
name: Chainlog release

on:
  release:
    types: [published]

jobs:
  chainlog:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: your-org/chainlog-github-action@v1
        with:
          chainlog-url: ${{ vars.CHAINLOG_URL }}
          token: ${{ secrets.CHAINLOG_TOKEN }}
          kind: release
          message: Released ${{ github.event.release.tag_name }}
          metadata-json: |
            {
              "tag": "${{ github.event.release.tag_name }}",
              "release_url": "${{ github.event.release.html_url }}"
            }
          files: |
            dist/**
```

## Deployment Workflow

```yaml
name: Chainlog deployment

on:
  deployment_status:

jobs:
  chainlog:
    if: github.event.deployment_status.state == 'success'
    runs-on: ubuntu-latest
    steps:
      - uses: your-org/chainlog-github-action@v1
        with:
          chainlog-url: ${{ vars.CHAINLOG_URL }}
          token: ${{ secrets.CHAINLOG_TOKEN }}
          kind: deploy
          message: Deployed ${{ github.event.deployment.environment }}
          metadata-json: |
            {
              "environment": "${{ github.event.deployment.environment }}",
              "deployment_url": "${{ github.event.deployment_status.target_url }}"
            }
```

## Local Tests

```bash
python -m pytest
```
