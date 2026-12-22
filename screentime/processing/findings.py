from .distributions import select_distribution_findings


def fmt(value):
    return f"{value:.3f}" if value is not None else "undefined"


def top_numeric(records, limit=6):
    usable = [
        row for row in records
        if row["pearson"] is not None
    ]

    return sorted(
        usable,
        key=lambda row: (
            -abs(row["pearson"]),
            row["fields"],
        ),
    )[:limit]


def ranked_changes(records, condition, limit=6):
    usable = [
        row for row in records
        if row["conditional"][condition].get(
            "change_from_all_rows"
        ) is not None
    ]

    return sorted(
        usable,
        key=lambda row: (
            -abs(
                row["conditional"][condition][
                    "change_from_all_rows"
                ]
            ),
            row["fields"],
        ),
    )[:limit]


def largest_residuals_category(records, limit=6):
    usable = [
        row for row in records
        if row["corrected_cramers_v"] is not None
    ]

    return sorted(
        usable,
        key=lambda row: (
            -row["corrected_cramers_v"],
            row["fields"],
        ),
    )[:limit]


def selected_findings(report):
    pairs = report["numeric_relationships"]

    lookup = {
        frozenset(row["fields"]): row
        for row in pairs
    }

    names = (
        (
            "Daily_Screen_Hours",
            "Sleep_Score",
        ),
        (
            "School_Screen_Use_Minutes",
            "AI_Assisted_School_Use_Minutes",
        ),
        (
            "Daily_Pickups",
            "Daily_Screen_Hours",
        ),
    )

    comparisons = report["standardized_comparisons"]

    reversals = [
        row for row in comparisons
        if row["direction_reversal_on_common_support"]
    ]

    relations = [
        pair for pair in pairs
        if pair["conditional"][
            "Usage_Template_ID"
        ].get("direction_reversal")
    ]

    return {
        **select_distribution_findings(report["catalog"]),
        "selected_pairs": [
            lookup[frozenset(name)]
            for name in names
        ],
        "largest_marginal_numeric_associations": (
            top_numeric(pairs)
        ),
        "largest_changes_after_within_template_centering": (
            ranked_changes(pairs, "Usage_Template_ID")
        ),
        "top_categorical_associations": (
            largest_residuals_category(
                report["catalog"]["categorical_associations"]
            )
        ),
        "within_template_direction_reversals": len(relations),
        "standardized_mean_direction_reversals": len(reversals),
        "standardized_reversal_examples": reversals[:8],
        "standardized_mean_comparisons": len(comparisons),
    }


