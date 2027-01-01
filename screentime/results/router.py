from contextlib import closing

from fastapi import APIRouter, Request, Response

from ..db import connect
from .publication import EMPTY_SUMMARY

router = APIRouter(prefix="/api/v1/results")


@router.get("/summary")
def summary(request: Request):
    with closing(connect(request.app.state.settings.live_db, readonly=True)) as db:
        content = db.execute("SELECT summary FROM publication WHERE id=1").fetchone()[0] or EMPTY_SUMMARY
    return Response(content, media_type="application/json")
