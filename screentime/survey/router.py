from fastapi import APIRouter, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse

from ..errors import Problem
from .definition import questionnaire
from .limits import read_json
from .service import is_open, submit
from .validation import idempotency_key, validate

router = APIRouter(prefix="/api/v1")


@router.get("/survey")
def survey(request: Request):
    return questionnaire(is_open(request.app.state.settings.live_db))


@router.post("/submissions")
async def create(request: Request):
    settings = request.app.state.settings
    origin = request.headers.get("origin")
    if origin and origin not in (str(request.base_url).rstrip("/"), *settings.allowed_origins):
        raise Problem(403, "origin_denied", "This origin is not enabled for survey submissions.")
    key = idempotency_key(request.headers.get("Idempotency-Key"))
    answers = validate(await read_json(request))
    result, created = await run_in_threadpool(submit, settings.live_db, key, answers,
                                              request.client.host if request.client else "unknown", settings.rate_limit)
    return JSONResponse(result, status_code=201 if created else 200)
