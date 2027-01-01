import math
from uuid import UUID

from ..errors import Problem
from .definition import CONSENT, FIELDS, VERSION


def idempotency_key(value):
    try:
        parsed = UUID(value or "")
        if parsed.version != 4 or str(parsed) != value:
            raise ValueError
    except ValueError:
        raise Problem(400, "invalid_key", "Send a lowercase UUID v4 in Idempotency-Key.") from None
    return value


def validate(body):
    if not isinstance(body, dict) or set(body) != {"version", "consentVersion", "consent", "answers"}:
        raise Problem(422, "invalid_envelope", "Supply version, consentVersion, consent and answers.")
    if body["version"] != VERSION or body["consentVersion"] != CONSENT:
        raise Problem(409, "version_changed", "Reload the current questionnaire and review its terms.")
    if body["consent"] is not True:
        raise Problem(422, "consent_required", "Participation requires affirmative agreement.", {"consent": "Review the participation statement."})
    raw = body["answers"]
    if not isinstance(raw, dict) or raw.keys() - FIELDS.keys():
        raise Problem(422, "invalid_answers", "Use only field keys from this questionnaire.")
    errors = {}
    answers = {}
    for key, field in FIELDS.items():
        value = raw.get(key)
        if value is None:
            if field.get("required"):
                errors[key] = "An answer is required."
            continue
        kind = field["kind"]
        if kind in ("number", "integer"):
            valid_type = type(value) in (int, float) and (kind != "integer" or type(value) is int)
            if not valid_type or not field["minimum"] <= value <= field["maximum"] or not math.isfinite(value):
                errors[key] = f"Enter a {kind} from {field['minimum']} to {field['maximum']}."
            else:
                answers[key] = value if kind == "integer" else float(value or 0)
        elif kind == "choice":
            if value not in field["options"]:
                errors[key] = "Choose a listed option."
            else:
                answers[key] = value
        elif (not isinstance(value, list) or len(value) > len(field["options"])
              or any(type(v) is not str or v not in field["options"] for v in value)
              or len(set(value)) != len(value) or ("None" in value and len(value) > 1)):
            errors[key] = "Choose distinct listed options. Select None by itself."
        elif value:
            answers[key] = sorted(value)

    for part, whole in (("schoolMinutes", "screenMinutes"), ("aiMinutes", "schoolMinutes"),
                        ("aiMinutes", "screenMinutes"), ("beforeBedMinutes", "screenMinutes")):
        if part in answers and whole in answers and answers[part] > answers[whole]:
            errors[part] = f"This is more than your answer to \u201c{FIELDS[whole]['label']}\u201d"
    if answers.get("aiTasks") == ["None"] and (answers.get("aiMinutes", 0) > 0 or answers.get("aiSessions", 0) > 0):
        errors["aiTasks"] = "Select the AI tasks you used or skip this answer."
    if "reductionMinutes" in answers and answers.get("reductionAttempt") != "Yes":
        errors["reductionMinutes"] = "Select Yes for a reduction attempt or skip this answer."
    if errors:
        raise Problem(422, "invalid_answers", "Review the highlighted answers.", errors)
    return answers