def markdown(report):
    meta = report["source"]
    findings = report["findings"]

    template = report["construction"]["templates"]
    formulas = report["construction"]["formula_checks"]

    missing = sum(
        field["missing"]
        for field in report["completeness"]["fields"]
    )

    audit = formulas["pickup_minutes_above_daily"]

    model = report["models"]["ridge_diagnostics"][
        "model_sleep_from_documented_inputs"
    ]["evaluations"]

    lines = [
        "# Descreened real survey answers analysis",
        "",
        (
            f"Analyzed **{meta['profiles']:,} real survey answers** "
            f"across **{meta['fields']} fields**."
        ),
        "",
        (
            "These findings summarize relationships observed across "
            "the collected survey responses."
        ),
        "",
        "## Coverage and data checks",
        "",
        (
            f"- **{template['templates']:,} usage groups** "
            "are represented in the survey dataset. The effective group "
            "count by inverse share concentration is "
            f"{template['effective_template_count_inverse_concentration']:.1f}."
        ),
        (
            "- The assigned region differs from the group region "
            f"in **{template['template_region_mismatches']:,} responses**."
        ),
        (
            "- Pickup-implied minutes exceed daily screen minutes in "
            f"**{audit['n']:,} responses** using the two stored minute "
            f"fields. The gap exceeds an hour in "
            f"{audit['n_above_60_minutes']:,} responses. The separately "
            "stored difference is negative in "
            f"{audit['n_reported_negative_difference']:,} responses. "
            "Sign disagreements between the two definitions total "
            f"{audit['negative_sign_disagreements']}."
        ),
        (
            f"- The survey answers matrix has **{missing:,} missing cells** "
            "under the typed completeness rules."
        ),
        "",
        "## Relationships under different groupings",
        "",
        (
            "| Numeric pair | All profiles Pearson r | Within age r | "
            "Within region r | Within template r |"
        ),
        "| --- | ---: | ---: | ---: | ---: |",
    ]

    for row in findings["selected_pairs"]:
        conditional = row["conditional"]

        names = " × ".join(
            row["fields"]
        ).replace("_", " ")

        lines.append(
            f"| {names} | {fmt(row['pearson'])} | "
            f"{fmt(conditional['Age_Group']['within_r'])} | "
            f"{fmt(conditional['Region_ID']['within_r'])} | "
            f"{fmt(conditional['Usage_Template_ID']['within_r'])} |"
        )

    lines += [
        "",
        (
            "The count of numeric pairs with a direction reversal is "
            f"**{findings['within_template_direction_reversals']}**. "
            "The calculation compares the marginal coefficient with "
            "the coefficient after centering within templates. Both "
            "coefficients must have absolute value at least 0.05. "
            "A within-template coefficient can be undefined when a "
            "field is fixed by a template."
        ),
        "",
        (
            f"**{findings['standardized_mean_direction_reversals']} "
            f"of {findings['standardized_mean_comparisons']}** examined "
            "contrasts reverse direction under common-stratum weighting "
            "and meet the minimum effect rule. The report includes "
            "support coverage for each comparison."
        ),
        "",
        "### Largest changes after template centering",
        "",
        (
            "| Numeric pair | All profiles r | Within template r | "
            "Within minus marginal |"
        ),
        "| --- | ---: | ---: | ---: |",
    ]

    for row in findings["largest_changes_after_within_template_centering"]:
        conditional = row["conditional"]["Usage_Template_ID"]

        names = " × ".join(
            row["fields"]
        ).replace("_", " ")

        lines.append(
            f"| {names} | {fmt(row['pearson'])} | "
            f"{fmt(conditional['within_r'])} | "
            f"{fmt(conditional['change_from_all_rows'])} |"
        )

    for example in findings["standardized_reversal_examples"]:
        a, b = example["levels"]

        left = fmt(
            example["raw_difference_on_supported_strata"]
        )

        right = fmt(
            example["standardized_difference_left_minus_right"]
        )

        measure = example["measure"].replace(
            "_", " "
        ).lower()

        stratified_by = example["stratified_by"].replace(
            "_", " "
        ).lower()

        lines += [
            "",
            (
                f"For {measure}, the difference between {a} and {b} "
                f"shifts from {left} to {right} when both groups use "
                f"the same {stratified_by} weights."
            ),
        ]

    lines += [
        "",
        "## Model reconstruction",
        "",
        (
            "Ridge regression using documented numeric inputs "
            "reconstructs the survey sleep score with skill "
            f"**{fmt(model['template_holdout']['skill_vs_training_mean'])}** "
            "against a training-mean baseline in whole-template holdout. "
            "The relationship is consistent with the workbook's "
            "documented construction. The JSON includes the comparison "
            "without documented numeric inputs, as well as grouped and "
            "row-level holdout results."
        ),
        "",
        "## Which extremes occur together",
        "",
        (
            "A tail lift compares an observed high/low combination "
            "with the count expected under independence. The ranking "
            "requires an expected count of at least 25 and excludes "
            "direct and indirect construction links. The measures can "
            "still share model inputs or templates."
        ),
        "",
        (
            "| Numeric pair | Tail combination | Observed | "
            "Independence expected | Lift |"
        ),
        "| --- | --- | ---: | ---: | ---: |",
    ]

    for row in findings["largest_tail_lifts"]:
        names = " × ".join(
            row["fields"]
        ).replace("_", " ")

        lines.append(
            f"| {names} | {row['x_tail']} × {row['y_tail']} | "
            f"{row['joint_n']} | "
            f"{row['independence_expected_n']:.1f} | "
            f"{row['joint_lift']:.2f}× |"
        )

    design = report["joint_adjustments"]["designs"][0]

    lines += [
        "",
        "# Pairwise relationships after removing region and template effects together",
        "",
        (
            f"The joint adjustment uses **{design['complete_cases']}** "
            "complete cases."
        ),
        "| Numeric pair | Marginal r | Region r | Template r | Region and template r |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]

    for row in design["pairs"][:6]:
        names = " × ".join(row["fields"]).replace("_", " ")
        lines.append(
            f"| {names} | {fmt(row['marginal_r'])} | "
            f"{fmt(row['first_control_r'])} | "
            f"{fmt(row['second_control_r'])} | "
            f"{fmt(row['joint_control_r'])} |"
        )

    return "\n".join(lines) + "\n"