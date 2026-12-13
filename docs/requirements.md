# AgilePulse – Delivery Intelligence Dashboard

## Initial wireframe

![Hand-drawn high-level dashboard wireframe](assets/agilepulse-wireframe.png)

## 1. Purpose and scope
Build a functional, locally runnable dashboard for startup founders, engineering leads, Scrum Masters and delivery managers. Turn raw Agile delivery CSV data into reliable, interactive insights about predictability, flow, quality and delivery risks. Use AI-native, iterative development with Codex in VS Code. Publish the finished prototype to GitHub.

## 2. Technology and functional requirements
- Use Python, Pandas, Streamlit and Plotly (or equivalent interactive charting supported by Streamlit).
- Start with an empty dashboard and allow users to upload a CSV. The bundled `agile_delivery_data.csv` remains an example upload for regression testing.
- Validate schema, types and consistency before calculating metrics. Show understandable errors and warnings; never silently fabricate or repair values.
- Calculate all metrics dynamically from the selected dataset; do not hardcode KPI values or team narratives.
- Provide interactive charts, KPI cards, filters, a detailed work-item table and rule-based delivery insights.
- Keep the application lightweight, maintainable and runnable without a database, API key or paid cloud service.

## 3. Input dataset
The bundled synthetic fintech dataset contains 423 sprint-participation records, 336 distinct work items, three squads (Phoenix, Titan, Nova), six two-week sprints from 7 September to 29 November 2026, and 24 columns. These counts describe the sample, not constraints on future uploads.

Each row represents one issue's participation in one sprint. The composite key is `issue_id` + `sprint`. Repeated issue IDs across sprints represent carryover, not duplicate work items. Status and flags refer to the sprint snapshot.

| Column | Meaning / expected values |
|---|---|
| issue_id | Work-item identifier |
| summary | Work-item description |
| team | Squad name |
| epic | Product initiative |
| issue_type | Story, Bug, Task, Spike, Tech Debt |
| priority | Critical, High, Medium, Low |
| sprint | Sprint identifier |
| sprint_start_date | Sprint start, YYYY-MM-DD |
| sprint_end_date | Sprint end, YYYY-MM-DD |
| assignee | Synthetic assignee |
| story_points | Nonnegative numeric estimate for the sprint |
| status | To Do, In Progress, In Review, Done |
| created_date | Original creation date |
| started_date | Work start date; may be blank |
| completed_date | Completion date; may be blank |
| added_to_sprint_date | Date added to the sprint |
| committed_at_start | Yes/No: part of initial commitment |
| completed_in_sprint | Yes/No: completed during this sprint |
| blocked | Yes/No: experienced blocking during sprint |
| blocked_days | Nonnegative blocked duration in days |
| spillover | Yes/No: carried forward from this sprint |
| dependency | Dependency category; None means no dependency |
| defect_severity | Minor, Major, Critical; N/A for non-bugs |
| snapshot_date | Reference date for sprint-end status and aging |

### Validation and aggregation rules
- Require the listed columns; allow extra columns. Parse dates and numeric values explicitly; normalize whitespace and Yes/No values. Preserve literal N/A and None categories where appropriate.
- Reject duplicate composite keys, invalid required dates, negative estimates/durations and invalid flag values. Flag inconsistent chronology, completion outside sprint dates, contradictory completion/status flags and multiple completion records for the same issue. Explain affected metrics and exclude invalid records from those calculations or reject the upload with actionable errors.
- Use calendar days for date differences. Blank start/completion dates are valid for unfinished work; exclude missing dates from duration averages and report sample counts.
- For sprint metrics, use participation rows within the relevant team and sprint. For period throughput and completed-item duration metrics, count each completed issue once.
- For snapshot metrics across several sprints, use the latest selected snapshot per team, with one row per issue; do not sum historical WIP or status counts. Label the snapshot date(s). For historical charts, calculate each snapshot separately.
- For period work-type/dependency/blocked-item counts, use distinct issues (latest selected record for category assignment; any selected blocked flag for blocked incidence). Clearly label participation-based counts if shown instead.
- Use weighted ratios (sum numerators / sum denominators), not averages of percentages. Show N/A for zero denominators or unavailable measures, not zero or infinity. Round only for display.
- Sort sprints chronologically by start date. Never compare team velocity as a productivity ranking; points are team-specific estimates.

