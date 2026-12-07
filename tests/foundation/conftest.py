"""Shared helpers: environment loading and access to the compose Postgres."""
import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = os.environ.get("ENV_FILE", ".env.local")


def load_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, _, value = line.partition("=")
            values[key] = value
    return values


@pytest.fixture(scope="session")
def env() -> dict[str, str]:
    path = ROOT / ENV_FILE
    if not path.exists():
        pytest.skip(f"{ENV_FILE} not found")
    return load_env(path)


def compose(*args: str, timeout: int = 600) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["docker", "compose", "--env-file", ENV_FILE, *args],
        cwd=ROOT, capture_output=True, text=True, timeout=timeout,
    )


@pytest.fixture(scope="session")
def psql(env):
    """Run SQL as the given role inside the postgres container; returns CompletedProcess."""

    def run(sql: str, user: str | None = None, password: str | None = None) -> subprocess.CompletedProcess:
        user = user or env["POSTGRES_USER"]
        args = ["exec", "-T"]
        if password:
            args += ["-e", f"PGPASSWORD={password}"]
        args += ["postgres", "psql", "-h", "127.0.0.1", "-U", user, "-d", env["POSTGRES_DB"],
                 "-Atq", "-v", "ON_ERROR_STOP=1", "-c", sql]
        return compose(*args)

    return run


def bash_executable() -> str:
    """First bash on PATH that is not the Windows WSL launcher (System32)."""
    import shutil
    for directory in os.environ.get("PATH", "").split(os.pathsep):
        candidate = shutil.which("bash", path=directory)
        if candidate and "system32" not in candidate.lower():
            return candidate
    raise RuntimeError("no usable bash found")
