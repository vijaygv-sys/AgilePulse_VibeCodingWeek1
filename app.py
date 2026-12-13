"""AgilePulse Streamlit user interface."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from metrics import DataValidationError, apply_metric_filters, distribution, duration_trends, load_delivery_data, period_kpis, risk_insights, snapshot_metrics, sprint_metrics

st.set_page_config(page_title="AgilePulse – Delivery Intelligence Dashboard", page_icon="◈", layout="wide")
ROOT = Path(__file__).parent
TEAM_COLORS = {"Phoenix": "#177E89", "Titan": "#534B62", "Nova": "#F28F3B"}


def styles() -> None:
    st.markdown("""<style>
    .stApp { background: #F6F8FB; color: #132238; }
    [data-testid="stSidebar"] { background: #FFFFFF; border-right: 1px solid #E2E8F0; }
    .block-container { padding-top: 1.8rem; padding-bottom: 2.5rem; max-width: 1500px; }
    [data-testid="stMetric"] { background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 12px; padding: 1rem; }
    .dataset-note { color: #5D6B7E; font-size: .9rem; }.empty-state { background: #FFFFFF; border: 1px dashed #AAB8C7; border-radius: 16px; padding: 3.8rem 2rem; text-align: center; margin-top: 1.5rem; }
    .section-note { color: #607083; margin-top: -.5rem; margin-bottom: .7rem; }</style>""", unsafe_allow_html=True)


def fmt(value: float | int | None, suffix: str = "", digits: int = 1) -> str:
    if value is None or pd.isna(value):
        return "N/A"
    return f"{value:,.{digits}f}{suffix}" if isinstance(value, float) else f"{value:,}{suffix}"


def chart_layout(fig):
    fig.update_layout(paper_bgcolor="#FFFFFF", plot_bgcolor="#FFFFFF", margin=dict(l=12, r=12, t=52, b=12), legend_title_text="", hoverlabel=dict(bgcolor="#FFFFFF"))
    fig.update_xaxes(gridcolor="#E8EDF3"); fig.update_yaxes(gridcolor="#E8EDF3")
    return fig


def empty_state() -> None:
    st.title("AgilePulse – Delivery Intelligence Dashboard")
    st.caption("Reliable, interactive delivery insight for startup teams.")
    st.markdown("""<div class="empty-state"><h2>Upload delivery data to begin</h2><p>This local dashboard validates your CSV before calculating predictability, flow, quality, and delivery risks.</p></div>""", unsafe_allow_html=True)
    st.info("Upload a CSV matching the AgilePulse data contract. The bundled synthetic dataset is available below for regression testing.")
    sample = ROOT / "agile_delivery_data.csv"
    if sample.exists():
        st.download_button("Download example CSV", sample.read_bytes(), "agile_delivery_data.csv", "text/csv")


def sidebar_filters(data: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    st.sidebar.header("Data and filters")
    if st.sidebar.button("Reset filters", width="stretch"):
        for key in ["team", "sprint", "issue_type", "priority", "epic", "status", "date_range"]: st.session_state.pop(key, None)
        st.rerun()
    options = {"team": sorted(data.team.unique()), "sprint": data.sort_values("sprint_start_date").sprint.drop_duplicates().tolist(), "issue_type": sorted(data.issue_type.unique()), "priority": sorted(data.priority.unique()), "epic": sorted(data.epic.unique()), "status": sorted(data.status.unique())}
    selected = {
        "team": st.sidebar.multiselect("Team", options["team"], default=options["team"], key="team"),
        "sprint": st.sidebar.multiselect("Sprint", options["sprint"], default=options["sprint"], key="sprint"),
        "issue_type": st.sidebar.multiselect("Work item type", options["issue_type"], default=options["issue_type"], key="issue_type"),
        "priority": st.sidebar.multiselect("Priority", options["priority"], default=options["priority"], key="priority"),
        "epic": st.sidebar.multiselect("Epic", options["epic"], default=options["epic"], key="epic"),
    }
    selected["date_range"] = st.sidebar.date_input("Sprint end-date range", value=(data.sprint_end_date.min().date(), data.sprint_end_date.max().date()), min_value=data.sprint_end_date.min().date(), max_value=data.sprint_end_date.max().date(), key="date_range", help="Includes rows whose sprint end date is within this range.")
    statuses = st.sidebar.multiselect("Status (detail and snapshot only)", options["status"], default=options["status"], key="status")
    if not isinstance(selected["date_range"], tuple) or len(selected["date_range"]) != 2: selected["date_range"] = (data.sprint_end_date.min().date(), data.sprint_end_date.max().date())
    return apply_metric_filters(data, selected), statuses


def kpi_overview(data: pd.DataFrame, teams: list[str]) -> None:
    kpis = period_kpis(data); completed_points = data.loc[data.is_delivered, "story_points"].sum(); one_team = len(teams) == 1
    cards = st.columns(6)
    cards[0].metric("Predictability", fmt(kpis["predictability"], "%"), help="Completed committed story points ÷ committed story points. Weighted across the selection.")
    cards[1].metric("Velocity", fmt(completed_points, " pts", 0) if one_team else "By team", help="Completed story points. Points are team-specific estimates and not a cross-team performance KPI.")
    cards[2].metric("Throughput", fmt(kpis["throughput"], " items", 0), help="Distinct issues delivered once in the selected period.")
    cards[3].metric("Avg. cycle time", fmt(kpis["average_cycle_time"], " days"), help=f"Unique completed issues; {kpis['cycle_sample']} valid duration record(s).")
    cards[4].metric("Avg. lead time", fmt(kpis["average_lead_time"], " days"), help=f"Unique completed issues; {kpis['lead_sample']} valid duration record(s).")
    cards[5].metric("Snapshot WIP", fmt(kpis["wip"], " items", 0), help="Distinct started, unfinished In Progress or In Review issues at the latest selected snapshot per team.")
    if not one_team: st.caption("Velocity is shown by team below; story points are not used to rank teams.")


def predictability_section(data: pd.DataFrame) -> pd.DataFrame:
    st.header("Delivery predictability"); st.markdown("<div class='section-note'>Sprint participation metrics. Completion requires a valid completion date inside the sprint.</div>", unsafe_allow_html=True)
    summary = sprint_metrics(data); left, right = st.columns(2)
    with left:
        fig = px.bar(summary, x="sprint", y="velocity", color="team", barmode="group", color_discrete_map=TEAM_COLORS, labels={"velocity": "Completed story points", "sprint": "Sprint"}, title="Sprint velocity by team")
        st.plotly_chart(chart_layout(fig), width="stretch")
    with right:
        fig = px.line(summary, x="sprint", y="predictability", color="team", markers=True, color_discrete_map=TEAM_COLORS, labels={"predictability": "Predictability (%)", "sprint": "Sprint"}, title="Commitment predictability")
        fig.add_hline(y=100, line_dash="dot", line_color="#75869A", annotation_text="100%"); st.plotly_chart(chart_layout(fig), width="stretch")
    left, right = st.columns(2)
    with left:
        fig = px.bar(summary, x="sprint", y="spillover_rate", color="team", barmode="group", color_discrete_map=TEAM_COLORS, labels={"spillover_rate": "Unfinished committed work (%)", "sprint": "Sprint"}, title="Unfinished committed work")
        st.plotly_chart(chart_layout(fig), width="stretch")
    with right:
        scope = summary.melt(id_vars=["team", "sprint"], value_vars=["scope_added", "noncommitted_work"], var_name="measure", value_name="items")
        scope["measure"] = scope["measure"].map({"scope_added": "Added after sprint start", "noncommitted_work": "Noncommitted work"})
        fig = px.bar(scope, x="sprint", y="items", color="measure", facet_col="team", barmode="stack", labels={"items": "Participation rows", "sprint": "Sprint"}, title="Scope change and noncommitted work")
        st.plotly_chart(chart_layout(fig), width="stretch")
    return summary


def flow_section(data: pd.DataFrame, statuses: list[str]) -> None:
    st.header("Flow"); st.markdown("<div class='section-note'>Throughput and durations use each completed issue once. Snapshot WIP uses the latest selected snapshot per team.</div>", unsafe_allow_html=True)
    summary = sprint_metrics(data); durations = duration_trends(data); left, right = st.columns(2)
    with left:
        fig = px.line(summary, x="sprint", y="throughput", color="team", markers=True, color_discrete_map=TEAM_COLORS, labels={"throughput": "Distinct delivered issues", "sprint": "Sprint"}, title="Throughput")
        st.plotly_chart(chart_layout(fig), width="stretch")
    with right:
        values = durations.melt(id_vars=["team", "sprint"], value_vars=["average_cycle_time", "average_lead_time"], var_name="measure", value_name="days")
        values["measure"] = values["measure"].map({"average_cycle_time": "Average cycle time", "average_lead_time": "Average lead time"})
        fig = px.line(values, x="sprint", y="days", color="measure", facet_col="team", markers=True, labels={"days": "Calendar days", "sprint": "Sprint"}, title="Completed-item durations")
        st.plotly_chart(chart_layout(fig), width="stretch")
    _, aging = snapshot_metrics(data, statuses); st.subheader("Work-item aging")
    if aging.empty: st.info("No started, unfinished In Progress or In Review items match the snapshot status filter.")
    else:
        st.caption("Calendar days from start to the latest selected team snapshot. Values over 14 days are investigation signals, not a universal threshold.")
        columns = ["issue_id", "summary", "team", "sprint", "status", "started_date", "snapshot_date", "aging_days", "dependency", "blocked"]
        st.dataframe(aging[columns], width="stretch", hide_index=True, column_config={"aging_days": st.column_config.NumberColumn("Aging (days)", format="%.1f")})


def quality_section(data: pd.DataFrame, statuses: list[str]) -> None:
    st.header("Quality and work allocation"); kpis = period_kpis(data)
    st.metric("Defect ratio", fmt(kpis["defect_ratio"], "%"), help="Distinct completed Bug issues ÷ distinct completed issues. This is not escaped-defect rate or defect density.")
    snapshot, _ = snapshot_metrics(data, statuses); severity = distribution(data[data.issue_type.eq("Bug")], "defect_severity"); work_types = distribution(data, "issue_type"); status = snapshot.groupby("status")["issue_id"].nunique().reset_index(name="issues")
    left, middle, right = st.columns(3)
    with left: st.plotly_chart(chart_layout(px.bar(severity, x="defect_severity", y="issues", title="All selected bug issues by severity", labels={"issues": "Distinct issues", "defect_severity": "Severity"}, color_discrete_sequence=["#CC4B37"])), width="stretch")
    with middle: st.plotly_chart(chart_layout(px.pie(work_types, names="issue_type", values="issues", title="Work types at latest snapshot", hole=.45)), width="stretch")
    with right: st.plotly_chart(chart_layout(px.pie(status, names="status", values="issues", title="Status at latest selected snapshot", hole=.45)), width="stretch")
    st.caption("Work type and status use one latest selected record per issue; the status filter intentionally applies here and to detail views, not sprint-health calculations.")


def risks_section(data: pd.DataFrame, summary: pd.DataFrame) -> None:
    st.header("Delivery risks and signals"); kpis = period_kpis(data); a, b, c = st.columns(3)
    a.metric("Blocked items", fmt(kpis["blocked_items"], " distinct", 0), help="Distinct issues flagged blocked in any selected sprint participation row.")
    b.metric("Blocked duration", fmt(kpis["blocked_days"], " days"), help="Total blocked_days across participation rows; assumes incremental, not cumulative, source duration.")
    average = None if not kpis["blocked_participations"] else kpis["blocked_days"] / kpis["blocked_participations"]
    c.metric("Avg. blocked duration", fmt(average, " days"), help="Blocked duration ÷ blocked participation rows.")
    left, right = st.columns(2)
    with left:
        block = data[data.is_blocked].groupby(["team", "sprint", "sprint_start_date"], as_index=False).agg(blocked_days=("blocked_days", "sum")).sort_values("sprint_start_date")
        fig = px.bar(block, x="sprint", y="blocked_days", color="team", barmode="group", color_discrete_map=TEAM_COLORS, title="Blocked duration by sprint", labels={"blocked_days": "Blocked days", "sprint": "Sprint"})
        st.plotly_chart(chart_layout(fig), width="stretch")
    with right:
        deps = distribution(data, "dependency"); fig = px.bar(deps, x="dependency", y="issues", title="Dependencies at latest snapshot", labels={"issues": "Distinct issues", "dependency": "Dependency"}, color_discrete_sequence=["#534B62"])
        st.plotly_chart(chart_layout(fig), width="stretch")
    st.subheader("Rule-based investigation signals")
    insights = risk_insights(data, summary)
    if insights:
        for insight in insights: st.warning(insight)
    else: st.info("No configured trend signals are present in this selection. This does not prove delivery risk is absent.")


def detail_section(data: pd.DataFrame, statuses: list[str]) -> None:
    st.header("Work-item detail"); detail = data[data.status.isin(statuses)].copy(); search = st.text_input("Search issue ID or summary")
    if search:
        term = search.casefold(); detail = detail[detail.issue_id.str.casefold().str.contains(term, na=False) | detail.summary.str.casefold().str.contains(term, na=False)]
    st.caption(f"{len(detail):,} sprint participation row(s) shown. Status filtering applies here only and does not alter sprint metric denominators.")
    columns = ["issue_id", "summary", "team", "epic", "issue_type", "priority", "sprint", "story_points", "status", "committed_at_start", "completed_in_sprint", "blocked", "blocked_days", "spillover", "dependency", "started_date", "completed_date"]
    detail = detail.sort_values(["sprint_start_date", "team", "issue_id"])
    st.dataframe(detail[columns], width="stretch", hide_index=True)
    st.download_button("Download current detail view", detail.to_csv(index=False).encode("utf-8"), "agilepulse_filtered_detail.csv", "text/csv")


def dashboard(data: pd.DataFrame, source_name: str, warnings: list[str]) -> None:
    selected, statuses = sidebar_filters(data)
    if selected.empty:
        st.title("AgilePulse – Delivery Intelligence Dashboard"); st.warning("No participation rows match the selected filters. Reset or broaden the filters."); return
    st.title("AgilePulse – Delivery Intelligence Dashboard")
    snapshots = selected.snapshot_date.dt.strftime("%d %b %Y").unique()
    st.markdown(f"<div class='dataset-note'>Source: <b>{source_name}</b> · Selected sprint end dates: <b>{selected.sprint_end_date.min():%d %b %Y}–{selected.sprint_end_date.max():%d %b %Y}</b> · Snapshot date(s): <b>{', '.join(snapshots)}</b></div>", unsafe_allow_html=True)
    for warning in warnings: st.warning(warning)
    kpi_overview(selected, sorted(selected.team.unique())); summary = predictability_section(selected); flow_section(selected, statuses); quality_section(selected, statuses); risks_section(selected, summary); detail_section(selected, statuses)


def main() -> None:
    styles(); uploaded = st.sidebar.file_uploader("Upload Agile delivery CSV", type="csv", help="Data remains in this local Streamlit session.")
    if uploaded is None: empty_state(); return
    try: data, warnings = load_delivery_data(uploaded.getvalue())
    except DataValidationError as error:
        st.title("AgilePulse – Delivery Intelligence Dashboard"); st.error(f"Upload rejected: {error}"); st.info("Correct the file and upload it again. AgilePulse does not invent or silently repair invalid source values."); return
    dashboard(data, uploaded.name, warnings)


if __name__ == "__main__": main()
