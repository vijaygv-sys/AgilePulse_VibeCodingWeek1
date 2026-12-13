# AgilePulse implementation guide

## Source of truth

[requirements.md](requirements.md) is the governing product, data, metric, validation, and acceptance specification. This guide records how the application implements that specification.

## Architecture

```mermaid
flowchart LR
    U[User] --> UI[Streamlit upload-first UI]
    UI --> V[metrics.py validation]
    V -->|rejected| E[Actionable upload error]
    V -->|prepared participation rows| F[Shared filters]
    F --> SM[Sprint metrics]
    F --> PM[Period and snapshot metrics]
    SM --> C[Plotly delivery charts]
    PM --> C
    PM --> I[Rule-based insights]
    F --> D[Detail table and CSV download]
    T[tests/test_metrics.py] --> V
    T --> SM
    T --> PM
```

## Implementation decisions

- `metrics.py` is independent of Streamlit. It loads the CSV, enforces the 24-column contract, normalises whitespace and Yes/No flags, validates numeric/date consistency, and provides calculation functions.
- `app.py` only renders the interactive experience: upload, resettable filters, charts, KPIs, warnings, tables, and download.
- Team, sprint, sprint-end-date, work type, priority, and epic filters scope all metric sections. Status deliberately scopes only snapshot and detail presentations.
- Date filtering uses sprint end-date inclusion, as required.
- Completion requires both `completed_in_sprint = Yes` and a completion date within that participation row's sprint. Rows that violate this are clearly warned about and excluded from delivered measures.
- Unique-item metrics use the latest selected completion (period flow) or latest selected snapshot per team and issue (WIP/status/category allocation). Historical trends keep their sprint snapshots separate.

## Coverage

The dashboard includes all Must metrics (M01, M02, M03, M05, M06, M07, M10, M16) and the requested Should metrics: scope change, WIP and aging, defect severity, blocked items/duration, dependencies, work type, and concise rule-based insights.

## Verification

Run:

```powershell
python -m unittest discover -s tests -v
python -m streamlit run app.py
```

The tests validate supplied M02 benchmark values, unique composite keys, snapshot WIP semantics, and invalid-flag handling. The dashboard must be manually checked with the included synthetic CSV as well as a malformed CSV before release.

## Known limitations and deferred scope

The app does not infer removed scope, active-versus-waiting time, deployments, incidents, individual productivity, capacity, or production financial performance. It has no persistent storage, authentication, Jira/Azure DevOps integration, or LLM integration. These omissions are intentional and consistent with the requirements.
