# edgepower-task-pack

Safe allowlisted task handlers and JSON schema-like validation for EdgePower workers and coordinators. The package is designed to make workers useful for common bounded jobs without arbitrary code execution, shell access, plugin loading, credential reads, or broad filesystem access.

## Tasks

- `sha256`: hash a UTF-8 string.
- `checksum`: hash a file that must stay inside a provided `base_dir`.
- `json_transform`: select and optionally rename fields from JSON records.
- `csv_profile`: report bounded CSV row, column, and per-column completeness stats.
- `http_probe`: GET metadata only, with timeout and response sample size limits. It returns content metadata plus a SHA-256 hash of the sampled body, not the body itself.
- `sleep`: bounded local sleep for queue and worker testing.

## Install

```powershell
python -m pip install .
```

For local development without installation:

```powershell
$env:PYTHONPATH = "src"
python -m edgepower_task_pack.cli --list
```

## CLI

Run a task from a JSON envelope:

```json
{
  "task": "json_transform",
  "payload": {
    "records": [
      { "id": 1, "name": "Ada", "token": "hidden" },
      { "id": 2, "name": "Lin", "token": "hidden" }
    ],
    "fields": ["id", "name"],
    "rename": { "id": "user_id" }
  }
}
```

```powershell
edgepower-task .\task.json
```

Print available tasks or an input schema:

```powershell
edgepower-task --list
edgepower-task --schema checksum
```

## Python Integration

```python
from edgepower_task_pack import run_task

result = run_task("sha256", {"text": "edgepower"})
print(result["result"]["digest"])
```

## EdgePower Worker Integration Notes

Workers should receive an envelope with a `task` string and `payload` object, then call:

```python
from edgepower_task_pack import run_task
from edgepower_task_pack.errors import TaskPackError

try:
    response = run_task(envelope["task"], envelope.get("payload", {}))
except TaskPackError as exc:
    response = {"task": envelope.get("task"), "ok": False, "error": str(exc)}
```

Recommended coordinator behavior:

- Validate task names before enqueueing with `available_tasks()`.
- Keep worker `base_dir` values pinned to per-job scratch directories.
- Treat `ValidationError` as a rejected job and `TaskExecutionError` as a failed job.
- Keep secrets out of task payloads. The package does not read environment variables, credentials, shell profiles, or external plugins.
- Use `http_probe` only for metadata checks. It performs GET requests with explicit timeout and byte limits and returns only safe headers plus a sampled-body hash.

## Safety Boundaries

- No shell execution.
- No arbitrary Python evaluation.
- No dynamic plugin loading.
- No environment or credential access.
- Filesystem tasks require caller-supplied `base_dir` and enforce path containment.
- Bounded byte, row, timeout, and sleep limits are enforced by schemas and handlers.

## Test

```powershell
$env:PYTHONPATH = "src"
python -m unittest discover -s tests
```
