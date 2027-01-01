"""The form, JSON contract, validator and reporting dimensions share this instrument."""
import json
from pathlib import Path

VERSION = "screen-time-v3"
CONSENT = "participation-v2"
COUNTRIES = json.loads(Path(__file__).with_name("countries.json").read_text())
PERIOD = "Think of a typical day in the past 7 days and pick the closest answer. You can skip any question except the first."
CONSENT_TEXT = ("I choose to submit these answers for the Descreened screen-time survey. "
                "The study team can review individual answers. The results page shows grouped statistics. "
                "I can skip any question except the first, or leave before sending.")


def choice(key, title, options, *, multi=False):
    return dict(key=key, label=title, kind="multi" if multi else "choice", options=options)


def number(key, title, unit, low, high, *, values=None, integer=True, required=False, hint=""):
    return dict(key=key, label=title, kind="integer" if integer else "number",
                unit=unit, minimum=low, maximum=high, values=values, required=required, hint=hint)


SCALE = "1 = much worse, 3 = no change, 5 = much better"
# Dropdown choices only. The API still accepts any number between the minimum and maximum.
TENS = list(range(0, 101, 10))
COUNTS = TENS + [150, 200, 300, 400, 500, 750, 1000]

SECTIONS = [
    ("Screen time", [
        number("screenMinutes", "How long do you use screens in a day?", "min/day", 0, 1440, required=True,
               hint="All devices together. If you use two at once, count that time once."),
        choice("screenPurposes", "What do you use screens for? Pick all that apply.",
               ["Social media", "Video and streaming", "Gaming", "Messaging", "School", "Work", "Creating", "Other", "None"], multi=True),
        choice("platform", "Which app or activity do you use most?",
               ["Instagram", "Gaming", "TikTok", "Streaming", "YouTube", "Snapchat", "Messaging", "Other", "None"]),
        choice("peakTime", "When do you use screens most?",
               ["6 am–noon", "Noon–5 pm", "5 pm–9 pm", "9 pm–2 am", "2 am–6 am", "No usual time"]),
        number("nightUsePct", "How much of your screen time is between 9 pm and 6 am?", "%", 0, 100, values=TENS),
        number("sessionMinutes", "How long is one typical screen session?", "minutes", 0, 1440, integer=False,
               values=[0, 1, 2, 5, 10, 15, 20, 30, 45, 60, 90, 120, 180, 240, 360, 480, 720]),
        number("pickups", "How often do you pick up your phone?", "times a day", 0, 10000, values=COUNTS),
        number("notificationCount", "How many notifications do you get in a day?", "a day", 0, 100000, values=COUNTS + [2000, 5000]),
    ]),
    ("School and learning", [
        number("schoolMinutes", "How much of your daily screen time is for school?", "min/day", 0, 1440),
        number("aiMinutes", "How much of that school time uses AI?", "min/day", 0, 1440),
        number("aiSessions", "How many times a day do you use AI for schoolwork?", "times a day", 0, 1440,
               values=[*range(11), 15, 20, 30, 50]),
        choice("aiTasks", "What schoolwork do you use AI for? Pick all that apply.",
               ["Study support", "Writing", "Research", "Coding", "Practice problems", "Brainstorming", "Other", "None"], multi=True),
        number("offlineStemInterest", "How interested are you in offline STEM, like experiments, building or robotics?", "", 0, 10,
               values=list(range(11)), hint="0 = not interested, 10 = very interested"),
    ]),
    ("Sleep", [
        number("sleepHours", "How long do you sleep each night?", "hours", 0, 24, integer=False,
               values=[n / 2 for n in range(49)]),
        number("sleepQuality", "How well do you sleep?", "", 1, 5, values=list(range(1, 6)), hint="1 = very poorly, 5 = very well"),
        number("beforeBedMinutes", "In the 2 hours before sleep, how long do you use a screen?", "minutes", 0, 120,
               values=list(range(0, 121, 10))),
        number("phoneWakeups", "How many nights in the past week did your phone wake you?", "nights", 0, 7, values=list(range(8))),
    ]),
    ("How it affects you", [
        number("moodImpact", "How does screen use affect your mood?", "", 1, 5, values=list(range(1, 6)), hint=SCALE),
        number("focusImpact", "How does screen use affect your focus?", "", 1, 5, values=list(range(1, 6)), hint=SCALE),
        number("wellbeing", "How healthy does your screen use feel?", "out of 100", 0, 100, values=TENS,
               hint="0 = out of control, 100 = healthy and in control"),
        choice("reductionAttempt", "Did you try to cut your screen time in the past week?", ["Yes", "No", "Unsure"]),
        number("reductionMinutes", "How much did you cut per day?", "min/day", 0, 1440, hint="Pick 0 if it did not go down."),
    ]),
    ("About you", [
        choice("age", "How old are you?", ["13–15", "16–18", "19–21", "Outside 13–21", "Prefer not to answer"]),
        choice("gender", "What is your gender?", ["Female", "Male", "Nonbinary", "Another identity", "Prefer not to answer"]),
        {**choice("country", "Where do you live?", COUNTRIES), "display": "region"},
        choice("environment", "What kind of area do you live in?", ["Urban", "Suburban", "Rural", "Unsure", "Prefer not to answer"]),
        choice("socioeconomicTier", "How would you describe your household\u2019s finances?",
               ["Low / working class", "Lower-middle class", "Middle class", "Upper-middle class", "High / upper class", "Unsure", "Prefer not to answer"]),
    ]),
]
FIELDS = {f["key"]: f for _, fields in SECTIONS for f in fields}
REPORT_METRICS = ["screenHours" if k == "screenMinutes" else k for k, f in FIELDS.items()
                  if f["kind"] in ("integer", "number")]


def questionnaire(accepting):
    return {"version": VERSION, "consentVersion": CONSENT, "consentText": CONSENT_TEXT,
            "accepting": bool(accepting), "recallPeriod": PERIOD,
            "sections": [{"title": title, "fields": fields} for title, fields in SECTIONS]}