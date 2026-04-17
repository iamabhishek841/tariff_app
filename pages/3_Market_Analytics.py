"""Market and consumption analytics dashboard."""

from __future__ import annotations

import streamlit as st

from ui.charts import (
    component_split,
    daily_market_trend,
    demand_timeseries,
    hourly_market_avg,
    market_price_line,
    monthly_consumption,
    monthly_market_avg,
    spread_chart,
    weekday_weekend_comparison,
)
from ui.components import hero_banner, info_panel, kpi_card, section_intro
from ui.styles import apply_global_styles

st.set_page_config(page_title="Market Analytics", layout="wide")
apply_global_styles()

hero_banner(
    "Market And Consumption Analytics",
    "Inspect one-year market movement and profile behavior with date and weekday/weekend filters.",
)
section_intro(
    "How To Read This Page",
    "Use filters to isolate time windows, then compare price dynamics (DAM vs Settlement) and demand behavior for the selected profile.",
)

comparison = st.session_state.get("comparison_results")
if not comparison:
    st.warning("No comparison run found. Please run Page 1 first.")
    st.stop()

profile_names = sorted(comparison["profiles"].keys())
selected_profile = st.selectbox("Profile", options=profile_names, index=0)
detail_df = comparison["profiles"][selected_profile]["detail_df"].copy()

full_start = detail_df["timestamp"].min().date()
full_end = detail_df["timestamp"].max().date()

f1, f2, f3 = st.columns([1.4, 0.8, 1.1], gap="large")
with f1:
    date_range = st.date_input("Date Range", value=(full_start, full_end), min_value=full_start, max_value=full_end)
with f2:
    day_filter = st.radio("Day Type", options=["All", "Weekday", "Weekend"], horizontal=True)
with f3:
    info_panel("Filter Behavior", "All charts and summary stats below update together based on the active filters.")

if isinstance(date_range, tuple) and len(date_range) == 2:
    start_date, end_date = date_range
else:
    start_date, end_date = full_start, full_end

filtered = detail_df[
    (detail_df["timestamp"].dt.date >= start_date) & (detail_df["timestamp"].dt.date <= end_date)
].copy()
if day_filter == "Weekday":
    filtered = filtered[~filtered["is_weekend"]]
elif day_filter == "Weekend":
    filtered = filtered[filtered["is_weekend"]]

if filtered.empty:
    st.warning("No records in selected filter window.")
    st.stop()

stats1, stats2, stats3, stats4 = st.columns(4, gap="small")
total_kwh = filtered["demand_kwh"].sum()
days = max((filtered["timestamp"].dt.date.max() - filtered["timestamp"].dt.date.min()).days + 1, 1)
avg_daily = total_kwh / days
max_half_hour = filtered["demand_kwh"].max()
with stats1:
    kpi_card("Total Demand", f"{total_kwh:,.1f} kWh", f"{start_date} to {end_date}", tone="neutral")
with stats2:
    kpi_card("Average Daily Demand", f"{avg_daily:,.1f} kWh/day", tone="neutral")
with stats3:
    kpi_card("Max Half-hour Demand", f"{max_half_hour:,.3f} kWh", tone="neutral")
with stats4:
    kpi_card("Records In Window", f"{len(filtered):,}", tone="neutral")

st.markdown("### Market Charts")
st.caption("Price curves and spreads are based on the same filtered records and are shown consistently in EUR/kWh.")
m1, m2 = st.columns(2, gap="large")
with m1:
    st.plotly_chart(market_price_line(filtered), use_container_width=True)
with m2:
    st.plotly_chart(monthly_market_avg(filtered), use_container_width=True)

m3, m4 = st.columns(2, gap="large")
with m3:
    st.plotly_chart(daily_market_trend(filtered), use_container_width=True)
with m4:
    st.plotly_chart(spread_chart(filtered), use_container_width=True)
st.plotly_chart(hourly_market_avg(filtered), use_container_width=True)

st.markdown("### Consumption Charts")
st.caption("These charts explain profile load shape and component contributions over the selected time window.")
c1, c2 = st.columns(2, gap="large")
with c1:
    st.plotly_chart(demand_timeseries(filtered), use_container_width=True)
with c2:
    st.plotly_chart(monthly_consumption(filtered), use_container_width=True)

c3, c4 = st.columns(2, gap="large")
with c3:
    st.plotly_chart(component_split(filtered), use_container_width=True)
with c4:
    st.plotly_chart(weekday_weekend_comparison(filtered), use_container_width=True)
