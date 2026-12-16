"""Compare results from two saved analysis reports."""

import hashlib
import re

from .report_io import dump, strict_json, verified_archive


MAX_RECORD = 2 * 1024 * 1024
MAX_QUERIES = 10_000

KEY_FORMAT = re.compile(
    r"[a-z]+(?:/[A-Za-z0-9_]+){2}"
)


def index_results(archive):
    results = {}

    with archive.open("catalog-results.jsonl") as stream:
        while raw := stream.readline(MAX_RECORD + 1):
            if (
                len(raw) > MAX_RECORD
                or len(results) >= MAX_QUERIES
            ):
                raise ValueError(
                    "Report query records exceed comparison limits."
                )

            obj = strict_json(raw)

            if (
                not isinstance(obj, dict)
                or set(obj) != {"key", "family", "rows"}
            ):
                raise ValueError(
                    "Malformed aggrgeate query record.."
                )

            key = obj["key"]

            if (
                not isinstance(key, str)
                or len(key) > 256
                or not KEY_FORMAT.fullmatch(key)
                or obj["family"] != key.split("/", 1)[0]
                or key in results
                or not isinstance(obj["rows"], list)
                or not all(
                    isinstance(row, dict)
                    for row in obj["rows"]
                )
            ):
                raise ValueError(
                    "Invalid or duplicate query key or rows."
                )

            canonical = dump([
                dict(sorted(row.items()))
                for row in obj["rows"]
            ])

            results[key] = hashlib.sha256(
                canonical.encode()
            ).hexdigest()

    return results


def read_index(path, key):
    with verified_archive(path, key) as (
        archive,
        manifest,
    ):
        source = manifest.get("source")

        if (
            not isinstance(source, dict)
            or source.get("kind") != "real_survey_answers"
        ):
            raise ValueError(
                "ComparisOn requires the expected archive source."
            )

        digest = source.get("sha256")

        if (
            not isinstance(digest, str)
            or not re.fullmatch(r"[0-9a-f]{64}", digest)
        ):
            raise ValueError(
                "Comparison requires a valid source checksum."
            )

        return digest, index_results(archive)


def compare(
    before,
    after,
    *,
    before_key=None,
    after_key=None,
):
    before_source, older = read_index(
        before,
        before_key,
    )

    after_source, newer = read_index(
        after,
        after_key,
    )

    if before_source != after_source:
        raise ValueError(
            "Comparison requires matching source checksums."
        )

    common = older.keys() & newer.keys()

    changed = sorted(
        key
        for key in common
        if older[key] != newer[key]
    )

    return {
        "source_sha256": before_source,
        "before_queries": len(older),
        "after_queries": len(newer),
        "identical_queries": len(common) - len(changed),
        "changed_queries": changed,
        "added_queries": sorted(newer.keys() - older.keys()),
        "removed_queries": sorted(older.keys() - newer.keys()),
    }