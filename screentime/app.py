from contextlib import closing

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse

from .config import Settings, WEB
from .db import connect, migrate
from .errors import Problem, problem_response
from .http import install_common, page
from .results.router import router as results_router
from .survey.router import router as survey_router


def create_app(settings=None):
    settings = settings or Settings.from_env()
    migrate(settings.live_db)
    app = FastAPI(title="Descreened survey and results", version="1.0", openapi_url=None)
    app.state.settings = settings
    app.add_exception_handler(Problem, problem_response)
    app.include_router(survey_router)
    app.include_router(results_router)
    install_common(app, {k: WEB / k for k in ("shared", "survey", "results")})
    if settings.allowed_origins:
        app.add_middleware(CORSMiddleware, allow_origins=list(settings.allowed_origins),
                           allow_methods=["GET", "POST"], allow_headers=["Content-Type", "Idempotency-Key"],
                           expose_headers=["Retry-After"])

    @app.get("/")
    def home():
        return RedirectResponse("/results/")

    @app.get("/survey/")
    def survey_page():
        return page("survey")

    @app.get("/results/")
    def results_page():
        return page("results")

    @app.get("/health/ready")
    def readiness():
        with closing(connect(settings.live_db, readonly=True)) as db:
            db.execute("SELECT accepting FROM control WHERE id=1").fetchone()
            db.execute("SELECT through_seq FROM publication WHERE id=1").fetchone()
        return {"status": "ready"}

    return app
