"""Validation and delivery metric calculations for AgilePulse.

This module deliberately contains no Streamlit calls so the business rules can be
tested independently from the dashboard.
"""

from __future__ import annotations

from io import BytesIO

import pandas as pd


REQUIRED_COLUMNS = {
    "issue_id", "summary", "team", "epic", "issue_type", "priority", "sprint",
    "sprint_start_date", "sprint_end_date", "assignee", "story_points", "status",
    "created_date", "started_date", "completed_date", "added_to_sprint_date",
    "committed_at_start", "completed_in_sprint", "blocked", "blocked_days",
    "spillover", "dependency", "defect_severity", "snapshot_date",
}
REQUIRED_DATE_COLUMNS = [
    "sprint_start_date", "sprint_end_date", "created_date", "added_to_sprint_date", "snapshot_date",
]
OPTIONAL_DATE_COLUMNS = ["started_date", "completed_date"]
FLAG_COLUMNS = ["committed_at_start", "completed_in_sprint", "blocked", "spillover"]
DATE_COLUMNS = REQUIRED_DATE_COLUMNS + OPTIONAL_DATE_COLUMNS
WIP_STATUSES = {"In Progress", "In Review"}


class DataValidationError(ValueError):
    """A CSV cannot be used safely for the defined delivery metrics."""


def _parse_dates(frame: pd.DataFrame, column: str, required: bool, errors: list[str]) -> None:
    source = frame[column]
    parsed = pd.to_datetime(source, errors="coerce", format="mixed")
    invalid = source.notna() & source.astype(str).str.strip().ne("") & parsed.isna()
    if invalid.any():
        errors.append(f"{column} contains {invalid.sum()} unreadable date value(s).")
    if required and parsed.isna().any():
        errors.append(f"{column} is required and has {parsed.isna().sum()} blank or invalid value(s).")
    frame[column] = parsed


def load_delivery_data(file_bytes: bytes) -> tuple[pd.DataFrame, list[str]]:
    """Load and validate the AgilePulse data contract.

    Returns a prepared participation-row frame and non-fatal data quality warnings.
    Fatal schema/type/consistency problems raise ``DataValidationError``.
    """
    try:
        data = pd.read_csv(BytesIO(file_bytes))
    except (pd.errors.ParserError, UnicodeDecodeError) as error:
        raise DataValidationError(f"The file is not a readable UTF-8 CSV: {error}") from error

    data.columns = data.columns.str.strip().str.lower().str.replace(" ", "_", regex=False)
    missing = sorted(REQUIRED_COLUMNS - set(data.columns))
    if missing:
        raise DataValidationError("Missing required column(s): " + ", ".join(missing))

    errors: list[str] = []
    warnings: list[str] = []
    for column in FLAG_COLUMNS:
        data[column] = data[column].astype(str).str.strip().str.title()
        invalid = ~data[column].isin(["Yes", "No"])
        if invalid.any():
            errors.append(f"{column} must contain only Yes or No ({invalid.sum()} invalid value(s)).")
    data["story_points"] = pd.to_numeric(data["story_points"], errors="coerce")
    data["blocked_days"] = pd.to_numeric(data["blocked_days"], errors="coerce")
    if data["story_points"].isna().any() or data["blocked_days"].isna().any():
        errors.append("story_points and blocked_days must be numeric for every record.")
    if (data["story_points"] < 0).any() or (data["blocked_days"] < 0).any():
        errors.append("story_points and blocked_days must be nonnegative.")
    for column in REQUIRED_DATE_COLUMNS:
        _parse_dates(data, column, required=True, errors=errors)
    for column in OPTIONAL_DATE_COLUMNS:
        _parse_dates(data, column, required=False, errors=errors)

    duplicate_keys = data.duplicated(["issue_id", "sprint"], keep=False)
    if duplicate_keys.any():
        errors.append(f"Duplicate issue_id + sprint keys found ({duplicate_keys.sum()} rows).")
    if (data["sprint_end_date"] < data["sprint_start_date"]).any():
        errors.append("At least one sprint ends before it starts.")
    if (data["added_to_sprint_date"] > data["sprint_end_date"]).any():
        errors.append("At least one item was added after its sprint ended.")
    if errors:
        raise DataValidationError(" ".join(errors))

    data["is_committed"] = data["committed_at_start"].eq("Yes")
    data["is_completed_flag"] = data["completed_in_sprint"].eq("Yes")
    data["is_blocked"] = data["blocked"].eq("Yes")
    data["is_spillover"] = data["spillover"].eq("Yes")
    data["completion_in_sprint"] = (
        data["completed_date"].notna()
        & data["completed_date"].between(data["sprint_start_date"], data["sprint_end_date"])
    )
    data["is_delivered"] = data["is_completed_flag"] & data["completion_in_sprint"]
    data["cycle_time_days"] = (data["completed_date"] - data["started_date"]).dt.total_seconds() / 86400
    data["lead_time_days"] = (data["completed_date"] - data["created_date"]).dt.total_seconds() / 86400

    outside = data["is_completed_flag"] & ~data["completion_in_sprint"]
    if outside.any():
        warnings.append(f"{outside.sum()} completed-in-sprint row(s) have a missing or out-of-sprint completion date and are excluded from delivered metrics.")
    contradictory = data["is_completed_flag"] & data["status"].ne("Done")
    if contradictory.any():
        warnings.append(f"{contradictory.sum()} row(s) are flagged complete but do not have status Done; completed flag governs sprint metrics.")
    chronology = (data["cycle_time_days"] < 0) | (data["lead_time_days"] < 0)
    if chronology.any():
        warnings.append(f"{chronology.sum()} row(s) have invalid work chronology and are excluded from duration metrics.")
        data.loc[chronology, ["cycle_time_days", "lead_time_days"]] = pd.NA
    multiple_completion = data.loc[data["completed_date"].notna()].duplicated("issue_id", keep=False)
    if multiple_completion.any():
        warnings.append("Some issues have completion records in multiple sprints; period duration metrics use the latest selected completion per issue.")
    return data, warnings


