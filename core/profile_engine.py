"""Profile expansion and metadata helpers."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


def profile_metadata(profile_data: dict[str, Any]) -> dict[str, Any]:
    """Return normalized metadata with safe defaults."""
    metadata = dict(profile_data.get("metadata", {}))
    metadata.setdefault("building_type", "unknown")
    metadata.setdefault("occupants", "n/a")
    metadata.setdefault("annual_total_kwh", None)
    metadata.setdefault("heating_system", "unknown")
    return metadata


def expand_profile_to_year(
    profile_data: dict[str, Any],
    *,
    start: str = "2025-03-01",
    end: str = "2026-02-28 23:30",
) -> pd.DataFrame:
    """Mirror notebook logic: month + weekday/weekend + half-hour slot expansion."""
    idx = pd.date_range(start, end, freq="30min")
    df = pd.DataFrame({"datetime": idx})
    df["month_abbr"] = df["datetime"].dt.strftime("%b")
    df["day_bucket"] = np.where(df["datetime"].dt.dayofweek >= 5, "weekend", "weekday")
    df["time_str"] = df["datetime"].dt.strftime("%H:%M")

    time_axis = profile_data.get("time_axis", [])
    slot_map = {t: i for i, t in enumerate(time_axis)}
    df["slot"] = df["time_str"].map(slot_map).fillna(0).astype(int)

    months = profile_data.get("months", {})
    for component in ("appliances", "heating", "ev", "total"):
        values: list[float] = []
        for month_abbr, day_bucket, slot in zip(df["month_abbr"], df["day_bucket"], df["slot"], strict=False):
            month_obj = months.get(month_abbr, {})
            day_obj = month_obj.get(day_bucket, {})
            comp_values = day_obj.get(component, [])
            if slot < len(comp_values):
                values.append(float(comp_values[slot]))
            else:
                values.append(0.0)
        df[f"{component}_kwh"] = values

    meta = profile_data.get("metadata", {})
    df["profile_name"] = meta.get("profile_name", "Profile")
    df["demand_kwh"] = df["total_kwh"]
    df["timestamp"] = df["datetime"]
    df["is_weekend"] = df["datetime"].dt.dayofweek >= 5
    df["date"] = df["datetime"].dt.date
    return df


def expand_profile_to_timestamps(
    profile_data: dict[str, Any],
    timestamps: pd.Series,
    profile_name: str,
) -> pd.DataFrame:
    """Compatibility helper: expand and filter to provided timestamps."""
    expanded = expand_profile_to_year(profile_data)
    expanded = expanded[expanded["datetime"].isin(pd.to_datetime(timestamps))].copy()
    expanded["profile_name"] = profile_name
    expanded["timestamp"] = expanded["datetime"]
    return expanded.reset_index(drop=True)
