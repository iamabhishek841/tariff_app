"""Tariff preparation and cost application logic."""

from __future__ import annotations

import logging
from typing import Any

import numpy as np
import pandas as pd

from core.utils import as_numeric, is_minutes_in_window, parse_time_to_minutes

RATE_COLS = [f"rate_time_{hour:02d}" for hour in range(24)]
NIGHT_STORAGE_TERMS = ("night", "nightsaver", "night saver", "nightstorage", "night storage")
logger = logging.getLogger(__name__)


def _num(value: Any, default: float = 0.0) -> float:
    try:
        out = float(value)
    except (TypeError, ValueError):
        return default
    if np.isnan(out):
        return default
    return out


def _parse_money_series(series: pd.Series) -> pd.Series:
    """Parse currency-like values robustly (supports symbols/text/noise)."""
    text = series.astype(str).str.strip()
    cleaned = text.str.replace(r"[^\d\.\-]", "", regex=True).replace("", np.nan)
    return pd.to_numeric(cleaned, errors="coerce")


def _night_storage_mask(df: pd.DataFrame) -> pd.Series:
    meter = df.get("Meter_Type", pd.Series("", index=df.index)).astype(str).str.lower()
    tariff = df.get("tariff_name", pd.Series("", index=df.index)).astype(str).str.lower()
    rate_type = df.get("rates_json.type", pd.Series("", index=df.index)).astype(str).str.lower()
    blob = meter + " " + tariff + " " + rate_type
    mask = pd.Series(False, index=df.index)
    for term in NIGHT_STORAGE_TERMS:
        mask = mask | blob.str.contains(term, regex=False, na=False)
    return mask


def _select_standing_charge(df: pd.DataFrame, standing_area: str) -> pd.Series:
    """Select standing charge with night-storage-aware fallback rules."""
    urban_sc = _parse_money_series(df.get("standing_charges.urban", pd.Series(np.nan, index=df.index)))
    rural_sc = _parse_money_series(df.get("standing_charges.rural", pd.Series(np.nan, index=df.index)))
    night_sc = _parse_money_series(df.get("Standing_charges_nightstorage_meter", pd.Series(np.nan, index=df.index)))

    if standing_area == "rural":
        selected = rural_sc.copy()
        alternate = urban_sc
    else:
        selected = urban_sc.copy()
        alternate = rural_sc

    is_night_storage = _night_storage_mask(df)
    selected = selected.where(~is_night_storage, night_sc.where(night_sc.notna(), selected))
    selected = selected.where(selected.notna(), night_sc)
    selected = selected.where(selected.notna(), alternate)
    return selected.fillna(0.0)


def _log_supplier_sanity_preview(summary_df: pd.DataFrame, top_n: int = 6) -> None:
    """Temporary sanity helper for quick billing audits."""
    if summary_df.empty:
        return
    cols = [
        "provider_name",
        "tariff_name",
        "Meter_Type",
        "standing_charge_eur_year",
        "welcome_bonus_eur",
        "annual_energy_cost_eur",
        "annual_total_cost_eur",
    ]
    existing = [col for col in cols if col in summary_df.columns]
    preview = summary_df[existing].head(top_n).to_string(index=False)
    logger.info("Supplier tariff sanity preview (first %s rows):\n%s", min(top_n, len(summary_df)), preview)