def apply_metric_filters(data: pd.DataFrame, filters: dict[str, object]) -> pd.DataFrame:
    """Apply filters shared by all delivery metric sections except status."""
    selected = data.copy()
    for column in ["team", "sprint", "issue_type", "priority", "epic"]:
        values = filters.get(column)
        if values:
            selected = selected[selected[column].isin(values)]
    start, end = filters["date_range"]
    return selected[selected["sprint_end_date"].dt.date.between(start, end)].copy()


def latest_completed(data: pd.DataFrame) -> pd.DataFrame:
    """One delivered completion per issue, taking its latest selected completion."""
    return (
        data[data["is_delivered"] & data["completed_date"].notna()]
        .sort_values("completed_date")
        .drop_duplicates("issue_id", keep="last")
        .copy()
    )


def latest_snapshot(data: pd.DataFrame) -> pd.DataFrame:
    """Latest selected snapshot per team and issue; no historical WIP summing."""
    return (
        data.sort_values("snapshot_date")
        .drop_duplicates(["team", "issue_id"], keep="last")
        .copy()
    )


def _ratio(numerator: float, denominator: float) -> float | None:
    return None if denominator == 0 else 100 * numerator / denominator


def sprint_metrics(data: pd.DataFrame) -> pd.DataFrame:
    """Participation-row sprint metrics, sorted chronologically and team specific."""
    rows: list[dict[str, object]] = []
    grouped = data.groupby(["team", "sprint", "sprint_start_date", "sprint_end_date"], dropna=False)
    for (team, sprint, start, end), group in grouped:
        committed = group[group["is_committed"]]
        delivered = group[group["is_delivered"]]
        committed_delivered = group[group["is_committed"] & group["is_delivered"]]
        scope_added = group[group["added_to_sprint_date"] > group["sprint_start_date"]]
        rows.append({
            "team": team, "sprint": sprint, "sprint_start_date": start, "sprint_end_date": end,
            "velocity": delivered["story_points"].sum(),
            "predictability": _ratio(committed_delivered["story_points"].sum(), committed["story_points"].sum()),
            "spillover_rate": _ratio((~committed["is_delivered"]).sum(), len(committed)),
            "throughput": delivered["issue_id"].nunique(),
            "scope_added": len(scope_added),
            "scope_change_rate": _ratio(len(scope_added), len(group)),
            "noncommitted_work": (~group["is_committed"]).sum(),
        })
    return pd.DataFrame(rows).sort_values(["sprint_start_date", "team"]).reset_index(drop=True)


def duration_trends(data: pd.DataFrame) -> pd.DataFrame:
    """One unique completed issue for period durations, grouped by its completion sprint."""
    completed = latest_completed(data)
    return (
        completed.groupby(["team", "sprint", "sprint_start_date"], as_index=False)
        .agg(
            average_cycle_time=("cycle_time_days", "mean"),
            cycle_sample=("cycle_time_days", "count"),
            average_lead_time=("lead_time_days", "mean"),
            lead_sample=("lead_time_days", "count"),
        )
        .sort_values(["sprint_start_date", "team"])
    )


