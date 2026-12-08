"""The real app. The environment is read when the app starts, not when the module is imported."""

from app.http import create_app

app = create_app()
