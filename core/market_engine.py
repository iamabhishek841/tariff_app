"""Market data processing and benchmark helpers."""

from __future__ import annotations

import pandas as pd

def prepare_dam_data(dam_df: pd.DataFrame) -> pd.DataFrame:
    """Notebook-aligned DAM parsing."""
    out = dam_df.copy()
    out["datetime"] = pd.to_datetime(out["start_time_utc"], utc=True, errors="coerce").dt.tz_convert(None)
    out["dam_price_eur_mwh"] = pd.to_numeric(out["price_eur_mwh"], errors="coerce")
    out["dam_price_eur_kwh"] = out["dam_price_eur_mwh"] / 1000.0
    out = out.dropna(subset=["datetime", "dam_price_eur_kwh"])
    out = out.sort_values("datetime")
    out["timestamp"] = out["datetime"]
    return out[["datetime", "timestamp", "dam_price_eur_mwh", "dam_price_eur_kwh"]]


def prepare_settlement_data(settlement_df: pd.DataFrame) -> pd.DataFrame:
    """Notebook-aligned Settlement parsing."""
    out = settlement_df.copy()
    out["datetime"] = pd.to_datetime(out["timestamp"], dayfirst=True, errors="coerce")
    settlement_actual = pd.to_numeric(out.get("settlement_price"), errors="coerce")
    settlement_pred = pd.to_numeric(out.get("predicted_settlement_price"), errors="coerce")
    out["settlement_price_eur_mwh"] = settlement_actual.fillna(settlement_pred)
    out["settlement_price_eur_kwh"] = out["settlement_price_eur_mwh"] / 1000.0
    out = out.dropna(subset=["datetime", "settlement_price_eur_kwh"])
    out = out.sort_values("datetime")
    out["timestamp"] = out["datetime"]
    cols = ["datetime", "timestamp", "settlement_price_eur_mwh", "settlement_price_eur_kwh"]
    if "predicted_settlement_price" in out.columns:
        out["predicted_settlement_price"] = settlement_pred
        cols.append("predicted_settlement_price")
    return out[cols]


def merge_market_data(dam_df: pd.DataFrame, settlement_df: pd.DataFrame) -> pd.DataFrame:
    """Align DAM and settlement datasets on common overlap, as notebook."""
    merged = dam_df.merge(settlement_df, on=["datetime", "timestamp"], how="inner")
    merged["spread_eur_mwh"] = merged["settlement_price_eur_mwh"] - merged["dam_price_eur_mwh"]
    merged["spread_eur_kwh"] = merged["settlement_price_eur_kwh"] - merged["dam_price_eur_kwh"]
    merged["date"] = merged["datetime"].dt.date
    merged["month"] = merged["datetime"].dt.to_period("M").astype(str)
    merged["hour"] = merged["datetime"].dt.hour
    return merged.sort_values("datetime").reset_index(drop=True)


def benchmark_cost(merged_df: pd.DataFrame, price_col: str, margin_pct: float) -> float:
    """Compute annual cost for market benchmark with margin."""
    margin_mult = 1.0 + (margin_pct / 100.0)
    return float((merged_df["demand_kwh"] * merged_df[price_col] * margin_mult).sum())


def add_market_models(merged_df: pd.DataFrame, margins: list[float]) -> tuple[pd.DataFrame, dict[str, pd.DataFrame]]:
    """Notebook-equivalent DAM/Settlement + margin models."""
    records: list[dict[str, float | str | bool]] = []
    detail_frames: dict[str, pd.DataFrame] = {}

    for margin in margins:
        margin_pct = int(round(margin * 100)) if margin <= 1 else int(round(margin))
        margin_mult = 1.0 + margin_pct / 100.0
        dam_cost = benchmark_cost(merged_df, "dam_price_eur_kwh", float(margin_pct))
        settlement_cost = benchmark_cost(merged_df, "settlement_price_eur_kwh", float(margin_pct))
        dam_name = f"DAM + {margin_pct}% margin"
        set_name = f"Settlement + {margin_pct}% margin"

        dam_rate_col = f"dam_{margin_pct}_rate_eur_kwh"
        dam_cost_col = f"dam_{margin_pct}_cost_eur"
        set_rate_col = f"settlement_{margin_pct}_rate_eur_kwh"
        set_cost_col = f"settlement_{margin_pct}_cost_eur"

        dam_detail = merged_df[["datetime", "demand_kwh", "dam_price_eur_kwh"]].copy()
        dam_detail[dam_rate_col] = dam_detail["dam_price_eur_kwh"] * margin_mult
        dam_detail[dam_cost_col] = dam_detail["demand_kwh"] * dam_detail[dam_rate_col]
        detail_frames[dam_name] = dam_detail[["datetime", dam_rate_col, dam_cost_col]]

        set_detail = merged_df[["datetime", "demand_kwh", "settlement_price_eur_kwh"]].copy()
        set_detail[set_rate_col] = set_detail["settlement_price_eur_kwh"] * margin_mult
        set_detail[set_cost_col] = set_detail["demand_kwh"] * set_detail[set_rate_col]
        detail_frames[set_name] = set_detail[["datetime", set_rate_col, set_cost_col]]

        records.append(
            {
                "option_name": dam_name,
                "tariff_option_name": dam_name,
                "provider_name": "DAM",
                "tariff_name": dam_name,
                "option_type": "benchmark_dam",
                "meter_type": "market_reference",
                "tariff_type": "DAM_reference",
                "margin_pct": margin_pct,
                "is_baseline_benchmark": margin_pct == 10,
                "energy_cost_eur": dam_cost,
                "annual_energy_cost_eur": dam_cost,
                "standing_charge_eur": 0.0,
                "standing_charge_eur_year": 0.0,
                "welcome_bonus_eur": 0.0,
                "annual_cost_eur": dam_cost,
                "annual_total_cost_eur": dam_cost,
                "notes": f"DAM market price with {margin_pct}% margin",
            }
        )
        records.append(
            {
                "option_name": set_name,
                "tariff_option_name": set_name,
                "provider_name": "Settlement",
                "tariff_name": set_name,
                "option_type": "benchmark_settlement",
                "meter_type": "market_reference",
                "tariff_type": "Settlement_reference",
                "margin_pct": margin_pct,
                "is_baseline_benchmark": margin_pct == 10,
                "energy_cost_eur": settlement_cost,
                "annual_energy_cost_eur": settlement_cost,
                "standing_charge_eur": 0.0,
                "standing_charge_eur_year": 0.0,
                "welcome_bonus_eur": 0.0,
                "annual_cost_eur": settlement_cost,
                "annual_total_cost_eur": settlement_cost,
                "notes": f"Settlement market price with {margin_pct}% margin",
            }
        )
    return pd.DataFrame(records), detail_frames


def build_market_benchmark_rows(merged_df: pd.DataFrame, margins: list[float]) -> pd.DataFrame:
    """Backward-compatible wrapper."""
    frame, _ = add_market_models(merged_df, margins=margins)
    return frame
