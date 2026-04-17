"""Input validation utilities."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pandas as pd

from core.utils import MONTH_ABBR


@dataclass(slots=True)
class ValidationResult:
    """Validation response for one dataset."""

    is_valid: bool
    messages: list[str] = field(default_factory=list)

    @property
    def summary(self) -> str:
        return " | ".join(self.messages) if self.messages else "OK"


def _build_result(errors: list[str], warnings: list[str] | None = None) -> ValidationResult:
    warnings = warnings or []
    if errors:
        return ValidationResult(False, [f"Error: {msg}" for msg in errors] + [f"Warning: {msg}" for msg in warnings])
    return ValidationResult(True, ["Validation passed"] + [f"Warning: {msg}" for msg in warnings])


def validate_dam_df(dam_df: pd.DataFrame) -> ValidationResult:
    required_cols = {"start_time_utc", "price_eur_mwh"}
    errors: list[str] = []
    warnings: list[str] = []

    missing = required_cols - set(dam_df.columns)
    if missing:
        errors.append(f"DAM missing required columns: {sorted(missing)}")
        return _build_result(errors)

    ts = pd.to_datetime(dam_df["start_time_utc"], utc=True, errors="coerce").dt.tz_convert(None)
    if ts.isna().any():
        errors.append(f"DAM datetime parse failed for {int(ts.isna().sum())} rows.")
    if pd.to_numeric(dam_df["price_eur_mwh"], errors="coerce").isna().all():
        errors.append("DAM `price_eur_mwh` is not numeric.")
    if ts.duplicated().any():
        warnings.append(f"DAM contains {int(ts.duplicated().sum())} duplicate timestamps.")

    return _build_result(errors, warnings)


def validate_settlement_df(settlement_df: pd.DataFrame) -> ValidationResult:
    required_cols = {"timestamp"}
    errors: list[str] = []
    warnings: list[str] = []

    missing = required_cols - set(settlement_df.columns)
    if missing:
        errors.append(f"Settlement missing required columns: {sorted(missing)}")
        return _build_result(errors)

    ts = pd.to_datetime(settlement_df["timestamp"], dayfirst=True, errors="coerce")
    if ts.isna().any():
        errors.append(f"Settlement datetime parse failed for {int(ts.isna().sum())} rows.")
    settlement_actual = pd.to_numeric(settlement_df.get("settlement_price"), errors="coerce")
    settlement_pred = pd.to_numeric(settlement_df.get("predicted_settlement_price"), errors="coerce")
    if settlement_actual.isna().all() and settlement_pred.isna().all():
        errors.append(
            "Settlement price columns are unusable. Need `settlement_price` or `predicted_settlement_price`."
        )
    elif settlement_actual.isna().all() and not settlement_pred.isna().all():
        warnings.append("`settlement_price` is mostly empty; using `predicted_settlement_price` as fallback.")
    if ts.duplicated().any():
        warnings.append(f"Settlement contains {int(ts.duplicated().sum())} duplicate timestamps.")

    return _build_result(errors, warnings)


def validate_tariff_df(tariff_df: pd.DataFrame) -> ValidationResult:
    errors: list[str] = []
    warnings: list[str] = []

    required_base = {
        "provider_name",
        "tariff_name",
        "standing_charges.urban",
        "standing_charges.rural",
        "Meter_Type",
        "rates_json.type",
        "weekendfree_start_time",
        "weekendfree_end_time",
        "Nightstorage_meter_start",
        "Nightstorage_meter_end",
        "Nightstorage_rate",
        "Welcome Bonus",
    }
    missing_base = required_base - set(tariff_df.columns)
    if missing_base:
        errors.append(f"Tariff table missing base columns: {sorted(missing_base)}")

    rate_cols = [f"rate_time_{hour:02d}" for hour in range(24)]
    missing_rate_cols = [col for col in rate_cols if col not in tariff_df.columns]
    if missing_rate_cols:
        errors.append(f"Tariff table missing hourly rate columns: {missing_rate_cols}")
    else:
        rate_numeric = tariff_df[rate_cols].apply(pd.to_numeric, errors="coerce")
        if rate_numeric.notna().sum().sum() == 0:
            errors.append("All hourly tariff rates are non-numeric or empty.")

    if "tariff_name" in tariff_df.columns and tariff_df["tariff_name"].duplicated().any():
        warnings.append("Duplicate tariff names found; tariff variants will be split as separate options.")

    return _build_result(errors, warnings)


def validate_profile_json(profile_data: dict[str, Any], profile_label: str = "profile") -> ValidationResult:
    errors: list[str] = []
    warnings: list[str] = []

    required_root = {"metadata", "time_axis", "months"}
    missing_root = required_root - set(profile_data.keys())
    if missing_root:
        errors.append(f"{profile_label}: missing root keys {sorted(missing_root)}")
        return _build_result(errors)

    time_axis = profile_data.get("time_axis", [])
    if len(time_axis) != 48:
        errors.append(f"{profile_label}: time_axis must contain 48 half-hour entries.")

    months = profile_data.get("months", {})
    required_months = set(MONTH_ABBR.values())
    missing_months = required_months - set(months.keys())
    if missing_months:
        errors.append(f"{profile_label}: months missing {sorted(missing_months)}")
        return _build_result(errors)

    required_components = {"appliances", "heating", "ev", "total"}
    for month_key in sorted(required_months):
        month_entry = months.get(month_key, {})
        for day_type in ("weekday", "weekend"):
            if day_type not in month_entry:
                errors.append(f"{profile_label}: {month_key} missing `{day_type}` block.")
                continue
            components = month_entry[day_type]
            missing_components = required_components - set(components.keys())
            if missing_components:
                errors.append(
                    f"{profile_label}: {month_key}.{day_type} missing components {sorted(missing_components)}"
                )
                continue
            for comp_name in required_components:
                values = components.get(comp_name, [])
                if len(values) != 48:
                    errors.append(
                        f"{profile_label}: {month_key}.{day_type}.{comp_name} must contain 48 values (got {len(values)})."
                    )

    metadata = profile_data.get("metadata", {})
    for useful_key in ("building_type", "occupants", "annual_total_kwh"):
        if useful_key not in metadata:
            warnings.append(f"{profile_label}: metadata missing `{useful_key}`.")

    return _build_result(errors, warnings)
