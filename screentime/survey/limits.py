import hashlib
import hmac
import json

from ..errors import Problem


BODY_LIMIT = 16 * 1024
WINDOW = 600


def reserve(db, address, now, secret, limit):
    start = int(now) // WINDOW * WINDOW

    token = hmac.new(
        secret,
        f"{start}|{address}".encode(),
        hashlib.sha256,
    ).hexdigest()

    db.execute(
        "DELETE FROM rate_windows WHERE window_start < ?",
        (start,),
    )

    row = db.execute(
        "SELECT used FROM rate_windows WHERE client_token = ?",
        (token,),
    ).fetchone()

    if row and row["used"] >= limit:
        raise Problem(
            429,
            "rate_limited",
            "This connection has submitted too many responses. "
            "Try again later.",
            headers={
                "Retry-After": str(
                    max(1, start + WINDOW - int(now))
                )
            },
        )

    db.execute(
        """
        INSERT INTO rate_windows VALUES (?, ?, 1)
        ON CONFLICT(client_token)
        DO UPDATE SET used = used + 1
        """,
        (token, start),
    )


def unique_keys(pairs):
    result = {}

    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate key")

        result[key] = value

    return result


def invalid_constant(_):
    raise ValueError("Non-finite JSON number")


async def read_json(request):
    content_type = request.headers.get(
        "content-type", ""
    ).split(";")[0].strip().lower()

    if content_type != "application/json":
        raise Problem(
            415,
            "content_type",
            "Send UTF-8 application/json.",
        )

    body = bytearray()

    async for chunk in request.stream():
        if len(body) + len(chunk) > BODY_LIMIT:
            raise Problem(
                413,
                "body_too_large",
                "This questionnaire exceeds the request size limit.",
            )

        body.extend(chunk)

    try:
        return json.loads(
            body.decode("utf-8"),
            object_pairs_hook=unique_keys,
            parse_constant=invalid_constant,
        )
    except (ValueError, RecursionError):
        raise Problem(
            400,
            "invalid_json",
            "Send a single UTF-8 JSON object with distinct keys.",
        ) from None