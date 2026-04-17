"""Plotly chart builders."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

PALETTE = {
    "supplier": "#2f7ea1",
    "benchmark_dam": "#1f9d68",
    "benchmark_settlement": "#d17f2f",
}


def _to_naive(series: pd.Series) -> pd.Series:
    ts = pd.to_datetime(series, errors="coerce")
    if hasattr(ts.dt, "tz") and ts.dt.tz is not None:
        ts = ts.dt.tz_convert(None)
    return ts


def top_n_tariffs_bar(df: pd.DataFrame, top_n: int = 10):
    top = df.sort_values("annual_cost_eur", ascending=True).head(top_n)
    color_map = {key: value for key, value in PALETTE.items() if key in set(top["option_type"].astype(str))}
    fig = px.bar(
        top,
        x="annual_cost_eur",
        y="option_name",
        color="option_type",
        color_discrete_map=color_map,
        text="annual_cost_eur",
        orientation="h",
        title=f"Top {len(top)} Cheapest Options (Annual Cost)",
        labels={"annual_cost_eur": "Annual Cost (EUR/year)", "option_name": "Tariff / Benchmark"},
    )
    fig.update_traces(texttemplate="EUR %{text:,.0f}", textposition="outside", cliponaxis=False)
    fig.update_layout(
        height=460,
        yaxis={"categoryorder": "total ascending"},
        legend_title_text="Row Type",
        margin={"l": 10, "r": 40, "t": 60, "b": 10},
    )
    return fig


def benchmark_comparison_chart(
    df: pd.DataFrame,
    anchor_margin: float = 10.0,
    dam_option_name: str | None = None,
    settlement_option_name: str | None = None,
):
    dam_name = dam_option_name or f"DAM + {anchor_margin:.0f}% margin"
    settlement_name = settlement_option_name or f"Settlement + {anchor_margin:.0f}% margin"
    labels = ["Cheapest Supplier", dam_name, settlement_name]
    supplier = df[df["option_type"] == "supplier"].sort_values("annual_cost_eur").head(1)
    dam = df[df["option_name"] == dam_name].head(1)
    settlement = df[df["option_name"] == settlement_name].head(1)
    series = pd.concat([supplier, dam, settlement], ignore_index=True)
    series["label"] = labels[: len(series)]
    color_map = {
        "Cheapest Supplier": PALETTE["supplier"],
        dam_name: PALETTE["benchmark_dam"],
        settlement_name: PALETTE["benchmark_settlement"],
    }
    fig = px.bar(
        series,
        x="label",
        y="annual_cost_eur",
        color="label",
        color_discrete_map=color_map,
        text="annual_cost_eur",
        title="Cheapest Supplier vs 10% Market Benchmarks",
    )
    fig.update_traces(texttemplate="EUR %{text:,.0f}", textposition="outside")
    fig.update_layout(showlegend=False, height=390, yaxis_title="Annual Cost (EUR/year)")
    return fig


def market_price_line(df: pd.DataFrame):
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=df["timestamp"],
            y=df["dam_price_eur_kwh"],
            mode="lines",
            name="DAM",
            line={"color": PALETTE["benchmark_dam"]},
        )
    )
    fig.add_trace(
        go.Scatter(
            x=df["timestamp"],
            y=df["settlement_price_eur_kwh"],
            mode="lines",
            name="Settlement/Wholesale",
            line={"color": PALETTE["benchmark_settlement"]},
        )
    )
    fig.update_layout(
        title="DAM vs Settlement Price (€/kWh)",
        xaxis_title="Timestamp",
        yaxis_title="Price (EUR/kWh)",
        height=390,
        legend_title_text="Market Series",
    )
    return fig


def monthly_market_avg(df: pd.DataFrame):
    ts = _to_naive(df["timestamp"])
    monthly = (
        df.assign(month=ts.dt.to_period("M").astype(str))
        .groupby("month", as_index=False)[["dam_price_eur_kwh", "settlement_price_eur_kwh"]]
        .mean()
    )
    melted = monthly.melt(id_vars="month", var_name="series", value_name="price")
    fig = px.bar(
        melted,
        x="month",
        y="price",
        color="series",
        color_discrete_map={
            "dam_price_eur_kwh": PALETTE["benchmark_dam"],
            "settlement_price_eur_kwh": PALETTE["benchmark_settlement"],
        },
        barmode="group",
        title="Monthly Average DAM vs Settlement (€/kWh)",
        labels={"price": "Average Price (EUR/kWh)", "series": "Market Series"},
    )
    fig.update_layout(height=360)
    return fig


def daily_market_trend(df: pd.DataFrame):
    daily = (
        df.assign(date=df["timestamp"].dt.date)
        .groupby("date", as_index=False)[["dam_price_eur_kwh", "settlement_price_eur_kwh"]]
        .mean()
    )
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=daily["date"],
            y=daily["dam_price_eur_kwh"],
            mode="lines",
            name="DAM Daily Avg",
            line={"color": PALETTE["benchmark_dam"]},
        )
    )
    fig.add_trace(
        go.Scatter(
            x=daily["date"],
            y=daily["settlement_price_eur_kwh"],
            mode="lines",
            name="Settlement Daily Avg",
            line={"color": PALETTE["benchmark_settlement"]},
        )
    )
    fig.update_layout(
        title="Daily Average Market Trend (€/kWh)",
        xaxis_title="Date",
        yaxis_title="Average Price (EUR/kWh)",
        height=360,
    )
    return fig


def spread_chart(df: pd.DataFrame):
    fig = px.line(df, x="timestamp", y="spread_eur_kwh", title="Settlement Minus DAM Spread (€/kWh)")
    fig.update_traces(line={"color": "#8b5cf6"})
    fig.update_layout(height=320, yaxis_title="Spread (EUR/kWh)")
    return fig


def hourly_market_avg(df: pd.DataFrame):
    hourly = (
        df.assign(hour=df["timestamp"].dt.hour)
        .groupby("hour", as_index=False)[["dam_price_eur_kwh", "settlement_price_eur_kwh"]]
        .mean()
    )
    melted = hourly.melt(id_vars="hour", value_vars=["dam_price_eur_kwh", "settlement_price_eur_kwh"])
    fig = px.line(
        melted,
        x="hour",
        y="value",
        color="variable",
        color_discrete_map={
            "dam_price_eur_kwh": PALETTE["benchmark_dam"],
            "settlement_price_eur_kwh": PALETTE["benchmark_settlement"],
        },
        markers=True,
        title="Average Hourly Market Price (€/kWh)",
        labels={"hour": "Hour of Day", "value": "Average Price (EUR/kWh)", "variable": "Market Series"},
    )
    fig.update_layout(height=330)
    return fig


def demand_timeseries(df: pd.DataFrame):
    fig = px.line(df, x="timestamp", y="demand_kwh", title="Profile Demand Over Time (Half-hourly)")
    fig.update_traces(line={"color": "#3366a6"})
    fig.update_layout(height=350, yaxis_title="kWh (Half-hour)")
    return fig


def monthly_consumption(df: pd.DataFrame):
    ts = _to_naive(df["timestamp"])
    monthly = (
        df.assign(month=ts.dt.to_period("M").astype(str))
        .groupby("month", as_index=False)["demand_kwh"]
        .sum()
    )
    fig = px.bar(monthly, x="month", y="demand_kwh", title="Monthly Total Consumption", labels={"demand_kwh": "Total kWh"})
    fig.update_traces(marker_color="#3366a6")
    fig.update_layout(height=320)
    return fig


def component_split(df: pd.DataFrame):
    totals = pd.DataFrame(
        {
            "component": ["Appliances", "Heating", "EV"],
            "kwh": [df["appliances_kwh"].sum(), df["heating_kwh"].sum(), df["ev_kwh"].sum()],
        }
    )
    fig = px.pie(
        totals,
        names="component",
        values="kwh",
        hole=0.45,
        title="Consumption Component Split",
        color="component",
        color_discrete_map={"Appliances": "#3366a6", "Heating": "#dd7b39", "EV": "#22a46d"},
    )
    fig.update_layout(height=320)
    return fig


def weekday_weekend_comparison(df: pd.DataFrame):
    daily = df.groupby(["is_weekend", df["timestamp"].dt.date], as_index=False)["demand_kwh"].sum()
    summary = daily.groupby("is_weekend", as_index=False)["demand_kwh"].mean()
    summary["label"] = summary["is_weekend"].map({True: "Weekend", False: "Weekday"})
    fig = px.bar(
        summary,
        x="label",
        y="demand_kwh",
        title="Average Daily Demand: Weekday vs Weekend",
        color="label",
        color_discrete_map={"Weekday": "#3366a6", "Weekend": "#22a46d"},
        text="demand_kwh",
    )
    fig.update_traces(texttemplate="%{text:,.1f}", textposition="outside")
    fig.update_layout(height=320, yaxis_title="kWh/day")
    return fig
