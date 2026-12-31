from __future__ import annotations

from pathlib import Path
import pandas as pd

REQUIRED_COLUMNS = {
    "event_date", "event_timestamp", "event_name", "user_pseudo_id", "session_id",
    "channel", "country", "device_category", "transaction_id", "item_id", "item_name",
    "quantity", "price", "currency"
}


def load_events(path: str | Path) -> pd.DataFrame:
    """Read the normalized CommerceLab event schema from CSV. Blank countries become "Unknown"."""
    try:
        frame = pd.read_csv(path)
    except pd.errors.EmptyDataError:
        raise ValueError("The CSV file is empty. It needs a header row and at least one event row.") from None
    missing = sorted(REQUIRED_COLUMNS - set(frame.columns))
    if missing:
        raise ValueError(f"Missing required event columns: {', '.join(missing)}")
    if frame.empty:
        raise ValueError("The CSV file has column names but no event rows. Add at least one row.")
    frame["country"] = frame["country"].astype(object).fillna("").astype(str).str.strip().replace("", "Unknown")
    frame["event_date"] = pd.to_datetime(frame["event_date"], errors="coerce").dt.date
    frame["event_timestamp"] = pd.to_datetime(frame["event_timestamp"], utc=True, errors="coerce")
    frame["quantity"] = pd.to_numeric(frame["quantity"], errors="coerce")
    frame["price"] = pd.to_numeric(frame["price"], errors="coerce")
    return frame


def write_events(frame: pd.DataFrame, path: str | Path) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=False)
