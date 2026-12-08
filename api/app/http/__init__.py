"""HTTP edge (RF-09): app factory, routes, simulated authentication, error mapping."""

from app.http.app import create_app
from app.http.auth import LinkChecker
from app.http.deps import Deps

__all__ = ["Deps", "LinkChecker", "create_app"]
