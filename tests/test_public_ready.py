"""Regression tests for uploads, conversion, channel labels and the shop export guide."""
import io
from pathlib import Path
import re
import sqlite3

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from commercelab import ingestion
from commercelab.analytics import conversion_summary
from commercelab.bigquery import _channel
from commercelab.ingestion import REQUIRED_COLUMNS, load_events
from commercelab.validation import validate_events

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "data" / "sample" / "events.csv"
TEMPLATE = ROOT / "data" / "template" / "events_template.csv"
HEADER = TEMPLATE.read_text(encoding="utf-8").splitlines()[0] + "\n"


def run_app(monkeypatch, csv_text: str) -> AppTest:
    """Run the dashboard as if csv_text were the loaded file."""
    monkeypatch.setattr(ingestion, "load_events", lambda _: load_events(io.StringIO(csv_text)))
    app = AppTest.from_file(str(ROOT / "src" / "commercelab" / "dashboard.py"), default_timeout=60)
    app.run()
    assert not app.exception
    return app


def metric(app: AppTest, label: str) -> str:
    return next(m.value for m in app.metric if m.label == label)


def event(name: str, user: str) -> dict[str, object]:
    return {"event_name": name, "user_pseudo_id": user, "transaction_id": f"t-{user}",
            "price": 10.0, "quantity": 1, "currency": "USD"}


def test_conversion_ignores_buyers_without_a_visit():
    events = pd.DataFrame([event("session_start", "a"), event("first_visit", "b"),
                           *(event("purchase", user) for user in "acde")])
    result = conversion_summary(events)
    assert (result["visitors"], result["buyers"]) == (2, 4)
    assert (result["converted_visitors"], result["buyers_without_visit"]) == (1, 3)
    assert result["conversion_rate"] == 0.5
    assert result["revenue"] == 40


def test_bundled_sample_conversion_is_unchanged():
    result = conversion_summary(load_events(SAMPLE))
    assert (result["visitors"], result["buyers"], result["buyers_without_visit"]) == (585, 145, 0)
    assert result["conversion_rate"] == 145 / 585


def test_blank_countries_are_unknown():
    row = "2026-01-05,2026-01-05T09:00:00Z,session_start,u,s,Direct,{},mobile,,,,0,0,USD\n"
    frame = load_events(io.StringIO(HEADER + "".join(row.format(c) for c in ("", "  ", "Kenya"))))
    assert frame.country.tolist() == ["Unknown", "Unknown", "Kenya"]


def test_dashboard_keeps_rows_with_blank_countries(monkeypatch):
    sample = pd.read_csv(SAMPLE).assign(country="")
    app = run_app(monkeypatch, sample.to_csv(index=False))
    assert metric(app, "Visitors") == "585"
    assert app.multiselect[0].value == ["Unknown"]


@pytest.mark.parametrize(("text", "message"), [("", "file is empty"), (HEADER, "no event rows")])
def test_empty_csv_shows_a_clear_message(monkeypatch, text, message):
    app = run_app(monkeypatch, text)
    assert len(app.error) == 1
    assert message in app.error[0].value


def test_python_and_sql_channels_agree():
    sql = (ROOT / "sql" / "normalize_ga4_events.sql").read_text(encoding="utf-8")
    case = re.search(r"^  CASE\n.*?^  END", sql, re.S | re.M).group().replace("traffic_source.", "")
    sources = [None, "", "(not set)", "(direct)", "google", "Facebook", "youtube", "example.com"]
    mediums = [None, "", "(none)", "organic", "CPC", "email", "affiliate", "social", "referral"]
    with sqlite3.connect(":memory:") as db:
        for source in sources:
            for medium in mediums:
                query = f"SELECT {case} FROM (SELECT ? AS source, ? AS medium)"
                expected = db.execute(query, (source, medium)).fetchone()[0]
                assert _channel(pd.Series({"source": source, "medium": medium})) == expected


@pytest.mark.parametrize("missing", [None, float("nan"), pd.NA, "", "(not set)"])
def test_missing_source_is_unassigned_and_explicit_direct_is_direct(missing):
    assert _channel(pd.Series({"source": missing, "medium": missing})) == "Unassigned"
    assert _channel(pd.Series({"source": "(direct)", "medium": "(none)"})) == "Direct"


def test_template_matches_the_schema_and_loads_in_the_app(monkeypatch):
    template = load_events(TEMPLATE)
    assert set(template.columns) == REQUIRED_COLUMNS
    assert validate_events(template)["passed"]
    app = run_app(monkeypatch, TEMPLATE.read_text(encoding="utf-8"))
    assert metric(app, "Visitor conversion") == "50.0%"
    assert not app.info


def test_shop_guide_script_converts_orders_the_app_can_open(monkeypatch, tmp_path):
    guide = (ROOT / "docs" / "shop_export_guide.md").read_text(encoding="utf-8")
    script = re.search(r"```python\n(.*?)```", guide, re.S).group(1)
    (tmp_path / "orders_export.csv").write_text(
        "Name,Email,Created at,Currency,Shipping Country,Billing Country,Lineitem name,"
        "Lineitem sku,Lineitem quantity,Lineitem price\n"
        "#1,Buyer@example.com,2026-01-05 01:00:00 +0530,USD,LK,LK,Mug,M1,2,12.50\n"
        "#1,,,,,,Card,,1,3.00\n"
        "#2,buyer@example.com,2026-01-09 10:00:00 +0530,USD,,KE,Mug,M1,1,12.50\n"
        "#3,,2026-01-10 10:00:00 +0530,USD,,,Mug,M1,1,12.50\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    exec(compile(script, "shop_export_guide.md", "exec"), {})
    text = (tmp_path / "commercelab_events.csv").read_text(encoding="utf-8")
    assert "@" not in text
    events = load_events(io.StringIO(text))
    assert validate_events(events)["passed"]
    assert events.country.tolist() == ["LK", "LK", "KE", "Unknown"]
    assert events.user_pseudo_id.tolist() == ["customer_1"] * 3 + ["customer_2"]
    app = run_app(monkeypatch, text)
    assert metric(app, "Visitor conversion") == "n/a"
    assert metric(app, "Observed revenue") == "USD 53.00"
    assert "2 of 2 purchasing users have no visit event" in app.info[0].value