def period_kpis(data: pd.DataFrame) -> dict[str, float | int | None]:
    """Period-wide KPIs with the aggregation semantics specified in requirements."""
    committed = data[data["is_committed"]]
    committed_delivered = data[data["is_committed"] & data["is_delivered"]]
    completed = latest_completed(data)
    snapshot = latest_snapshot(data)
    wip = snapshot[
        snapshot["status"].isin(WIP_STATUSES)
        & snapshot["started_date"].notna()
        & (snapshot["started_date"] <= snapshot["snapshot_date"])
        & snapshot["completed_date"].isna()
    ]
    return {
        "predictability": _ratio(committed_delivered["story_points"].sum(), committed["story_points"].sum()),
        "throughput": completed["issue_id"].nunique(),
        "average_cycle_time": completed["cycle_time_days"].mean(),
        "cycle_sample": completed["cycle_time_days"].count(),
        "average_lead_time": completed["lead_time_days"].mean(),
        "lead_sample": completed["lead_time_days"].count(),
        "wip": wip["issue_id"].nunique(),
        "defect_ratio": _ratio(completed.loc[completed["issue_type"].eq("Bug"), "issue_id"].nunique(), completed["issue_id"].nunique()),
        "blocked_items": data.loc[data["is_blocked"], "issue_id"].nunique(),
        "blocked_days": data.loc[data["is_blocked"], "blocked_days"].sum(),
        "blocked_participations": int(data["is_blocked"].sum()),
    }


def snapshot_metrics(data: pd.DataFrame, statuses: list[str] | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return a status-filtered snapshot and its WIP aging table."""
    snapshot = latest_snapshot(data)
    if statuses:
        snapshot = snapshot[snapshot["status"].isin(statuses)].copy()
    wip = snapshot[
        snapshot["status"].isin(WIP_STATUSES)
        & snapshot["started_date"].notna()
        & (snapshot["started_date"] <= snapshot["snapshot_date"])
        & snapshot["completed_date"].isna()
    ].copy()
    wip["aging_days"] = (wip["snapshot_date"] - wip["started_date"]).dt.total_seconds() / 86400
    return snapshot, wip.sort_values("aging_days", ascending=False)


def distribution(data: pd.DataFrame, column: str, completed_only: bool = False) -> pd.DataFrame:
    """Distinct issue distribution using latest selected record for category assignment."""
    source = latest_completed(data) if completed_only else latest_snapshot(data)
    return source.groupby(column, dropna=False)["issue_id"].nunique().reset_index(name="issues").sort_values("issues", ascending=False)


def risk_insights(data: pd.DataFrame, sprint_data: pd.DataFrame) -> list[str]:
    """Concise rule-based signals. These are investigation prompts, not conclusions."""
    insights: list[str] = []
    for team, group in sprint_data.sort_values("sprint_start_date").groupby("team"):
        if len(group) >= 3:
            tail = group.tail(3)
            values = tail["predictability"].dropna().tolist()
            if len(values) == 3 and values[0] > values[1] > values[2]:
                insights.append(f"{team}: predictability declined across {', '.join(tail['sprint'])} ({values[0]:.1f}% to {values[-1]:.1f}%). Review commitment, capacity, and scope changes.")
            if (tail["scope_change_rate"].fillna(0) > 20).any():
                high = tail.loc[tail["scope_change_rate"] > 20].iloc[-1]
                insights.append(f"{team}, {high['sprint']}: {high['scope_change_rate']:.1f}% of participation rows were added after sprint start. Investigate interruptions and demand intake.")
    _, aging = snapshot_metrics(data)
    old = aging[aging["aging_days"] > 14]
    if not old.empty:
        insights.append(f"{old['issue_id'].nunique()} WIP item(s) exceed 14 calendar days of age (oldest: {old['aging_days'].max():.0f} days). Review blockers and dependencies.")
    blocked_by_sprint = data.groupby(["team", "sprint", "sprint_start_date"], as_index=False)["blocked_days"].sum().sort_values("sprint_start_date")
    for team, group in blocked_by_sprint.groupby("team"):
        if len(group) >= 3 and group.tail(3)["blocked_days"].is_monotonic_increasing and group.tail(3)["blocked_days"].nunique() > 1:
            insights.append(f"{team}: blocked days increased across the latest three selected sprints. Investigate recurring impediments.")
    return insights
