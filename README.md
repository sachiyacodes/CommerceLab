# CommerceLab

CommerceLab is a dashboard that runs on your computer and shows how people browse and buy in an online shop. Use it to see where shoppers drop out, which channels and products bring in money, and who comes back, without a cloud account.

It reads shop events in the shape used by Google Analytics 4 (GA4). It opens with made-up demo data, and you can upload your own CSV.

> **Data honesty:** the bundled CSV is deterministic simulated data shaped like normalized GA4 events. It is not Google's GA4 public sample. The optional BigQuery ingestion targets Google's public dataset `bigquery-public-data.ga4_obfuscated_sample_ecommerce`; running a BigQuery query still requires Google credentials and a billing project. The A/B tab is a seeded synthetic experiment for teaching analysis only.

## Quick start

You need Python 3.10 or newer and Git.

**Windows (PowerShell)**

```powershell
git clone https://github.com/sachiyacodes/CommerceLab.git
cd CommerceLab
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m streamlit run src/commercelab/dashboard.py
```

**Mac and Linux**

```bash
git clone https://github.com/sachiyacodes/CommerceLab.git
cd CommerceLab
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -e ".[dev]"
.venv/bin/python -m streamlit run src/commercelab/dashboard.py
```

Open the address Streamlit prints, usually `http://localhost:8501`. The demo data loads by itself.

If you installed CommerceLab before it moved to Altair 6 and the app fails on Python 3.14, run the `pip install -e ".[dev]"` line again.

## Use your own data

Click **Download CSV template** in the sidebar, fill it in, and upload it. The [shop export guide](docs/shop_export_guide.md) shows how to convert an orders export, with a script for Shopify. An orders export has no visits, so visitor conversion shows `n/a` for it.

## Dashboard preview

The screenshot below is from the running app using the bundled simulated dataset. It is a UI preview, not a report of real Google Analytics results.

![CommerceLab dashboard showing the visitor KPIs and shopping funnel](screenshots/dashboard.png)

[Mobile layout capture](screenshots/dashboard-mobile.png)

## What you can explore

- Event ingestion from the normalized CSV contract, with optional BigQuery public sample loading.
- Data validation: schema, dates, numeric values, duplicates, null user IDs, and event counts.
- Descriptive event funnel and visitor conversion with a Wilson 95% interval.
- Acquisition channel sessions, purchases, revenue, and conversion.
- Monthly retention cohorts and product event/revenue summaries.
- Rule-based RFM segmentation plus a bootstrap interval for mean customer spend.
- A separately labeled synthetic randomized A/B test module with a two-sided proportion z-test.
- BigQuery SQL examples (money queries require one `@currency` parameter), tests, CI, architecture and publishing guidance.

## Check the install

**Windows (PowerShell)**

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\ruff.exe check src tests scripts
.\.venv\Scripts\python.exe scripts/validate_demo.py
```

**Mac and Linux**

```bash
.venv/bin/python -m pytest -q
.venv/bin/ruff check src tests scripts
.venv/bin/python scripts/validate_demo.py
```

## Reproduce the demo data

The CSV generator uses Node.js and a fixed seed; it requires no network access. The command is the same on every system:

```text
node scripts/generate_demo_data.js
```

The generator overwrites only `data/sample/events.csv` and its provenance note. Current sample row counts and validation output are reported by `scripts/validate_demo.py` after Python dependencies are installed.

## Optional public BigQuery sample

The source is [Google's public GA4 ecommerce sample](https://support.google.com/analytics/answer/10937659), covering sample dates from 2020-11-01 through 2021-01-31. See [Google's GA4 BigQuery export documentation](https://support.google.com/analytics/answer/7029846) and the dataset reference. Query jobs need a Google Cloud project with billing enabled, even though the source data is public. Install the optional connector and authenticate using Application Default Credentials.

**Windows (PowerShell)**

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[bigquery]"
gcloud auth application-default login
$env:GOOGLE_CLOUD_PROJECT = "your-billing-project-id"
```

**Mac and Linux**

```bash
.venv/bin/python -m pip install -e ".[bigquery]"
gcloud auth application-default login
export GOOGLE_CLOUD_PROJECT="your-billing-project-id"
```

Use `scripts/ingest_bigquery.py` to query and save normalized rows, or call `commercelab.bigquery.load_public_sample()` directly. The corresponding extraction query is in `sql/normalize_ga4_events.sql`. For example:

```powershell
.\.venv\Scripts\python.exe scripts/ingest_bigquery.py --start-date 20201101 --end-date 20210131 --output data/processed/public_ga4_events.csv
```

```bash
.venv/bin/python scripts/ingest_bigquery.py --start-date 20201101 --end-date 20210131 --output data/processed/public_ga4_events.csv
```

Review date bounds and query bytes before running; this is a real cloud query and can incur charges. Public table schema can evolve, so the query may need updates if Google changes it.

## Analytics definitions and limits

- **Funnel:** distinct users with each event over the selected range. Stage counts are not sequenced by session, so this is reach by event, not a path analysis.
- **Conversion:** users with both a purchase and a visit (`session_start` or `first_visit`), divided by all users with a visit in the filtered rows. The app says how many buyers had no visit event; they are left out of this ratio but still count in purchases and revenue. It is a window-level descriptive ratio.
- **Acquisition:** local labels summarize the channel column. BigQuery's sample uses first-user `traffic_source` fields, not reliable session attribution; interpret channel comparisons accordingly. `Direct` means GA4 recorded `(direct)`; a missing source is `Unassigned`.
- **Retention:** a customer is active in a month if they have a `session_start` or `purchase`; cohort is the first month visible in the selected data window. Partial months and selected date windows affect rates.
- **RFM:** rules operate only on purchases visible in the selected window, with an arbitrary 45-day at-risk cutoff. This is illustrative, not a validated customer value model.
- **Statistics:** Wilson interval and percentile bootstrap are descriptive. They do not remove selection bias, missing events, or tracking error. The revenue-currency filter applies to monetary metrics only; visitor/event counts remain across the selected dates and countries. Choose one currency for comparisons; no currency conversion is applied, and missing currency is labeled `Unknown`.
- **A/B module:** synthetic seeded assignment exists only for code demonstration. Never present it as observed experiment evidence. Causal interpretation requires logged randomized assignment and exposure, a pre-specified metric/design, and data quality checks.

See [docs/architecture.md](docs/architecture.md), [docs/data_dictionary.md](docs/data_dictionary.md), and [docs/github_checklist.md](docs/github_checklist.md).

## Repository map

```text
CommerceLab/
├── .github/workflows/ci.yml
├── data/sample/               # deterministic simulated event CSV
├── data/template/             # CSV to fill in, with made-up example rows
├── docs/                      # architecture, data dictionary, shop export guide, publishing checklist
├── screenshots/               # desktop and mobile captures from the running app
├── scripts/                   # sample generator and validation command
├── sql/                       # BigQuery extraction and analytics
├── src/commercelab/           # ingestion, validation, analysis, dashboard
├── tests/
├── pyproject.toml
└── README.md
```

## CI and publishing

GitHub Actions installs the package, runs Ruff and pytest, and checks the bundled demo validation. A green local run does not imply a GitHub Actions run. Follow the explicit publishing steps in `docs/github_checklist.md` before pushing.

## License

MIT. See [LICENSE](LICENSE).
