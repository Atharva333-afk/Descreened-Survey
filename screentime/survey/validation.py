"""Check survey submissions before they are stored."""

import math
from uuid import UUID

from ..errors import Problem
from .definition import CONSENT, FIELDS, VERSION


def idempotency_key(value):
    """Check the key used to safely retry a submission."""

    try:
        parsed = UUID(value or "")

        if parsed.version != 4 or str(parsed) != value:
            raise ValueError

    except ValueError:
        raise Problem(
            400,
            "invalid_key",
            "Send a lowercase UUID v4 in Idempotency-Key.",
        ) from None

    return value


def validate(body):
    """Validate a submission and return its cleaned answers."""

    expected_keys = {
        "version",
        "consentVersion",
        "consent",
        "answers",
    }

    if not isinstance(body, dict) or set(body) != expected_keys:
        raise Problem(
            422,
            "invalid_envelope",
            "Supply version, consentVersion, consent and answers.",
        )

    if (
        body["version"] != VERSION
        or body["consentVersion"] != CONSENT
    ):
        raise Problem(
            409,
            "version_changed",
            "Reload the current questionnaire and review its terms.",
        )

    if body["consent"] is not True:
        raise Problem(
            422,
            "consent_required",
            "Participation requires affirmative agreement.",
            {
                "consent": "Review the participation statement."
            },
        )

    raw_answers = body["answers"]

    if (
        not isinstance(raw_answers, dict)
        or raw_answers.keys() - FIELDS.keys()
    ):
        raise Problem(
            422,
            "invalid_answers",
            "Use only field keys from this questionnaire.",
        )

    errors = {}
    answers = {}

    for key, field in FIELDS.items():
        value = raw_answers.get(key)

        # Missing optional answers are left out.
        if value is None:
            if field.get("required"):
                errors[key] = "An answer is required."

            continue

        kind = field["kind"]

        if kind in ("number", "integer"):
            valid_type = (
                type(value) in (int, float)
                and (
                    kind != "integer"
                    or type(value) is int
                )
            )

            in_range = (
                valid_type
                and field["minimum"] <= value <= field["maximum"]
            )

            if (
                not valid_type
                or not in_range
                or not math.isfinite(value)
            ):
                errors[key] = (
                    f"Enter a {kind} from "
                    f"{field['minimum']} to {field['maximum']}."
                )
            elif kind == "integer":
                answers[key] = value
            else:
                answers[key] = float(value or 0)

        elif kind == "choice":
            if value not in field["options"]:
                errors[key] = "Choose a listed option."
            else:
                answers[key] = value

        else:
            invalid_list = (
                not isinstance(value, list)
                or len(value) > len(field["options"])
                or any(
                    type(item) is not str
                    or item not in field["options"]
                    for item in value
                )
                or len(set(value)) != len(value)
                or ("None" in value and len(value) > 1)
            )

            if invalid_list:
                errors[key] = (
                    "Choose distinct listed options. "
                    "Select None by itself."
                )
            elif value:
                answers[key] = sorted(value)

    # Check that related amounts fit within their totals.
    related_minutes = (
        ("schoolMinutes", "screenMinutes"),
        ("aiMinutes", "schoolMinutes"),
        ("aiMinutes", "screenMinutes"),
        ("beforeBedMinutes", "screenMinutes"),
    )

    for part, whole in related_minutes:
        if (
            part in answers
            and whole in answers
            and answers[part] > answers[whole]
        ):
            label = FIELDS[whole]["label"].rstrip("?").lower()

            errors[part] = (
                f"Cannot exceed the minutes reported for {label}."
            )

    no_ai_tasks = answers.get("aiTasks") == ["None"]

    reported_ai_use = (
        answers.get("aiMinutes", 0) > 0
        or answers.get("aiSessions", 0) > 0
    )

    if no_ai_tasks and reported_ai_use:
        errors["aiTasks"] = (
            "Select the AI tasks you used or skip this answer."
        )

    if (
        "reductionMinutes" in answers
        and answers.get("reductionAttempt") != "Yes"
    ):
        errors["reductionMinutes"] = (
            "Select Yes for a reduction attempt or skip this answer."
        )

    if errors:
        raise Problem(
            422,
            "invalid_answers",
            "Review the highlighted answers.",
            errors,
        )

    return answers
