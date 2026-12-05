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
def private_output(path):
    """Write a new file without replacing an existing one."""

    target = Path(path)

    directory = os.open(
        target.parent,
        os.O_RDONLY | os.O_DIRECTORY,
    )

    try:
        try:
            os.stat(
                target.name,
                dir_fd=directory,
                follow_symlinks=False,
            )

        except FileNotFoundError:
            pass

        else:
            raise FileExistsError(
                "Choose a new output file name."
            )

        temporary = ".descreened-" + token_hex(16)

        fd = os.open(
            temporary,
            os.O_RDWR | os.O_CREAT | os.O_EXCL,
            0o600,
            dir_fd=directory,
        )

        try:
            with os.fdopen(fd, "w+b") as stream:
                yield stream

                stream.flush()
                os.fsync(stream.fileno())

            os.link(
                temporary,
                target.name,
                src_dir_fd=directory,
                dst_dir_fd=directory,
                follow_symlinks=False,
            )

            os.fsync(directory)

        finally:
            os.unlink(
                temporary,
                dir_fd=directory,
            )

    finally:
        os.close(directory)