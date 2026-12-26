import json
from datetime import datetime, timezone

from repo_pulse_chainlog.cli import main, run_once
from repo_pulse_chainlog.config import load_config


class FakeClient:
    def get_repo(self, owner, repo):
        return _response({"full_name": f"{owner}/{repo}", "html_url": f"https://github.com/{owner}/{repo}", "default_branch": "main"})

    def list_open_issues(self, owner, repo):
        return _response([{"number": 1}])

    def list_open_pulls(self, owner, repo):
        return _response([])

    def list_recent_commits(self, owner, repo, branch=None, since=None, per_page=30):
        return _response([{"sha": "abc"}])

    def list_branches(self, owner, repo, per_page=100):
        return _response([])

    def get_commit(self, owner, repo, ref):
        return _response({"commit": {"committer": {"date": "2026-06-18T00:00:00Z"}}})

    def list_workflow_runs(self, owner, repo, per_page=10):
        return _response({"workflow_runs": [{"name": "CI", "status": "completed", "conclusion": "success"}]})


class FakePublisher:
    def publish(self, events):
        self.events = events
        return ["fake"]


class _response:
    def __init__(self, data):
        self.data = data


def test_load_config_resolves_paths_and_repos(tmp_path):
    config_path = tmp_path / "config.json"
    config_path.write_text(
        json.dumps(
            {
                "repos": [{"slug": "octo/repo"}],
                "history": {"sqlite_path": ".data/history.sqlite3", "json_path": ".data/history.jsonl"},
                "outputs": {"json_events_path": ".data/events.jsonl"},
            }
        ),
        encoding="utf-8",
    )

    config = load_config(config_path)

    assert config.repos[0].full_name == "octo/repo"
    assert config.history.sqlite_path == tmp_path / ".data" / "history.sqlite3"
    assert config.outputs.json_events_path == tmp_path / ".data" / "events.jsonl"


def test_run_once_with_fake_client_no_network(tmp_path):
    config_path = tmp_path / "config.json"
    config_path.write_text(
        json.dumps(
            {
                "repos": [{"slug": "octo/repo"}],
                "history": {"sqlite_path": "history.sqlite3", "json_path": "history.jsonl"},
                "outputs": {"json_events_path": "events.jsonl"},
            }
        ),
        encoding="utf-8",
    )
    config = load_config(config_path)

    summary = run_once(
        config,
        client=FakeClient(),
        publisher=FakePublisher(),
        now=datetime(2026, 6, 18, tzinfo=timezone.utc),
    )

    assert len(summary["events"]) == 1
    assert summary["events"][0]["type"] == "repo.pulse"
    assert summary["metrics"][0].open_issues == 1


def test_cli_export_reads_history(tmp_path, capsys):
    config_path = tmp_path / "config.json"
    config_path.write_text(
        json.dumps(
            {
                "repos": [{"slug": "octo/repo"}],
                "history": {"sqlite_path": "history.sqlite3"},
                "outputs": {},
            }
        ),
        encoding="utf-8",
    )
    config = load_config(config_path)
    run_once(
        config,
        client=FakeClient(),
        publisher=FakePublisher(),
        now=datetime(2026, 6, 18, tzinfo=timezone.utc),
    )

    exit_code = main(["export", "--config", str(config_path), "--kind", "events", "--limit", "1"])
    output = capsys.readouterr().out

    assert exit_code == 0
    assert "repo.pulse" in output
