from datetime import datetime, timezone

from repo_pulse_chainlog.config import ChainlogSettings, Defaults, OutputSettings, RepoTarget
from repo_pulse_chainlog.events import build_repo_pulse_event
from repo_pulse_chainlog.metrics import normalize_repo_metrics
from repo_pulse_chainlog.outputs import EventPublisher
from repo_pulse_chainlog.store import HistoryStore


def _metrics():
    return normalize_repo_metrics(
        RepoTarget(owner="octo", name="repo"),
        {
            "repo": {"full_name": "octo/repo", "html_url": "https://github.com/octo/repo", "default_branch": "main"},
            "issues": [],
            "pulls": [],
            "commits": [{"sha": "1"}],
            "branches": [],
            "workflow_runs": {"workflow_runs": []},
            "unavailable": [],
        },
        Defaults(),
        datetime(2026, 6, 18, tzinfo=timezone.utc),
    )


def test_history_store_writes_sqlite_and_jsonl(tmp_path):
    metrics = _metrics()
    event = build_repo_pulse_event(metrics)
    store = HistoryStore(sqlite_path=tmp_path / "history.sqlite3", json_path=tmp_path / "history.jsonl")

    store.save_run(run_id="run-1", metrics=[metrics], events=[event])

    exported_metrics = store.export(kind="metrics", limit=10)
    exported_events = store.export(kind="events", limit=10)
    assert exported_metrics[0]["full_name"] == "octo/repo"
    assert exported_events[0]["type"] == "repo.pulse"
    assert (tmp_path / "history.jsonl").read_text(encoding="utf-8").strip()


def test_event_publisher_writes_json_and_posts_chainlog_without_exposing_token(tmp_path):
    metrics = _metrics()
    event = build_repo_pulse_event(metrics)
    calls = []

    def post_json(url, payload, headers, timeout):
        calls.append((url, payload, headers, timeout))

    settings = OutputSettings(
        json_events_path=tmp_path / "events.jsonl",
        chainlog=ChainlogSettings(url_env="CHAINLOG_WEBHOOK_URL", token_env="CHAINLOG_TOKEN"),
    )
    publisher = EventPublisher(
        settings,
        env={"CHAINLOG_WEBHOOK_URL": "https://chainlog.test/events", "CHAINLOG_TOKEN": "secret-token"},
        post_json=post_json,
    )

    destinations = publisher.publish([event])

    assert "json:" in destinations[0]
    assert "chainlog" in destinations
    assert calls[0][0] == "https://chainlog.test/events"
    assert calls[0][2]["Authorization"] == "Bearer secret-token"
    event_file = (tmp_path / "events.jsonl").read_text(encoding="utf-8")
    assert "secret-token" not in event_file
    assert "repo.pulse" in event_file
