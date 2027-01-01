"""Rules for publishing survey results."""

# Publish after each accepted survey.
BATCH_SIZE = 1

# Minimum numbers of answers needed for public results.
CELL_MIN = 5
COUNTRY_MIN = 10
PAIR_MIN = 10


# Measures included when comparing groups.
GROUP_METRICS = (
    "screenHours",
    "schoolMinutes",
    "aiMinutes",
    "sleepHours",
    "wellbeing",
)


# Questions that can be shown as groups.
DIMENSIONS = (
    "age",
    "gender",
    "environment",
    "socioeconomicTier",
    "platform",
    "peakTime",
    "country",
    "reductionAttempt",
    "screenPurposes",
    "aiTasks",
)


# Questions where people can pick several answers.
MULTI = ("screenPurposes", "aiTasks")


# Pairs of measures used for correlations.
PAIRS = {
    "screenSleep": ("screenHours", "sleepHours"),
    "schoolAI": ("schoolMinutes", "aiMinutes"),
    "nightSleep": ("nightUsePct", "sleepHours"),
    "wellbeingSleep": ("wellbeing", "sleepHours"),
    "pickupsScreen": ("pickups", "screenHours"),
}


# Groups for the daily screen-time chart.
BANDS = (
    "Under 3h",
    "3 to <6h",
    "6 to <9h",
    "9 to <12h",
    "12h+",
)


def visible_labels(counts, minimum, *, exclusive):
    """Choose which groups have enough responses to display."""

    visible = {
        k
        for k, n in counts.items()
        if n >= minimum
    }

    small = sum(
        0 < n < minimum
        for n in counts.values()
    )

    if exclusive and small == 1 and visible:
        visible.remove(
            min(visible, key=lambda k: (counts[k], k))
        )

    return visible
