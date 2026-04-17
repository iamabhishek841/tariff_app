"""Landing page for the electricity tariff comparison app."""

from __future__ import annotations

import streamlit as st

from ui.components import hero_banner, section_intro, status_chip
from ui.styles import apply_global_styles

st.set_page_config(
    page_title="Electricity Tariff Comparison",
    page_icon="⚡",
    layout="wide",
)

apply_global_styles()

if "input_status" not in st.session_state:
    st.session_state["input_status"] = {
        "tariff": {"ok": None, "source_label": "Not loaded yet"},
        "dam": {"ok": None, "source_label": "Not loaded yet"},
        "settlement": {"ok": None, "source_label": "Not loaded yet"},
        "profiles": {"ok": None, "source_label": "Not loaded yet"},
    }
if "comparison_run_completed" not in st.session_state:
    st.session_state["comparison_run_completed"] = False

hero_banner(
    "Electricity Tariff Comparison",
    "A data-driven application that evaluates supplier electricity tariffs against Day-Ahead Market (DAM) and Wholesale price benchmarks, using realistic household consumption profiles to estimate annual energy costs and identify the most cost-effective options.",
)
section_intro(
    "Workflow",
    "Use defaults or upload overrides -> Run comparison -> Inspect tariff rankings -> Explore market and demand analytics.",
)

left, right = st.columns([1.2, 1.0], gap="large")
with left:
    st.markdown(
        """
        <div class="app-card">
            <h3 style="margin-top:0;">Project Overview</h3>
            <p>The app expands profile JSON patterns into half-hour demand, aligns them to the common DAM/Settlement overlap, and then applies supplier tariffs plus benchmark models.</p>
            <p>For demo reliability, built-in project files are available by default on the Run Comparison page.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

with right:
    st.markdown("### Session Status")
    status = st.session_state["input_status"]
    c1, c2 = st.columns(2)
    with c1:
        status_chip("Tariff File", status["tariff"]["ok"], status["tariff"]["source_label"])
        status_chip("Settlement CSV", status["settlement"]["ok"], status["settlement"]["source_label"])
    with c2:
        status_chip("DAM CSV", status["dam"]["ok"], status["dam"]["source_label"])
        status_chip("Profiles", status["profiles"]["ok"], status["profiles"]["source_label"])

    comparison_ok = st.session_state.get("comparison_run_completed", False)
    st.markdown("### Comparison Run")
    status_chip(
        "Comparison Status",
        comparison_ok,
        "Ready for Results and Analytics" if comparison_ok else "Run the comparison on Page 1",
    )

st.info("Navigate using the left sidebar pages. Page 1 is fully usable with built-in defaults even without uploads.")
