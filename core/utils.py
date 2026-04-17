"""Shared utility helpers for the electricity tariff application."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd

MONTH_ABBR = {
    1: "Jan",
    2: "Feb",
    3: "Mar",
    4: "Apr",
    5: "May",
    6: "Jun",
    7: "Jul",
    8: "Aug",
    9: "Sep",
    10: "Oct",
    11: "Nov",
    12: "Dec",
}


@dataclass(slots=True)
class InputSource:
    """Tracks where a dataset came from for UI status reporting."""

    label: str
    source_type: str
    exists: bool


def safe_profile_name(filename: str) -> str:
    """Create a clean profile key from a filename."""
    return Path(filename).stem.replace("_profile", "").replace("-", " ").strip().title()


def parse_datetime_series(series: pd.Series, *, dayfirst: bool = False) -> pd.Series:
    """Parse datetime with UTC normalization and robust coercion."""
    parsed = pd.to_datetime(series, errors="coerce", dayfirst=dayfirst, utc=True)
    return parsed


def parse_time_to_minutes(value: Any) -> int | None:
    """Convert many time representations to minute-of-day."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    if hasattr(value, "hour") and hasattr(value, "minute"):
        return int(value.hour) * 60 + int(value.minute)

    text = str(value).strip()
    if not text or text.lower() == "nan":
        return None
    parts = text.split(":")
    if len(parts) < 2:
        return None
    try:
        hour = int(parts[0])
        minute = int(parts[1])
        return hour * 60 + minute
    except ValueError:
        return None


def is_minutes_in_window(current_minute: int, start_minute: int | None, end_minute: int | None) -> bool:
    """Check if a minute lies inside a daily window, including overnight windows."""
    if start_minute is None or end_minute is None:
        return False
    if start_minute == end_minute:
        return True
    if start_minute < end_minute:
        return start_minute <= current_minute < end_minute
    return current_minute >= start_minute or current_minute < end_minute


def as_numeric(series: pd.Series) -> pd.Series:
    """Convert values to numeric while preserving missing values as NaN."""
    return pd.to_numeric(series, errors="coerce")

