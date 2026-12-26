# chainlog-backup-archiver

`chainlog-backup-archiver` is a Python CLI and service library for backing up public Chainlog event feeds. It can fetch a public JSON feed or read local JSON/JSONL event files, then create timestamped compressed snapshot bundles with manifest metadata. When configured, manifests are HMAC-signed so later verification can detect unauthorized manifest changes.

The project intentionally uses only the Python standard library at runtime. Tests do not use live network calls.

## Install

From this directory:

```powershell
python -m pip install -e .
```

Then confirm the CLI is available:

```powershell
chainlog-backup-archiver --version
```

You can also run without installing by setting `PYTHONPATH=src` and using:

```powershell
python -m chainlog_backup_archiver.cli --help
```

## Back Up Events

Back up a local JSONL fixture:

```powershell
chainlog-backup-archiver backup `
  --source-file examples/events.jsonl `
  --archive-dir .\archives
```

Back up a public Chainlog feed:

```powershell
chainlog-backup-archiver backup `
  --feed-url https://chainlog.example.test/events `
  --archive-dir D:\chainlog-archives
```

Create a signed bundle. The secret is read from an environment variable and is never written to the archive or printed by the CLI:

```powershell
$env:CHAINLOG_ARCHIVER_HMAC_SECRET = "replace-with-a-real-secret"
chainlog-backup-archiver backup `
  --source-file examples/events.jsonl `
  --archive-dir .\archives `
  --hmac-secret-env CHAINLOG_ARCHIVER_HMAC_SECRET `
  --signing-key-id local-rotation-2026-06
```

Publish `backup.completed` after a successful backup to local JSONL:

```powershell
chainlog-backup-archiver backup `
  --source-file examples/events.jsonl `
  --archive-dir .\archives `
  --publish-jsonl .\archives\backup-events.jsonl
```

Publish the same completion event to a Chainlog-compatible HTTP endpoint:

```powershell
chainlog-backup-archiver backup `
  --feed-url https://chainlog.example.test/events `
  --archive-dir D:\chainlog-archives `
  --publish-url https://chainlog.example.test/events
```

## Verify Bundles

Verify bundle structure, event count, and event content hash:

```powershell
chainlog-backup-archiver verify .\archives\chainlog-snapshot-20260618T120000Z-abcd1234abcd.tar.gz
```

Verify a signed bundle:

```powershell
$env:CHAINLOG_ARCHIVER_HMAC_SECRET = "replace-with-a-real-secret"
chainlog-backup-archiver verify `
  .\archives\chainlog-snapshot-20260618T120000Z-abcd1234abcd.tar.gz `
  --hmac-secret-env CHAINLOG_ARCHIVER_HMAC_SECRET `
  --require-signature
```

If a bundle is signed but no HMAC secret is supplied, structural verification still runs and the CLI reports that the signature was not checked. Use `--require-signature` to make unchecked or unsigned bundles fail verification.

## Retention

List archive contents:

```powershell
chainlog-backup-archiver list --archive-dir .\archives
```

Preview pruning:

```powershell
chainlog-backup-archiver prune `
  --archive-dir .\archives `
  --keep-last 14 `
  --max-age-days 90 `
  --dry-run
```

Apply pruning:

```powershell
chainlog-backup-archiver prune `
  --archive-dir .\archives `
  --keep-last 14 `
  --max-age-days 90
```

Retention only considers files directly inside the configured archive directory whose names match `chainlog-snapshot-*.tar.gz`. It refuses to delete non-snapshot files or paths outside the archive directory.

## Configuration

Start from `config.example.json`:

```powershell
Copy-Item .\config.example.json .\config.local.json
```

Run a backup with config defaults:

```powershell
chainlog-backup-archiver backup --config .\config.local.json
```

CLI flags override config values.

## Bundle Format

Each snapshot bundle is a gzip-compressed tar archive:

```text
chainlog-snapshot-YYYYMMDDTHHMMSSZ-<events-sha-prefix>.tar.gz
  manifest.json
  events.jsonl
```

`events.jsonl` stores one normalized event object per line using stable JSON key ordering.

`manifest.json` format:

```json
{
  "manifest_version": "1.0",
  "created_at": "2026-06-18T12:00:00Z",
  "bundle": {
    "name": "chainlog-snapshot-20260618T120000Z-abcd1234abcd.tar.gz",
    "format": "tar",
    "compression": "gzip"
  },
  "source": {
    "type": "file",
    "uri": "examples/events.jsonl"
  },
  "events": {
    "count": 3,
    "content_path": "events.jsonl",
    "content_sha256": "hex-encoded-sha256",
    "first_event_time": "2026-06-18T10:00:00Z",
    "last_event_time": "2026-06-18T10:15:00Z"
  },
  "signing": {
    "algorithm": "hmac-sha256",
    "key_id": "local-rotation-2026-06",
    "signature": "hex-encoded-hmac"
  }
}
```

The `signing` block is omitted when signing is not configured.

## Signing Notes

- Configure signing with `--hmac-secret-env` or `signing.hmac_secret_env` in config.
- The environment variable value is used as the HMAC key.
- The secret value is never stored in `manifest.json`, never written to `backup.completed`, and never printed.
- `key_id` is a non-secret label that helps operators identify which key should verify the manifest.
- Rotate HMAC secrets by changing the environment variable value and updating `key_id` for new backups.

## Deployment Notes

For scheduled backups on Windows, install the package in a dedicated virtual environment and run the CLI from Task Scheduler:

```powershell
python -m venv C:\chainlog-archiver\.venv
C:\chainlog-archiver\.venv\Scripts\python.exe -m pip install -e C:\path\to\chainlog-backup-archiver
```

Task action example:

```text
Program: C:\chainlog-archiver\.venv\Scripts\chainlog-backup-archiver.exe
Arguments: backup --config C:\chainlog-archiver\config.local.json --prune-after-backup
```

Recommended operating practices:

- Store archives on a volume with independent backups or replication.
- Keep HMAC secrets in machine-level environment variables or a secret manager.
- Run `verify --require-signature` regularly against recent bundles.
- Use `prune --dry-run` before enabling automated retention.
- Avoid writing publish outputs into the same public feed unless downstream consumers expect `backup.completed` events.
