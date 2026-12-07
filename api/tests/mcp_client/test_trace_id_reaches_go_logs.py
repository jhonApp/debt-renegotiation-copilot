"""Cross-feature test: the trace_id sent by Python is written by the Go server on its logs."""

import subprocess
import uuid

import pytest

from app.contracts import CustomerContextRequest
from app.mcp_client import CallContext, McpClient, Role, SdkTransport

pytestmark = pytest.mark.integration


def go_server_logs() -> str:
    names = subprocess.run(
        ["docker", "ps", "--filter", "label=com.docker.compose.service=mcp-server",
         "--format", "{{.Names}}"],
        capture_output=True, text=True, timeout=60, check=True,
    ).stdout.split()
    assert names, "no running mcp-server container: start the stack with `make up`"
    out = ""
    for name in names:
        proc = subprocess.run(
            ["docker", "logs", name], capture_output=True, text=True, timeout=60, check=True
        )
        out += proc.stdout + proc.stderr
    return out


async def test_trace_id_appears_in_go_logs(env_file_values: dict[str, str]) -> None:
    trace_id = f"tr-py-{uuid.uuid4().hex[:12]}"
    endpoint = env_file_values["MCP_SERVER_URL"].rstrip("/") + "/mcp"
    mcp = McpClient(SdkTransport(endpoint), timeout_s=10.0, max_retries=1)
    await mcp.get_customer_context(
        CallContext(
            trace_id=trace_id, session_id="sess-py-trace", manager_id="mgr-001", role=Role.CONTEXT
        ),
        CustomerContextRequest(customer_id="cus-001"),
    )
    lines = [line for line in go_server_logs().splitlines() if trace_id in line]
    events = {line.split('"event":"')[1].split('"')[0] for line in lines if '"event":"' in line}
    assert {"tool.request", "tool.response"} <= events, lines
    assert all('"component":"go"' in line for line in lines)
