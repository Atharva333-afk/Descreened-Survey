from .definition import CONSENT, FIELDS, VERSION


def field_schema(field):
    kind = field["kind"]

    if kind == "multi":
        schema = {
            "type": "array",
            "items": {
                "type": "string",
                "enum": field["options"],
            },
            "uniqueItems": True,
        }
    elif kind == "choice":
        schema = {
            "type": "string",
            "enum": field["options"],
        }
    else:
        schema = {
            "type": kind,
            "minimum": field["minimum"],
            "maximum": field["maximum"],
        }

    if not field.get("required"):
        schema = {"anyOf": [schema, {"type": "null"}]}

    return {**schema, "description": field["label"]}


SUBMISSION_DOC = {
    "parameters": [
        {
            "name": "Idempotency-Key",
            "in": "header",
            "required": True,
            "schema": {"type": "string", "format": "uuid"},
            "description": "Keep the same key when retrying.",
        }
    ],
    "requestBody": {
        "required": True,
        "content": {
            "application/json": {
                "schema": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": [
                        "version",
                        "consentVersion",
                        "consent",
                        "answers",
                    ],
                    "properties": {
                        "version": {"const": VERSION},
                        "consentVersion": {"const": CONSENT},
                        "consent": {"const": True},
                        "answers": {
                            "type": "object",
                            "additionalProperties": False,
                            "required": ["screenMinutes"],
                            "properties": {
                                key: field_schema(field)
                                for key, field in FIELDS.items()
                            },
                        },
                    },
                }
            }
        },
    },
}
