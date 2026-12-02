import sqlite3

from fastapi import Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .config import WEB
from .errors import Problem, problem_response


def page(name):
    return FileResponse(
        WEB / name / "index.html",
        media_type="text/html",
    )


def install_common(app, asset_dirs, *, archive=False):
    for name, directory in asset_dirs.items():
        app.mount(
            "/assets/" + name,
            StaticFiles(directory=directory),
            name="assets-" + name,
        )

    @app.middleware("http")
    async def headers(request, call_next):
        response = await call_next(request)

        style = "'self' 'unsafe-inline'"

        response.headers["Content-Security-Policy"] = (
            f"default-src 'self'; "
            f"script-src 'self'; "
            f"style-src {style}; "
            f"connect-src 'self'; "
            "object-src 'none'; "
            "frame-ancestors 'none'; "
            "base-uri 'none'; "
            "form-action 'self'"
        )

        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers.setdefault("Cache-Control", "no-store")

        return response

    @app.exception_handler(sqlite3.OperationalError)
    async def database_problem(request: Request, exc):
        code = getattr(exc, "sqlite_errorcode", 0) or 0

        if code & 0xFF in (
            sqlite3.SQLITE_BUSY,
            sqlite3.SQLITE_LOCKED,
        ):
            return await problem_response(
                request,
                Problem(
                    503,
                    "database_busy",
                    "Retry the request shortly.",
                    headers={"Retry-After": "2"},
                ),
            )

        return await problem_response(
            request,
            Problem(
                503,
                "storage_unavailable",
                "Storage is unavailable.",
            ),
        )