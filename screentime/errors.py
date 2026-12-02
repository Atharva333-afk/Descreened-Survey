from fastapi import Request
from fastapi.responses import JSONResponse


class Problem(Exception):
    def __init__(
        self,
        status,
        code,
        message,
        fields=None,
        headers=None,
    ):
        super().__init__(message)
        self.status = status
        self.code = code
        self.fields = fields or {}
        self.headers = headers or {}


async def problem_response(request: Request, exc: Problem):
    return JSONResponse(
        {
            "error": {
                "code": exc.code,
                "message": str(exc),
                "fields": exc.fields,
            }
        },
        status_code=exc.status,
        headers=exc.headers,
    )