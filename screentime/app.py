from contextlib import closing

from fastapi import FastAPI

from .config import Settings, WEB
from .db import connect, migrate
from .errors import Problem, problem_response
from .http import install_common


def create_app(settings=None):
    settings = settings or Settings.from_env()
    migrate(settings.live_db)
    app = FastAPI(title="Descreened survey and results", version="1.0", openapi_url=None)
    app.state.settings = settings
    app.add_exception_handler(Problem, problem_response)
    install_common(app, {k: WEB / k for k in ("shared", "survey", "results")})

    @app.get("/health/ready")
    def readiness():
        with closing(connect(settings.live_db, readonly=True)) as db:
            db.execute("SELECT accepting FROM control WHERE id=1").fetchone()
            db.execute("SELECT through_seq FROM publication WHERE id=1").fetchone()
        return {"status": "ready"}

    return app