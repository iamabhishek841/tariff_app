"""High-level orchestration for tariff comparison runs."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from core.market_engine import (
    add_market_models,
    merge_market_data,
    prepare_dam_data,
    prepare_settlement_data,
)
from core.profile_engine import expand_profile_to_year, profile_metadata
from core.tariff_engine import preprocess_tariffs, run_all_tariffs_for_profile


def _normalize_margin_values(margins: list[float] | None) -> list[int]:
    raw = margins or [5.0, 10.0, 20.0]
    out: list[int] = []
    for value in raw:
        pct = int(round(value * 100)) if value <= 1 else int(round(value))
        if pct > 0:
            out.append(pct)
    normalized = sorted(set(out)) or [10]
    if 10 not in normalized:
        normalized.append(10)
    return sorted(set(normalized))


def _primary_margin(margins: list[int]) -> int:
    if not margins:
        return 10
    if 10 in margins:
        return 10
    return margins[0]


def _add_anchor_columns(summary_df: pd.DataFrame, anchor_margin: int) -> pd.DataFrame:
    out = summary_df.copy()
    dam_label = f"DAM + {anchor_margin}% margin"
    set_label = f"Settlement + {anchor_margin}% margin"
    dam_row = out.loc[out["tariff_option_name"] == dam_label, "annual_total_cost_eur"]
    set_row = out.loc[out["tariff_option_name"] == set_label, "annual_total_cost_eur"]
    dam_anchor = float(dam_row.iloc[0]) if not dam_row.empty else float("nan")
    set_anchor = float(set_row.iloc[0]) if not set_row.empty else float("nan")
    out["difference_vs_dam_10pct_eur"] = out["annual_total_cost_eur"] - dam_anchor
    out["difference_vs_settlement_10pct_eur"] = out["annual_total_cost_eur"] - set_anchor
    out["savings_vs_dam_anchor_eur"] = dam_anchor - out["annual_total_cost_eur"]
    out["savings_vs_settlement_anchor_eur"] = set_anchor - out["annual_total_cost_eur"]
    out["category"] = np.where(
        out["tariff_type"].isin(["DAM_reference", "Settlement_reference"]),
        "Market Reference",
        "Supplier Tariff",
    )
    out["cheaper_than_market"] = out["annual_total_cost_eur"] < dam_anchor
    return out


def build_profile_run(
    profile_name: str,
    profile_data: dict[str, Any],
    tariff_df: pd.DataFrame,
    dam_df: pd.DataFrame,
    settlement_df: pd.DataFrame,
    *,
    standing_area: str = "urban",
    margins: list[float] | None = None,
) -> dict[str, Any]:
    """Run one profile through supplier tariffs and market benchmarks."""
    margins = _normalize_margin_values(margins)
    anchor_margin = _primary_margin(margins)

    tariffs = preprocess_tariffs(tariff_df, standing_area=standing_area)
    market = merge_market_data(prepare_dam_data(dam_df), prepare_settlement_data(settlement_df))
    profile_df = expand_profile_to_year(profile_data)
    profile_market = profile_df.merge(market.drop(columns=["timestamp"]), on="datetime", how="inner").copy()
    profile_market["timestamp"] = profile_market["datetime"]
    if "date" not in profile_market.columns:
        if "date_x" in profile_market.columns:
            profile_market["date"] = profile_market["date_x"]
        else:
            profile_market["date"] = profile_market["datetime"].dt.date
    if "is_weekend" not in profile_market.columns:
        profile_market["is_weekend"] = profile_market["datetime"].dt.dayofweek >= 5
    profile_market["demand_kwh"] = profile_market["total_kwh"]
    if "solar_generation_kwh" not in profile_market.columns:
        profile_market["solar_generation_kwh"] = 0.0
    profile_market["net_grid_kwh"] = profile_market["demand_kwh"] - profile_market["solar_generation_kwh"]
    profile_market["import_kwh"] = profile_market["net_grid_kwh"].clip(lower=0)
    profile_market["export_kwh"] = (-profile_market["net_grid_kwh"]).clip(lower=0)

    detail = profile_market[
        [
            "datetime",
            "timestamp",
            "demand_kwh",
            "solar_generation_kwh",
            "net_grid_kwh",
            "import_kwh",
            "export_kwh",
            "appliances_kwh",
            "heating_kwh",
            "ev_kwh",
            "dam_price_eur_mwh",
            "settlement_price_eur_mwh",
            "dam_price_eur_kwh",
            "settlement_price_eur_kwh",
            "spread_eur_mwh",
            "spread_eur_kwh",
            "is_weekend",
            "date",
        ]
    ].copy()

    market_summary, market_details = add_market_models(profile_market, margins=margins)
    for _, model_detail in market_details.items():
        detail = detail.merge(model_detail, on="datetime", how="left")

    supplier_summary, tariff_details = run_all_tariffs_for_profile(profile_market, tariffs)
    for _, supplier_row in supplier_summary.iterrows():
        option_key = str(supplier_row["option_name"])
        tariff_detail = tariff_details.get(option_key)
        if tariff_detail is None:
            continue
        slug_base = f"{supplier_row.get('provider_name', 'provider')}_{supplier_row.get('tariff_option_name', option_key)}"
        slug = "".join(ch if ch.isalnum() else "_" for ch in slug_base).strip("_")[:80]
        renamed = tariff_detail.rename(
            columns={
                "unit_rate_c_kwh": f"{slug}_rate_c_kwh",
                "import_cost_eur": f"{slug}_import_cost_eur",
                "export_credit_eur": f"{slug}_export_credit_eur",
                "supplier_rate_cost_eur": f"{slug}_net_cost_eur",
            }
        )[["datetime", f"{slug}_rate_c_kwh", f"{slug}_import_cost_eur", f"{slug}_export_credit_eur", f"{slug}_net_cost_eur"]]
        detail = detail.merge(renamed, on="datetime", how="left")

    combined = pd.concat([supplier_summary, market_summary], ignore_index=True, sort=False)
    combined["profile_name"] = profile_data.get("metadata", {}).get("profile_name", profile_name)
    combined = combined[combined["annual_total_cost_eur"].notna()].copy()
    combined = _add_anchor_columns(combined, anchor_margin=anchor_margin)
    combined = combined.drop_duplicates(subset=["provider_name", "tariff_option_name", "annual_total_cost_eur"]).copy()
    combined = combined.sort_values("annual_total_cost_eur").reset_index(drop=True)
    combined["rank"] = np.arange(1, len(combined) + 1)
    combined["annual_total_cost_eur"] = combined["annual_total_cost_eur"].round(2)
    combined["annual_energy_cost_eur"] = combined["annual_energy_cost_eur"].round(2)
    combined["difference_vs_dam_10pct_eur"] = combined["difference_vs_dam_10pct_eur"].round(2)
    combined["difference_vs_settlement_10pct_eur"] = combined["difference_vs_settlement_10pct_eur"].round(2)
    if "annual_export_credit_eur" in combined.columns:
        combined["annual_export_credit_eur"] = combined["annual_export_credit_eur"].round(2)

    # Backward-compatible aliases used by existing UI components.
    combined["annual_cost_eur"] = combined["annual_total_cost_eur"]
    combined["energy_cost_eur"] = combined["annual_energy_cost_eur"]
    combined["standing_charge_eur"] = combined["standing_charge_eur_year"]
    combined["tariff_name"] = combined["tariff_name"].fillna(combined["tariff_option_name"])
    combined["option_name"] = combined["tariff_option_name"]

    detail["dam_cost_anchor_eur"] = detail["demand_kwh"] * detail["dam_price_eur_kwh"] * (1 + anchor_margin / 100.0)
    detail["settlement_cost_anchor_eur"] = (
        detail["demand_kwh"] * detail["settlement_price_eur_kwh"] * (1 + anchor_margin / 100.0)
    )

    return {
        "profile_name": profile_name,
        "metadata": profile_metadata(profile_data),
        "summary_df": combined,
        "detail_df": detail,
        "anchor_margin": float(anchor_margin),
        "anchor_dam_option": f"DAM + {anchor_margin}% margin",
        "anchor_settlement_option": f"Settlement + {anchor_margin}% margin",
        "margins": margins,
    }


def build_all_profiles_run(
    profiles: dict[str, dict[str, Any]],
    tariff_df: pd.DataFrame,
    dam_df: pd.DataFrame,
    settlement_df: pd.DataFrame,
    *,
    standing_area: str = "urban",
    margins: list[float] | None = None,
    profile_subset: list[str] | None = None,
) -> dict[str, Any]:
    """Run selected profiles and collect outputs for multi-page usage."""
    selected_names = profile_subset or list(profiles.keys())
    profile_outputs: dict[str, dict[str, Any]] = {}
    summary_frames: list[pd.DataFrame] = []

    for name in selected_names:
        run = build_profile_run(
            profile_name=name,
            profile_data=profiles[name],
            tariff_df=tariff_df,
            dam_df=dam_df,
            settlement_df=settlement_df,
            standing_area=standing_area,
            margins=margins,
        )
        profile_outputs[name] = run
        summary_frames.append(run["summary_df"])

    combined_summary = pd.concat(summary_frames, ignore_index=True) if summary_frames else pd.DataFrame()
    return {
        "profiles": profile_outputs,
        "combined_summary_df": combined_summary,
        "margins": _normalize_margin_values(margins),
        "standing_area": standing_area,
    }