def preprocess_tariffs(tariff_df: pd.DataFrame, standing_area: str = "urban") -> pd.DataFrame:
    """Normalize tariff dtypes and derive presentation fields."""
    df = tariff_df.copy()
    keep_cols = [
        "provider_name",
        "tariff_name",
        "Meter_Type",
        "rates_json.type",
        "standing_charges.urban",
        "standing_charges.rural",
        "Standing_charges_nightstorage_meter",
        "Welcome Bonus",
        "weekendfree_start_time",
        "weekendfree_end_time",
        "Nightstorage_meter_start",
        "Nightstorage_meter_end",
        "Nightstorage_rate",
        "rates_timeband_notes",
        "has_feed_in_tariff",
        "feed_in_rates_json.rate_c_kwh",
    ] + RATE_COLS
    available_keep = [col for col in keep_cols if col in df.columns]
    df = df[available_keep].copy()

    for col in RATE_COLS:
        if col in df.columns:
            df[col] = as_numeric(df[col])

    for col in (
        "standing_charges.urban",
        "standing_charges.rural",
        "Standing_charges_nightstorage_meter",
        "Nightstorage_rate",
        "Welcome Bonus",
    ):
        if col in df.columns:
            if col in {"standing_charges.urban", "standing_charges.rural", "Standing_charges_nightstorage_meter", "Welcome Bonus"}:
                df[col] = _parse_money_series(df[col])
            else:
                df[col] = as_numeric(df[col])
        else:
            df[col] = np.nan

    df["provider_name"] = df.get("provider_name", "").fillna("Unknown Provider")
    df["tariff_name"] = df.get("tariff_name", "").fillna("Unnamed Tariff")
    df["tariff_variant"] = df.groupby(["provider_name", "tariff_name"]).cumcount() + 1
    df["tariff_option_name"] = df["tariff_name"].astype(str).str.strip() + " | option " + df["tariff_variant"].astype(str)
    df["option_name"] = df["tariff_option_name"]
    df["standing_charge_eur_year"] = _select_standing_charge(df, standing_area=standing_area)
    df["welcome_bonus_eur"] = _parse_money_series(df["Welcome Bonus"]).fillna(0.0)
    df["nightstorage_rate_c_kwh"] = df["Nightstorage_rate"]

    rate_frame = df[[col for col in RATE_COLS if col in df.columns]].apply(pd.to_numeric, errors="coerce")
    has_any_rate = rate_frame.notna().sum(axis=1) > 0
    not_placeholder = ~df["option_name"].str.contains("Not Available", case=False, na=False)
    return df[has_any_rate & not_placeholder].reset_index(drop=True)


