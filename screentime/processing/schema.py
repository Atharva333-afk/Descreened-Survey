"""Analytical fields and their documented relationships."""

METRICS = (
    "Daily_Screen_Hours",
    "Daily_Pickups",
    "Avg_Session_Duration_Minutes",
    "Sessions_Per_Hour",
    "Digital_Wellbeing_Index",
    "Night_Use_Pct",
    "Offline_STEM_Interest_Score",
    "Screen_Reduction_Attempt_Index_Pct",
    "School_Screen_Use_Minutes",
    "AI_Assisted_School_Use_Minutes",
    "AI_Use_Sessions",
    "Sleep_Score",
    "Sleep_Duration_Hours",
    "Regional_Base_IAS",
    "Regional_ITU_GCI_Score",
    "Regional_DRSVI_Risk_Score",
    "Regional_VARE_Reach",
    "Template_DRSVI_Risk_Score",
    "Template_Base_IAS",
    "Template_ITU_GCI_Score",
    "Daily_Screen_Minutes",
    "Pickup_Implied_Minutes",
    "Minutes_Difference",
)

DIMENSIONS = (
    "Age_Group",
    "Gender",
    "Continent",
    "Country",
    "Socioeconomic_Tier",
    "Environment",
    "Primary_Platform",
    "Peak_Usage_Time",
    "Screen_Time_Tier",
    "Pickup_Frequency_Band",
    "Session_Length_Band",
    "Behavior_Profile",
    "School_Use_Band",
    "AI_Use_Band",
    "Sleep_Band",
    "Core_Youth_13_21",
    "Regional_Risk_Band",
    "Regional_Access_Band",
    "Usage_Template_Status",
    "Template_Risk_Band",
    "Template_Access_Band",
    "HDI_Class",
)

CORE = (
    "Daily_Screen_Hours",
    "Daily_Pickups",
    "Avg_Session_Duration_Minutes",
    "Digital_Wellbeing_Index",
    "Night_Use_Pct",
    "School_Screen_Use_Minutes",
    "AI_Assisted_School_Use_Minutes",
    "Sleep_Score",
)

ANCHORS = (
    "Region_ID",
    "Usage_Template_ID",
    "Age_Group",
)

CONDITIONS = (
    "Age_Group",
    "Primary_Platform",
    "Region_ID",
    "Usage_Template_ID",
)

KEY_FIELDS = (
    "_ID",
    "Record_Type",
    "Generation_Method",
    "Region_ID",
    "Subregion",
    "Usage_Template_ID",
    "Usage_Template_Region_ID",
    "Usage_Template_Age_Group",
)

# These relationships describe fields in the supplied data dictionary.
# They do not establish cause and effect.
PARENTS = {
    "Age_Group": ("Core_Youth_13_21",),

    "Daily_Screen_Minutes": ("Daily_Screen_Hours",),

    "Pickup_Implied_Minutes": (
        "Daily_Pickups",
        "Avg_Session_Duration_Minutes",
    ),

    "Minutes_Difference": (
        "Daily_Screen_Minutes",
        "Pickup_Implied_Minutes",
    ),

    "Sessions_Per_Hour": (
        "Daily_Pickups",
        "Daily_Screen_Hours",
    ),

    "Screen_Time_Tier": ("Daily_Screen_Hours",),

    "Pickup_Frequency_Band": ("Daily_Pickups",),

    "Session_Length_Band": (
        "Avg_Session_Duration_Minutes",
    ),

    "Behavior_Profile": (
        "Pickup_Frequency_Band",
        "Session_Length_Band",
    ),

    "Regional_Risk_Band": (
        "Regional_DRSVI_Risk_Score",
    ),

    "Regional_Access_Band": ("Regional_Base_IAS",),

    "School_Use_Band": ("School_Screen_Use_Minutes",),

    "AI_Assisted_School_Use_Minutes": (
        "School_Screen_Use_Minutes",
    ),

    "AI_Use_Band": (
        "AI_Assisted_School_Use_Minutes",
    ),

    "AI_Use_Sessions": (
        "AI_Assisted_School_Use_Minutes",
    ),

    "Sleep_Score": (
        "Daily_Screen_Hours",
        "Night_Use_Pct",
        "Digital_Wellbeing_Index",
        "Peak_Usage_Time",
    ),

    "Sleep_Duration_Hours": (
        "Sleep_Score",
    ),

    "Sleep_Band": ("Sleep_Score",),
}

CONTEXT_FIELDS = {
    "Region_ID": (
        "Country",
        "Continent",
        "Subregion",
        "Regional_Base_IAS",
        "Regional_ITU_GCI_Score",
        "Regional_DRSVI_Risk_Score",
        "Regional_VARE_Reach",
        "Regional_Risk_Band",
        "Regional_Access_Band",
        "HDI_Class",
    ),

    "Usage_Template_ID": (
        "Usage_Template_Region_ID",
        "Usage_Template_Age_Group",
        "Usage_Template_Status",
        "Primary_Platform",
        "Peak_Usage_Time",
        "Screen_Time_Tier",
        "Pickup_Frequency_Band",
        "Session_Length_Band",
        "Template_DRSVI_Risk_Score",
        "Template_Base_IAS",
        "Template_ITU_GCI_Score",
        "Template_Risk_Band",
        "Template_Access_Band",
    ),
}


def ancestors(field):
    parents = PARENTS.get(field, ())

    return set(parents).union(
        *(ancestors(parent) for parent in parents)
    )


def lineage(left, right):
    if (
        right in PARENTS.get(left, ())
        or left in PARENTS.get(right, ())
    ):
        return "direct_construction_link"

    left_ancestors = ancestors(left)
    right_ancestors = ancestors(right)

    if left in right_ancestors or right in left_ancestors:
        return "indirect_construction_link"

    if left_ancestors.intersection(right_ancestors):
        return "shares_documented_input"

    if any(
        left in fields and right in fields
        for fields in CONTEXT_FIELDS.values()
    ):
        return "shared_context_assignment"

    return "no_documented_link"