## 4. Metric requirements and calculations
Notation: C = rows with `committed_at_start = Yes`; D = rows with `completed_in_sprint = Yes` and a valid completion within sprint dates; SP = story_points. All sprint calculations are for the selected team/sprint unless explicitly labeled otherwise.

| ID | Metric | Calculation | Recommended visualization | Priority |
|---|---|---|---|---|
| M01 | Sprint velocity | Sum SP for D, including completed unplanned work | Sprint bar chart by team | Must |
| M02 | Sprint predictability (%) | 100 × sum SP for C ∩ D / sum SP for C | KPI and trend line | Must |
| M03 | Spillover rate (%) | 100 × count of C not in D / count of C; label as unfinished committed work | Sprint bar chart | Must |
| M04 | Scope change / unplanned work | Count rows added after sprint_start_date; optionally show 100 × count / total sprint rows. Also show noncommitted work separately if it differs | Stacked bar or trend | Should |
| M05 | Throughput | Count distinct issue_id in D | Trend line | Must |
| M06 | Average cycle time (days) | Mean of completed_date − started_date for unique completed issues with valid dates | KPI and trend line | Must |
| M07 | Average lead time (days) | Mean of completed_date − created_date for unique completed issues with valid dates | KPI and trend line | Must |
| M08 | Work in progress (WIP) | Count distinct started, unfinished issues at snapshot (In Progress or In Review; valid started_date ≤ snapshot_date) | KPI | Should |
| M09 | Work-item aging (days) | snapshot_date − started_date for each WIP issue | Aging table, descending | Should |
| M10 | Defect ratio (%) | 100 × distinct completed Bug issues / distinct completed issues | KPI or trend line | Must |
| M11 | Defect severity distribution | Count distinct Bug issues grouped by defect_severity; label whether all selected or completed bugs | Bar chart | Should |
| M12 | Blocked items | Count distinct issues with blocked = Yes during selected sprint(s); not necessarily currently blocked | Risk KPI and table | Should |
| M13 | Blocked duration (days) | Sum blocked_days across selected participation rows; average per blocked participation = sum / count of blocked rows | Bar chart / KPI | Should |
| M14 | Dependency distribution | Count distinct issues grouped by dependency, including None or explicitly excluding it with label | Bar chart | Should |
| M15 | Work-type distribution | Count distinct issues grouped by issue_type; for sprint trends count participation per sprint | Stacked bar / donut | Should |
| M16 | Status distribution | Count distinct issues by status at selected snapshot; percentage = status count / snapshot issue count × 100 | Donut chart | Must |

Additional interpretation:
- Show `spillover = Yes` counts separately if useful; the M03 formula measures unfinished commitment, not necessarily confirmed carryover.
- Scope change is gross additions only; removed scope cannot be inferred from this dataset.
- Defect ratio measures the share of completed work classified as bugs, not escaped defects or defect density.
- Blocked duration totals assume blocked_days is incremental per sprint participation, not cumulative across the issue lifetime; flag this assumption in the UI or documentation.
- Do not label cycle time or throughput as flow efficiency. True flow efficiency needs active versus waiting time, which is unavailable.
- Do not aggregate velocity across teams as a meaningful performance KPI. If all teams are selected, show team-specific velocity and optionally a clearly labeled team breakdown instead of one total.

## 5. Filters and interaction
Provide sidebar controls for team, sprint, date range, issue type, priority, epic and status, with an All option and reset action. Default to all teams and sprints. Define date range as sprint-end date inclusion and label it explicitly. Show active filters and selected period.

Team, sprint and date filters apply to all sections. Work type, priority and epic may scope the metrics, with clear labels. Status filters apply to the detailed table and snapshot views only by default: filtering to Done must not artificially inflate sprint predictability or remove unfinished commitments from its denominator. Explain this behavior in the UI. Update charts and cards consistently and show a helpful empty state when nothing matches.

