import json
import time
import urllib.request

import pytest

from conftest import compose


def _get(url: str, timeout: int = 5) -> tuple[int, str]:
    with urllib.request.urlopen(url, timeout=timeout) as response:
        return response.status, response.read().decode("utf-8")


@pytest.fixture(scope="module")
def stack(env):
    result = compose("up", "-d", "--build", "--wait", timeout=900)
    assert result.returncode == 0, result.stderr[-2000:]
    yield env


def test_compose_services_healthy(stack):
    out = compose("ps", "--format", "json").stdout
    rows = [json.loads(line) for line in out.splitlines() if line.strip()]
    health = {row["Service"]: row.get("Health") for row in rows}
    assert set(health) == {"postgres", "mcp-server", "api", "web"}, health
    assert all(value == "healthy" for value in health.values()), health

    for service, port in (("mcp-server", stack["MCP_PORT"]), ("api", stack["API_PORT"])):
        status, body = _get(f"http://127.0.0.1:{port}/healthz")
        assert status == 200
        payload = json.loads(body)
        assert payload["status"] == "ok" and payload["service"] == service


def test_web_serves_manager_workspace(stack):
    # RF-11 replaced the placeholder with a client-rendered app: the served HTML
    # is the SPA shell (the disclaimer is rendered by the app and covered by the
    # web tests), so check the shell and the built assets.
    status, body = _get(f"http://127.0.0.1:{stack['WEB_PORT']}/")
    assert status == 200
    assert '<div id="root"></div>' in body
    assert "Manager Workspace" in body
    assert "/assets/" in body
