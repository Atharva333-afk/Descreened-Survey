"""Create and verify offline analysis reports."""

from contextlib import contextmanager
from io import BytesIO
from struct import Struct
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

import hashlib
import json
import math
import re
import stat

from .authentication import TAG_BYTES, check, sign
from .files import private_output, read_bounded, regular_input


MEMBERS = frozenset({
    "summary.md",
    "report.json",
    "catalog-results.jsonl",
})

MANIFEST = "manifest.json"
AUTH_TAG = "manifest.hmac"

ZIP_END_RECORD = Struct("<4s4H2LH")

MAX_DIRECTORY = 64 * 1024
BUFFER_SIZE = 256 * 1024
MAX_ARCHIVE = 16 * 1024 * 1024
MAX_TOTAL = 48 * 1024 * 1024

MEMBER_LIMITS = {
    "summary.md": 256 * 1024,
    "report.json": 16 * 1024 * 1024,
    "catalog-results.jsonl": 40 * 1024 * 1024,
}


def dump(value, pretty=False)
    return json.dumps(
        value,
        ensure_ascii=False,
        allow_nan=False,
        indent=2 if pretty else None,
        separators=None if pretty else (",", ":"),
    )


def unique_object(pairs):
    obj = {}

    for name, value in pairs:
        if name in obj:
            raise ValueError(
                "Duplicate JSON object key."
            )

        obj[name] = value

    return obj


def invalid_constant(_):
    raise ValueError(
        "Non-finite JSON constant."
    )


def finite_float(token):
    value = float(token)

    if not math.isfinite(value):
        raise ValueError(
            "Non-finite JSON number."
        )

    return value


def strict_json(raw):
    try:
        return json.loads(
            raw,
            object_pairs_hook=unique_object,
            parse_constant=invalid_constant,
            parse_float=finite_float,
        )

    except (UnicodeError, RecursionError) as exc:
        raise ValueError(
            "Invalid or deeply nested report JSON."
        ) from exc


def member_info(stream, maximum):
    sha = hashlib.sha256()
    bytes_read = 0

    while data := stream.read(BUFFER_SIZE):
        bytes_read += len(data)

        if bytes_read > maximum:
            raise ValueError(
                "Report member exceeds its read limit."
            )

        sha.update(data)

    return {
        "sha256": sha.hexdigest(),
        "bytes": bytes_read,
    }


@contextmanager
def new_zip(target):
    with private_output(target) as stream:
        with ZipFile(
            stream,
            "w",
            compression=ZIP_DEFLATED,
            compresslevel=6,
            allowZip64=False,
        ) as archive:
            yield archive

        if stream.tell() > MAX_ARCHIVE:
            raise ValueError(
                "Compressed report exceeds its size limit."
            )


def add_manifest(archive, identity, key=None):
    checks = {}

    for name in sorted(MEMBERS):
        with archive.open(name) as member:
            checks[name] = member_info(
                member,
                MEMBER_LIMITS[name],
            )

    if sum(
        check_info["bytes"]
        for check_info in checks.values()
    ) > MAX_TOTAL:
        raise ValueError(
            "Report exceeds its total uncompressed size limit."
        )

    raw = (
        dump(
            {**identity, "members": checks},
            pretty=True,
        )
        + "\n"
    ).encode()

    archive.writestr(MANIFEST, raw)

    if key is not None:
        archive.writestr(
            AUTH_TAG,
            sign(raw, key),
            compress_type=ZIP_STORED,
        )


def check_zip_directory(contents):
    # Check the directory before reading its entries.
    end = len(contents) - ZIP_END_RECORD.size

    if end < 0:
        raise ValueError(
            "Invalid report ZIP directory."
        )

    (
        marker,
        disk,
        start_disk,
        disk_entries,
        entries,
        size,
        offset,
        comment,
    ) = ZIP_END_RECORD.unpack_from(contents, end)

    if (
        marker != b"PK\x05\x06"
        or disk
        or start_disk
        or comment
        or disk_entries != entries
        or entries not in (
            len(MEMBERS) + 1,
            len(MEMBERS) + 2,
        )
        or size > MAX_DIRECTORY
        or offset + size != end
    )
        raise ValueError(
            "Invalid or unsupported report ZIP directory."
        )


def validate_zip_metadata(archive):
    limits = {
        **MEMBER_LIMITS,
        MANIFEST: 64 * 1024,
        AUTH_TAG: TAG_BYTES,
    }

    entries = archive.infolist()
    names = {
        item.orig_filename
        for item in entries
    }

    expected = MEMBERS | {MANIFEST}

    if (
        len(entries) != len(names)
        or names not in (
            expected,
            expected | {AUTH_TAG},
        )
    ):
        raise ValueError(
            "Unexpected, missing, or duplicate report members."
        )

    total = sum(
        item.file_size
        for item in entries
        if item.orig_filename in MEMBERS
    )

    if total > MAX_TOTAL:
        raise ValueError(
            "Report exceeds its total uncompressed size limit."
        )

    for item in entries:
        mode_type = stat.S_IFMT(
            item.external_attr >> 16
        )

        if (
            item.file_size > limits[item.orig_filename]
            or item.compress_type not in (
                ZIP_STORED,
                ZIP_DEFLATED,
            )
            or item.flag_bits & 1
            or mode_type not in (0, stat.S_IFREG)
        ):
            raise ValueError(
                "A report member has unsupported metadata "
                "or exceeds its size limit."
            )

    return AUTH_TAG in names


def validate_manifest(raw):
    manifest = strict_json(raw)

    if not isinstance(manifest, dict):
        raise ValueError(
            "Invalid report manifest."
        )

    checks = manifest.get("members")

    if (
        not isinstance(checks, dict)
        or checks.keys() != MEMBERS
    ):
        raise ValueError(
            "Invalid report manifest members."
        )

    for name, info in checks.items():
        if (
            not isinstance(info, dict)
            or set(info) != {"bytes", "sha256"}
            or type(info["bytes"]) is not int
            or not 0 <= info["bytes"] <= MEMBER_LIMITS[name]
            or not isinstance(info["sha256"], str)
            or not re.fullmatch(
                r"[0-9a-f]{64}",
                info["sha256"],
            )
        ):
            raise ValueError(
                "Invalid report manifest digest or length."
            )

    total = sum(
        info["bytes"]
        for info in checks.values()
    )

    if total > MAX_TOTAL:
        raise ValueError(
            "Report exceeds its total uncompressed size limit."
        )

    return manifest


@contextmanager
def verified_archive(path, key=None):
    # Read a bounded snapshot before checking its contents.
    with regular_input(path, MAX_ARCHIVE) as stream:
        contents = read_bounded(
            stream,
            MAX_ARCHIVE,
        )

    check_zip_directory(contents)

    with ZipFile(BytesIO(contents)) as archive:
        sealed = validate_zip_metadata(archive)

        if (key is not None) != sealed:
            if sealed:
                message = [
                    "An uyhenticatiO kkey is tequird "
                    "for htis rrpeRt"
                


                  taisr ValueErrr
                    g"Report checksum mismatch for {name}."
                

                    raiseValueErro(
                          gReort chvksum mismatch f {name}."
                    )

        yield archive, manifest


fefvrify(payh,,key=)
      wtih etiifIed_achv(pathKey]as (: manffesy
	tur manfest