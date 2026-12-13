# AgilePulse – Delivery Intelligence Dashboard

AgilePulse is a locally runnable, upload-only Streamlit dashboard for analysing Agile delivery data. It produces dynamic predictability, flow, quality, work allocation, and delivery-risk insights without a database, API key, or cloud service.

The functional and metric source of truth is [docs/requirements.md](docs/requirements.md).

## Run locally

Install dependencies:

```powershell
python -m pip install -r requirements.txt
```

Start the dashboard:

```powershell
python -m streamlit run app.py
```

If your `python` command points to a different installation, use the environment containing Streamlit:

```powershell
& "C:\Users\vijay\AppData\Local\Programs\Python\Python312\python.exe" -m streamlit run app.py
```

Open the local address Streamlit prints, usually `http://localhost:8501`, then upload a delivery CSV. The app intentionally begins with an empty upload state. `agile_delivery_data.csv` is a synthetic example for testing, not auto-loaded data.

## Data validation and assumptions

All 24 columns defined in the requirements are required. The app rejects missing fields, duplicate `issue_id + sprint` keys, unreadable required dates, invalid Yes/No flags, negative points/durations, and invalid sprint chronology. Blank start and completion dates are accepted for unfinished work.

Invalid completion dates, chronology, and contradictory completion/status signals are surfaced as warnings. Affected records are excluded only from duration or delivered calculations where the requirement calls for it; no values are fabricated.

## Key metric conventions

- Sprint metrics use participation rows for each team and sprint.
- Throughput, cycle time, lead time, and defect ratio use one latest selected completion per issue.
- WIP and status use one latest selected snapshot per team and issue.
- Status filtering applies only to the detail and snapshot views, so it cannot inflate predictability by removing unfinished commitments.
- Velocity remains team-specific. When more than one team is selected, the dashboard shows a team breakdown instead of a combined velocity KPI.

See [the detailed build guide](docs/BUILD_GUIDE.md) for architecture, metric coverage, and testing.

## Tests

The test suite uses only Python's standard library:

```powershell
python -m unittest discover -s tests -v
```

It checks the sample's composite keys, snapshot WIP handling, invalid-flag rejection, and the supplied predictability benchmark values.
