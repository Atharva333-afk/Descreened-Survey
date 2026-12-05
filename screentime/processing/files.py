"""File helpers for offline analysis."""

from contextlib import contextmanager
from pathlib import Path
from secrets import token_hex

import os
import stat


@contextmanager
def regular_input(path, maximum, *, private=False):
    flags = (
        os.O_RDONLY
        | os.O_NOFOLLOW
        | os.O_NONBLOCK
        | os.O_NOCTTY
    )

    fd = os.open(path, flags)

    try:
        info = os.fstat(fd)

        if not stat.S_ISREG(info.st_mode):
            raise ValueError(
                "Input must be a regular file."
            )

        if info.st_size > maximum:
            raise ValueError(
                "Input exceeds the maximum file size."
            )

        if private and (
            info.st_uid != os.geteuid()
            or info.st_mode & 0o077
        ):
            raise ValueError(
                "The authentication key must be private "
                "to its owner."
            )

        with os.fdopen(
            fd,
            "rb",
            closefd=False,
        ) as stream:
            yield stream

    finally:
        os.close(fd)


def read_bounded(stream, maximum):
    data = stream.read(maximum + 1)

    if len(data) > maximum:
        raise ValueError(
            "Input exceeds the maximum read size."
        )

    return data


@contextmanager