## 6. Professional UI and visual design
Display the exact title **AgilePulse – Delivery Intelligence Dashboard**.
- Use a wide, responsive Streamlit layout, a restrained professional color palette, consistent typography, spacing and alignment, and strong text/background contrast.
- Avoid clutter, tiny labels, excessive decoration and unexplained abbreviations. Use readable chart legends, axis labels, units and hover details. Do not rely on color alone for risk signals.
- Header: dashboard title, short purpose, dataset source and selected period.
- Sidebar: CSV upload, filters and reset.
- KPI overview: predictability, velocity (team-specific), throughput, cycle time, lead time and WIP; include relevant units and metric definitions in tooltips/help text.
- Delivery predictability: velocity, predictability, spillover and scope change trends.
- Flow: throughput, cycle time, lead time, WIP and aging.
- Quality and work allocation: defect ratio, severity, work-type and status distributions.
- Delivery risks: blocked items, blocked duration, dependencies and actionable insights.
- Detail view: searchable or filterable work-item table with clear columns and optional filtered CSV download. Distinguish sprint participation rows from distinct issue counts.
- Use consistent team colors across charts; show accessible risk labels. Avoid presenting arbitrary thresholds as universal Agile standards.

## 7. Rule-based insights (Should have)
Generate concise observations from calculated metrics, with the team, sprint range, actual values and suggested investigation. Do not hardcode insights about Phoenix, Titan or Nova. Example rules (proposed, configurable heuristics):
- Predictability declines over three consecutive sprints: review commitment, capacity and scope changes.
- Unplanned work exceeds 20% of sprint items: investigate interruptions and demand intake.
- WIP item age exceeds 14 calendar days: review blockers and dependencies.
- Blocked items or blocked days increase over consecutive sprints: investigate impediments.
- Defect ratio rises over consecutive sprints: review quality practices and defect sources.

Require sufficient history for trend rules. Present observations as signals, not causal conclusions or individual performance judgments. No LLM integration is needed.

## 8. Sample-data acceptance benchmarks
The following values were independently calculated from the supplied CSV using M02, rounded to one decimal place. Use them as regression checks, not hardcoded UI values.

| Team | Sprint 01 | Sprint 02 | Sprint 03 | Sprint 04 | Sprint 05 | Sprint 06 |
|---|---:|---:|---:|---:|---:|---:|
| Phoenix | 78.7% | 82.6% | 84.8% | 90.8% | 92.9% | 93.3% |
| Titan | 91.7% | 84.8% | 79.3% | 68.3% | 60.2% | 57.9% |
| Nova | 88.6% | 78.0% | 72.2% | 66.7% | 71.6% | 75.9% |

Expected narrative: Phoenix improves, Titan declines, Nova initially declines then recovers. Other patterns should be verified from the data rather than assumed.

## 9. Engineering, testing and release
- Keep business calculations separate from UI where practical; let Codex propose a simple structure. Include `requirements.txt`, `.gitignore`, README and tests. `AGENTS.md` is optional for persistent coding guidance.
- README: purpose, setup, run command (`streamlit run app.py` if that is the chosen entry point), data assumptions, metric definitions, screenshots and known limitations.
- Test commitment versus unplanned completion, spillover, repeated issue IDs, missing dates, zero denominators, snapshot WIP, filters and invalid CSV handling. Verify benchmark values and test the application locally.
- Publish source, synthetic sample data and documentation to GitHub. Exclude virtual environments, secrets and local caches. Public Streamlit deployment is optional.
- Keep a brief record of Codex prompts, iterations and human validation decisions for the submission.

## 10. Definition of done and deferred scope
MVP is complete when the upload-only CSV workflow works, all Must metrics are accurate, charts and filters are readable and functional, validation and core tests pass, and the GitHub repository has reproducible setup instructions. Implement Should metrics and insights as time permits; aim to include all 16 listed metrics. Capture screenshots and verify the final submission before the deadline.

Deferred: live Jira/ADO integration, database, authentication, complex capacity planning, financial metrics, individual productivity scoring, LLM/agent orchestration, burndown and cumulative flow diagrams (require daily history), DORA metrics (require deployment and incident data), and true flow efficiency (requires active/wait time). Do not simulate these as actual measurements.

## 11. Implementation decisions to confirm
The date-filter semantics, snapshot aggregation, rule thresholds, chart choices and metric priorities are proposed defaults to remove ambiguity. Confirm or refine them during iterative development. The sample data is synthetic; no production performance claims are implied.
