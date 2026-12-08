"""CORS: only the web origin, documented methods and headers, no credentials (AC-14)."""

from __future__ import annotations

from tests.http.fakes import body, client_for, headers, make_deps

WEB = "http://localhost:5174"


async def test_allowed_origin_gets_headers_and_exposes_trace_id() -> None:
    rig = make_deps()
    async with client_for(rig.app) as client:
        response = await client.post(
            "/messages", json=body(), headers=headers(Origin=WEB)
        )
    assert response.headers["access-control-allow-origin"] == WEB
    assert "x-trace-id" in response.headers["access-control-expose-headers"].lower()
    assert "access-control-allow-credentials" not in response.headers


async def test_other_origin_gets_no_cors_headers() -> None:
    rig = make_deps()
    async with client_for(rig.app) as client:
        response = await client.post(
            "/messages", json=body(), headers=headers(Origin="http://evil.example")
        )
        preflight = await client.options(
            "/messages",
            headers={"Origin": "http://evil.example", "Access-Control-Request-Method": "POST"},
        )
    assert "access-control-allow-origin" not in response.headers
    assert "access-control-allow-origin" not in preflight.headers


async def test_preflight_allows_manager_and_trace_headers() -> None:
    rig = make_deps()
    async with client_for(rig.app) as client:
        response = await client.options(
            "/messages",
            headers={
                "Origin": WEB, "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type, x-manager-id, x-trace-id",
            },
        )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == WEB
    allowed = response.headers["access-control-allow-headers"].lower()
    for name in ("content-type", "x-manager-id", "x-trace-id"):
        assert name in allowed
    methods = response.headers["access-control-allow-methods"]
    assert "POST" in methods and "GET" in methods and "DELETE" not in methods
    assert rig.log == []  # a preflight never reaches the workflow


async def test_default_origin_derives_from_web_port() -> None:
    rig = make_deps(env={"WEB_PORT": "5190"})
    async with client_for(rig.app) as client:
        ok = await client.get("/healthz", headers={"Origin": "http://localhost:5190"})
        old = await client.get("/healthz", headers={"Origin": WEB})
    assert ok.headers["access-control-allow-origin"] == "http://localhost:5190"
    assert "access-control-allow-origin" not in old.headers


async def test_explicit_origin_list_replaces_the_default() -> None:
    rig = make_deps(env={"CORS_ALLOW_ORIGINS": "https://ui.example"})
    async with client_for(rig.app) as client:
        ok = await client.get("/healthz", headers={"Origin": "https://ui.example"})
        default = await client.get("/healthz", headers={"Origin": WEB})
    assert ok.headers["access-control-allow-origin"] == "https://ui.example"
    assert "access-control-allow-origin" not in default.headers
