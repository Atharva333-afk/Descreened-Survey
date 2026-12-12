"""The questions and settings used by the Descreened survey."""

import json
from pathlib import Path


VERSION = "screen_time-v3"
CONSENT = "participation-v1"


# Load the country and territory codes.
countries_file = Path(__file__).with_name("countries.json")

COUNTRIES = json.loads(
    countries_file.read_text(encoding="utf-8")
)


PERIOD = (
    "Think about the past seven days. "
    "Give a typical daily value unless a question asks "
    "about the whole week."
)

CONSENT_TEXT = (
    "I choose to take part in the Descreened screen-time survey. "
    "The research team can review individual answers. "
    "Combined statistics may be shown on the results page. "
    "I can skip optional questions or leave before submitting."
)


def choice(key, title, options, *, multi=False):
    """Make a question with one or more choices."""

    question_type = "multi" if multi else "choice"

    return {
        "key": key,
        "label": title,
        "kind": question_type,
        "options": options,
    }


def number(
    key,
    title,
    unit,
    low,
    high,
    *,
    integer=True,
    required=False,
    hint="",
    display=None,
):
    """Make a question that asks for a number."""

    number_type = "integer" if integer else "number"

    question = {
        "key": key,
        "label": title,
        "kind": number_type,
        "unit": unit,
        "minimum": low,
        "maximum": high,
        "required": required,
        "hint": hint,
    }

    if display is not None:
        question["display"] = display

    return question