def apply_tariff_to_profile(profile_market_df: pd.DataFrame, tariff: pd.Series) -> tuple[dict[str, Any], pd.DataFrame]:
    """Apply one tariff option to profile-market merged data."""
    temp = profile_market_df.copy()

    hour_rates = {hour: pd.to_numeric(tariff.get(f"rate_time_{hour:02d}"), errors="coerce") for hour in range(24)}
    temp["unit_rate_c_kwh"] = temp["timestamp"].dt.hour.map(hour_rates)

    feed_in_rate_c_kwh = pd.to_numeric(tariff.get("feed_in_rates_json.rate_c_kwh"), errors="coerce")
    if pd.isna(feed_in_rate_c_kwh):
        feed_in_rate_c_kwh = pd.to_numeric(tariff.get("feed_in_rate_c_kwh"), errors="coerce")

    has_feed_in_tariff = str(tariff.get("has_feed_in_tariff", "")).strip().lower() in {"true", "1", "yes"}
    base_import_kwh = temp["import_kwh"] if "import_kwh" in temp.columns else temp["demand_kwh"]
    temp["import_cost_eur"] = base_import_kwh * temp["unit_rate_c_kwh"] / 100.0

    if "export_kwh" in temp.columns and has_feed_in_tariff and pd.notna(feed_in_rate_c_kwh):
        temp["export_credit_eur"] = temp["export_kwh"] * feed_in_rate_c_kwh / 100.0
    else:
        temp["export_credit_eur"] = 0.0

    temp["supplier_rate_cost_eur"] = temp["import_cost_eur"] - temp["export_credit_eur"]

    night_storage_rate = pd.to_numeric(tariff.get("nightstorage_rate_c_kwh"), errors="coerce")
    night_storage_start = tariff.get("Nightstorage_meter_start")
    night_storage_end = tariff.get("Nightstorage_meter_end")
    if (
        pd.notna(night_storage_rate)
        and pd.notna(night_storage_start)
        and pd.notna(night_storage_end)
        and temp["heating_kwh"].sum() > 0
    ):
        ns_start_m = parse_time_to_minutes(night_storage_start)
        ns_end_m = parse_time_to_minutes(night_storage_end)
        night_storage_mask = temp["timestamp"].apply(
            lambda x: is_minutes_in_window(x.hour * 60 + x.minute, ns_start_m, ns_end_m)
        )
        non_heating_import = temp["appliances_kwh"] + temp["ev_kwh"]
        heating_import = temp["heating_kwh"]
        temp.loc[night_storage_mask, "import_cost_eur"] = (
            non_heating_import.loc[night_storage_mask] * temp.loc[night_storage_mask, "unit_rate_c_kwh"] / 100.0
            + heating_import.loc[night_storage_mask] * night_storage_rate / 100.0
        )
        temp.loc[night_storage_mask, "supplier_rate_cost_eur"] = (
            temp.loc[night_storage_mask, "import_cost_eur"] - temp.loc[night_storage_mask, "export_credit_eur"]
        )

    tariff_type = str(tariff.get("rates_json.type", "")).lower()
    weekend_start = tariff.get("weekendfree_start_time")
    weekend_end = tariff.get("weekendfree_end_time")
    if "free_weekend" in tariff_type and pd.notna(weekend_start) and pd.notna(weekend_end):
        start_m = parse_time_to_minutes(weekend_start)
        end_m = parse_time_to_minutes(weekend_end)
        weekend_free_mask = temp["timestamp"].dt.dayofweek.isin([5, 6]) & temp["timestamp"].apply(
            lambda x: is_minutes_in_window(x.hour * 60 + x.minute, start_m, end_m)
        )
        temp.loc[weekend_free_mask, "import_cost_eur"] = 0.0
        temp.loc[weekend_free_mask, "unit_rate_c_kwh"] = 0.0
        temp.loc[weekend_free_mask, "supplier_rate_cost_eur"] = (
            temp.loc[weekend_free_mask, "import_cost_eur"] - temp.loc[weekend_free_mask, "export_credit_eur"]
        )

    annual_energy_cost = temp["supplier_rate_cost_eur"].sum(min_count=1)
    standing_charge = _num(tariff.get("standing_charge_eur_year"), 0.0)
    welcome_bonus = _num(tariff.get("welcome_bonus_eur"), 0.0)
    annual_total_cost = annual_energy_cost + standing_charge - welcome_bonus

    has_missing_rate = temp["unit_rate_c_kwh"].isna().any()
    is_valid_tariff = pd.notna(annual_energy_cost) and not has_missing_rate

    summary = {
        "option_name": tariff.get("option_name"),
        "tariff_option_name": tariff.get("tariff_option_name"),
        "provider_name": tariff.get("provider_name"),
        "tariff_name": tariff.get("tariff_name"),
        "Meter_Type": tariff.get("Meter_Type"),
        "option_type": "supplier",
        "margin_pct": np.nan,
        "meter_type": tariff.get("Meter_Type"),
        "tariff_type": tariff.get("rates_json.type"),
        "energy_cost_eur": float(annual_energy_cost) if pd.notna(annual_energy_cost) else np.nan,
        "annual_energy_cost_eur": float(annual_energy_cost) if pd.notna(annual_energy_cost) else np.nan,
        "standing_charge_eur": standing_charge,
        "standing_charge_eur_year": standing_charge,
        "welcome_bonus_eur": welcome_bonus,
        "annual_cost_eur": float(annual_total_cost) if pd.notna(annual_total_cost) else np.nan,
        "annual_total_cost_eur": float(annual_total_cost) if pd.notna(annual_total_cost) else np.nan,
        "is_valid_tariff": bool(is_valid_tariff),
        "annual_export_credit_eur": float(temp["export_credit_eur"].sum()),
        "has_feed_in_tariff": has_feed_in_tariff,
        "feed_in_rate_c_kwh": None if pd.isna(feed_in_rate_c_kwh) else float(feed_in_rate_c_kwh),
        "notes": tariff.get("rates_timeband_notes"),
    }

    detail = temp[
        ["timestamp", "datetime", "unit_rate_c_kwh", "import_cost_eur", "export_credit_eur", "supplier_rate_cost_eur"]
    ].copy()
    return summary, detail


def run_all_tariffs_for_profile(profile_market_df: pd.DataFrame, tariff_df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, pd.DataFrame]]:
    """Apply all supplier tariffs and return summary and option details."""
    summaries: list[dict[str, Any]] = []
    per_tariff_detail: dict[str, pd.DataFrame] = {}
    for _, tariff in tariff_df.iterrows():
        summary, detail = apply_tariff_to_profile(profile_market_df, tariff)
        summaries.append(summary)
        per_tariff_detail[str(summary["option_name"])] = detail

    out = pd.DataFrame(summaries)
    out = out[out["is_valid_tariff"].fillna(True)].copy()
    out = out[out["annual_cost_eur"].notna()].copy()
    out = out[~out["option_name"].astype(str).str.contains("Not Available", case=False, na=False)].copy()
    out = out.sort_values("annual_cost_eur", ascending=True).drop_duplicates(
        subset=["provider_name", "option_name", "annual_cost_eur"]
    )
    out = out.reset_index(drop=True)
    out["rank"] = np.arange(1, len(out) + 1)
    _log_supplier_sanity_preview(out, top_n=8)
    return out, per_tariff_detail
