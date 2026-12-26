import json

from repo_pulse_chainlog.github import GitHubApiError, GitHubClient


def test_github_client_builds_read_only_headers_and_parses_json():
    calls = []

    def transport(url, headers, timeout):
        calls.append((url, headers, timeout))
        return 200, {"x-ratelimit-remaining": "4999"}, json.dumps({"full_name": "octo/repo"}).encode()

    client = GitHubClient(token="secret-token", base_url="https://api.github.test", transport=transport)
    response = client.get_repo("octo", "repo")

    assert response.data == {"full_name": "octo/repo"}
    assert calls[0][0] == "https://api.github.test/repos/octo/repo"
    assert calls[0][1]["Authorization"] == "Bearer secret-token"
    assert calls[0][1]["Accept"] == "application/vnd.github+json"


def test_github_client_raises_clean_api_error_without_token_text():
    def transport(url, headers, timeout):
        return 403, {}, json.dumps({"message": "API rate limit exceeded"}).encode()

    client = GitHubClient(token="secret-token", transport=transport)

    try:
        client.list_open_issues("octo", "repo")
    except GitHubApiError as exc:
        message = str(exc)
    else:
        raise AssertionError("expected GitHubApiError")

    assert "403" in message
    assert "API rate limit exceeded" in message
    assert "secret-token" not in message
