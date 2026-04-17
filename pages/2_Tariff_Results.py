"""Ranked tariff results dashboard."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from core.exports import df_to_csv_bytes
from ui.charts import benchmark_comparison_chart, top_n_tariffs_bar
from ui.components import hero_banner, info_panel, kpi_card, section_intro
from ui.styles import apply_global_styles

st.set_page_config(page_title="Tariff Results", layout="wide")
apply_global_styles()

hero_banner(
    "Tariff Results Dashboard",
    "Compare supplier tariffs against DAM and Settlement anchors with a presentation-ready ranking view.",
)
section_intro(
    "How To Read This Page",
    "The 10% DAM and Settlement benchmarks are fixed reference anchors. Savings/Difference cards are always computed against the cheapest supplier tariff.",
)

comparison = st.session_state.get("comparison_results")
if not comparison:
    st.warning("No comparison run found. Run the comparison on Page 1 first.")
    st.stop()

profile_names = sorted(comparison["profiles"].keys())
default_idx = 0
selected_profile = st.selectbox("Profile", options=profile_names, index=default_idx)
profile_payload = comparison["profiles"][selected_profile]
summary_df: pd.DataFrame = profile_payload["summary_df"].copy()
metadata = profile_payload["metadata"]
anchor_margin = profile_payload["anchor_margin"]
anchor_dam_option = profile_payload.get("anchor_dam_option", f"DAM + {anchor_margin:.0f}% margin")
anchor_settlement_option = profile_payload.get("anchor_settlement_option", f"Settlement + {anchor_margin:.0f}% margin")

with st.expander("Methodology Snapshot", expanded=False):
    st.write(
        "All options are priced against the same profile demand series on the common DAM/Settlement overlap window. "
        "Benchmark anchors shown below are DAM + 10% and Settlement + 10%."
    )

def _money(value: float) -> str:
    return f"EUR {value:,.2f}" if pd.notna(value) else "n/a"


f1, f2, f3, f4 = st.columns([1.25, 0.8, 0.9, 1.25], gap="large")
with f1:
    include_benchmarks = st.toggle(
        "Include market benchmark rows in ranked table",
        value=True,
        help="When disabled, ranked results show supplier tariffs only.",
    )
with f2:
    top_n = st.slider("Top N rows", min_value=3, max_value=40, value=12)
with f3:
    sort_order = st.selectbox("Sort order", options=["Cheapest first", "Most expensive first"])
with f4:
    info_panel("Benchmark Anchor", f"DAM + 10% and Settlement + 10% are the KPI reference points.")

supplier_df = summary_df[summary_df["option_type"] == "supplier"].sort_values("annual_cost_eur").copy()
visible_df = summary_df.copy() if include_benchmarks else supplier_df.copy()
visible_df = visible_df.sort_values("annual_cost_eur", ascending=True).copy()

cheapest_visible = visible_df.head(1)
cheapest_supplier = supplier_df.head(1)
cheapest_visible_name = cheapest_visible["option_name"].iloc[0] if not cheapest_visible.empty else "n/a"
cheapest_visible_cost = float(cheapest_visible["annual_cost_eur"].iloc[0]) if not cheapest_visible.empty else float("nan")
cheapest_supplier_name = cheapest_supplier["option_name"].iloc[0] if not cheapest_supplier.empty else "n/a"
cheapest_supplier_cost = (
    float(cheapest_supplier["annual_cost_eur"].iloc[0]) if not cheapest_supplier.empty else float("nan")
)
cheapest_visible_title = "Cheapest Overall" if include_benchmarks else "Cheapest In Table (Supplier-Only)"

dam_10 = summary_df.loc[summary_df["option_name"] == anchor_dam_option, "annual_cost_eur"]
set_10 = summary_df.loc[summary_df["option_name"] == anchor_settlement_option, "annual_cost_eur"]
dam_cost = float(dam_10.iloc[0]) if not dam_10.empty else float("nan")
set_cost = float(set_10.iloc[0]) if not set_10.empty else float("nan")

dam_delta = dam_cost - cheapest_supplier_cost if pd.notna(cheapest_supplier_cost) and pd.notna(dam_cost) else float("nan")
set_delta = set_cost - cheapest_supplier_cost if pd.notna(cheapest_supplier_cost) and pd.notna(set_cost) else float("nan")

if pd.notna(dam_delta):
    dam_label = "Savings vs DAM" if dam_delta >= 0 else "Premium vs DAM"
    dam_tone = "good" if dam_delta >= 0 else "bad"
    dam_text = f"EUR {abs(dam_delta):,.2f}"
else:
    dam_label, dam_tone, dam_text = "Difference vs DAM", "neutral", "n/a"

if pd.notna(set_delta):
    set_label = "Savings vs Wholesale" if set_delta >= 0 else "Premium vs Wholesale"
    set_tone = "good" if set_delta >= 0 else "bad"
    set_text = f"EUR {abs(set_delta):,.2f}"
else:
    set_label, set_tone, set_text = "Difference vs Wholesale", "neutral", "n/a"

k1, k2, k3, k4, k5, k6 = st.columns(6, gap="small")
with k1:
    kpi_card(cheapest_visible_title, cheapest_visible_name, _money(cheapest_visible_cost), tone="neutral")
with k2:
    kpi_card("Cheapest Supplier Tariff", cheapest_supplier_name, _money(cheapest_supplier_cost), tone="good")
with k3:
    kpi_card("DAM 10% Benchmark", _money(dam_cost), anchor_dam_option, tone="neutral")
with k4:
    kpi_card("Wholesale 10% Benchmark", _money(set_cost), anchor_settlement_option, tone="neutral")
with k5:
    kpi_card(dam_label, dam_text, "Against cheapest supplier tariff", tone=dam_tone)
with k6:
    kpi_card(set_label, set_text, "Against cheapest supplier tariff", tone=set_tone)

ascending = sort_order == "Cheapest first"
table_df = visible_df.sort_values("annual_cost_eur", ascending=ascending).head(top_n).copy()
table_df["row_type"] = table_df["option_type"].map(
    {"supplier": "Supplier Tariff", "benchmark_dam": "DAM Benchmark", "benchmark_settlement": "Wholesale Benchmark"}
).fillna(table_df["option_type"])

table_columns = [
    "rank",
    "row_type",
    "provider_name",
    "option_name",
    "annual_cost_eur",
    "energy_cost_eur",
    "standing_charge_eur",
    "welcome_bonus_eur",
    "difference_vs_dam_10pct_eur",
    "difference_vs_settlement_10pct_eur",
]
table_display = table_df[table_columns].rename(
    columns={
        "rank": "Rank",
        "row_type": "Type",
        "provider_name": "Provider",
        "option_name": "Tariff / Benchmark",
        "annual_cost_eur": "Annual Total (EUR)",
        "energy_cost_eur": "Energy Cost (EUR)",
        "standing_charge_eur": "Standing Charge (EUR)",
        "welcome_bonus_eur": "Welcome Bonus (EUR)",
        "difference_vs_dam_10pct_eur": "Difference vs DAM 10% (EUR)",
        "difference_vs_settlement_10pct_eur": "Difference vs Wholesale 10% (EUR)",
    }
)

st.markdown("### Ranked Results")
st.caption(
    "Table rows follow the benchmark toggle above. KPI savings/difference cards always compare benchmarks against the cheapest supplier tariff."
)
st.dataframe(
    table_display,
    use_container_width=True,
    hide_index=True,
    column_config={
        "Annual Total (EUR)": st.column_config.NumberColumn(format="%.2f"),
        "Energy Cost (EUR)": st.column_config.NumberColumn(format="%.2f"),
        "Standing Charge (EUR)": st.column_config.NumberColumn(format="%.2f"),
        "Welcome Bonus (EUR)": st.column_config.NumberColumn(format="%.2f"),
        "Difference vs DAM 10% (EUR)": st.column_config.NumberColumn(format="%.2f"),
        "Difference vs Wholesale 10% (EUR)": st.column_config.NumberColumn(format="%.2f"),
    },
)

c1, c2 = st.columns(2, gap="large")
with c1:
    st.plotly_chart(top_n_tariffs_bar(table_df, top_n=top_n), use_container_width=True)
    st.caption("Blue = supplier tariffs, green = DAM benchmark rows, amber = wholesale benchmark rows.")
with c2:
    st.plotly_chart(
        benchmark_comparison_chart(
            summary_df,
            anchor_margin=anchor_margin,
            dam_option_name=anchor_dam_option,
            settlement_option_name=anchor_settlement_option,
        ),
        use_container_width=True,
    )
    st.caption("This chart benchmarks the cheapest supplier tariff directly against the two 10% market anchors.")

st.markdown("### Profile Metadata")
m1, m2, m3, m4 = st.columns(4)
with m1:
    kpi_card("Building Type", str(metadata.get("building_type", "n/a")).replace("-", " ").title(), tone="neutral")
with m2:
    kpi_card("Occupants", str(metadata.get("occupants", "n/a")), tone="neutral")
with m3:
    kpi_card("Heating System", str(metadata.get("heating_system", "n/a")).replace("-", " ").title(), tone="neutral")
with m4:
    annual = metadata.get("annual_total_kwh")
    annual_text = f"{annual:,.0f}" if isinstance(annual, (int, float)) else "n/a"
    kpi_card("Annual Total kWh", annual_text, tone="neutral")

st.markdown("### Downloads")
st.download_button(
    "Download Filtered Results (CSV)",
    data=df_to_csv_bytes(table_df),
    file_name=f"{selected_profile.lower().replace(' ', '_')}_filtered_results.csv",
    mime="text/csv",
    use_container_width=True,
)