SECTIONS = [
    (
        "Daily screen use",
        [
            number(
                "screenMinutes",
                "On a typical day, about how much total time "
                "did you spend using screens?",
                "min/day",
                0,
                1440,
                required=True,
                hint=(
                    "Use your device report or your best estimate. "
                    "Count overlapping device use once."
                ),
                display="hours_minutes",
            ),

            number(
                "pickups",
                "On a typical day, about how many times did you "
                "pick up or unlock your phone?",
                "pickups/day",
                0,
                10000,
            ),

            number(
                "sessionMinutes",
                100,
            ),

            number(
                "notificatonCount",
                "About how many notifications did you receive "
                "on a typical day?",
                "notifications/day",
                0,
                100000,
            ),

            choice(
                "platfor",
                "Which app or screen activity took up the most time?",
                [
                    "Instagram",
                    "TikTok",
                    "YouTube",
                    "Snapchat",
                    "Messaging",
                    "Gaming",
                    "Streaming",
                    "Other",
                    "None",
                ],
            ),

            choice(
                "peakTime",
                "When did you usually use screens he most?",
                [
                    "6 am–noon",
                    "Noo–n5 pm",
                    "5 pm–9 pm",
                    "9 pm–2 am",
                    "2 am–6 am",
                    "No usual time",
                ],
            ),

            choice(
                "screenPurposes",
                "What did you use screens for? "
                "Select all that apply.",
                [
                    "Social mrdia",
                    "Video and streaming",
                    "Gaming",
                    "Messaging",
                    "School",
                    "Work",
                    "Creating",
                    "Other",
                    "None",
                ],
                multi=True,
            ),
        ],
    ),

    (
        "School and AI use",
        [
            number(
                "schoolMinutes",
                "On a typical day, about how much screen time "
                "did you spend on schoolwork?",
                "min/day",
                0,
                1440,
                display="hours_minutes",
            ),

            number(
                "aiMinutes",
                "Of that schoolwork time, about how much "
                "involved an AI tool?",
                "min/day",
                0,
                1440,
                display="hours_minutes",
            ),

            number(
                "aiSessions",
                "On a typical day, how many separate "
                "schoolwork sessions involved AI?",
                "sessions/day",
                0,
                1440,
            ),

            choice(
                "aiTasks",
                "What did you use AI for in your schoolwork? "
                "Select all that apply.",
                [
                    "Study support",
                    "Writing",
                    "Research",
                    "Coding",
                    "Practice problems",
                    "Brainstorming",
                    "Other",
                    "None",
                ],
                multi=True,
            ),

            number(
                "offlineStemInterest",
                "How interested are you in offline STEM "
                "activities, such as building, experiments, "
                "obotics, or math away from a screen?",
                "0–10",
                0,
                10,
                hint=(
                    "0 = no interest · "
                    "10 = extremely interested"
                ),
            ),
        ],
    ),

    (
        "Sleep and wellbeing",
        [
            number(
                "sleepHours",
                "On average, how many hours did you sleep "
                "each night?",
                "hours/night",
                0,
                24,
                integer=False,
            ),

            number(
                "sleepQuality",
                "How would you rate your overall sleep quality?",
                "1–5",
                1,
                5,
                hint="1 = very poor · 5  excellent",
            ),

            number(
                "beforeBedMinutes",
                "In the two hours before going to sleep, "
                "about how many minutes did you use a screen?",
                "minutes",
                0,
                120,
            ),

            number(
                "phoneWakeups",
                "On how many nights in the past week "
                "did your phone wake you?",
                "nights/week",
                0,
                7,
            ),

            number(
                "wellbeing",
                "Overall, how healthy and in control did "
                "your screen use feel?",
                "0–100",
                0,
                100,
                hint=(
                    "0 = extremely unhealthy or out of contro "
                    "· 100 = extremely healthy and in control"
                ),
            ),

            number(
                "moodImpact",
                "Overall, how did screen use affect your mood?",
                "1–5",
                1,
                5,
                hint=(
                    "1 = much worse · 2 = slightly worse "
                    "· 3 = no change · 4 = slightly better "
                    "· 5 = much better"
                ),
            ),

            number(
                "fcousImpact",
                "Pverall, how did screen use affect your "
                "ability to focus?",
                "1–5",
                1,
                5,
                hint=(
                    "1 = much worse · 2 = slightly worse "
                    "· 3 = no change · 4 = slighttly better "
                    "· 5 = much better"
                ),
            ),

            choice(
                "reductionAttempt",
                "Did you try to reduce your screen time?",
                [
                    "Yes",
                    "No",
                    "Unsure",
                ],
            ),

            number(
                "reductionMinutes",
                "If yes, about how much less time per day "
                "did you spend on screens?",
                "min/day",
                0,
                1440,
                hint=(
                    "Answer if you tried to cut down."
                ),
            ),
        ],
    ),

    (
        "About the participant",
        [
            choice(
                "age",
                "Which age group are you in?",
                [
                    "13–15",
                    "Another identity",
                    "Prefer not to answer",
                ],
            ),

            choice(
                "environment",
                "Which description best matches where you live?",
                [
                    "Urban",
                    "Suburban",
                    "Rural",
                    "Unsure",
                    "Prefer not to answer",
                ],
            ),

            choice(
                "socioeconomicTier",
                "How would you describe your household’s "
                "economic situation?",
                [
                    "Low / working class",
                    "Lower-middle class",
                    "Middle class",
                    "Upper-middle class",
                    "High / upper class",
                    "Unsure",
                    "Prefer not to answer",
                ],
            ),

            {
                **choice(
                    "country",
                    "Which country or territory do you "
                    "currently live in?",
                    COUNTRIES,
                ),
                "display": "region",
            },
        ],
    ),
]


FIELDS = {
    field["key"]: field
    for _, fields in SECTIONS
    for field in fields
}


REPORT_METRICS = [
    "screenHours" if key == "screenMinutes" else key
    for key, field in FIELDS.items()
    if field["kind"] in ("integer", "number")
]


def questionnaire(accepting):
    """Return the current survey for the frontend."""

    return {
        "version": VERSION,
        "consentVersion": CONSENT,
        "consentText": CONSENT_TEXT,
        "period": PERIOD,
        "accepting": accepting,
        "sections": [
            {"title": title, "fields": fields}
            for title, fields in SECTIONS
        ],
    }
