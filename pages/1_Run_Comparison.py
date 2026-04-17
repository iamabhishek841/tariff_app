"""Execution page for input handling, validation, and tariff comparison runs."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

from core.comparison_engine import build_all_profiles_run
from core.exports import df_to_csv_bytes, dfs_to_excel_bytes
from core.loaders import (
    discover_default_profile_paths,
    load_dam_csv,
    load_profiles,
    load_settlement_csv,
    load_tariff_excel,
)
from core.validators import (
    ValidationResult,
    validate_dam_df,
    validate_profile_json,
    validate_settlement_df,
    validate_tariff_df,
)
from ui.components import hero_banner, info_panel, render_validation_summary, section_intro, source_badge
from ui.styles import apply_global_styles

BASE_DIR = Path(__file__).resolve().parents[1]
DEFAULT_TARIFF = BASE_DIR / "Tarrifs_validated_Final.xlsx"
DEFAULT_DAM = BASE_DIR / "dam.csv"
DEFAULT_SETTLEMENT = BASE_DIR / "Settlement.csv"

st.set_page_config(page_title="Run Comparison", layout="wide")
apply_global_styles()


def _uploaded_like(data: bytes, filename: str) -> io.BytesIO:
    handle = io.BytesIO(data)
    handle.name = filename  # type: ignore[attr-defined]
    return handle


def _result_row(dataset: str, source: str, result: ValidationResult) -> dict[str, Any]:
    return {
        "Dataset": dataset,
        "Source": source,
        "Valid": "Yes" if result.is_valid else "No",
        "Messages": result.summary,
    }


def _store_input_status(status_payload: dict[str, dict[str, Any]]) -> None:
    st.session_state["input_status"] = status_payload


def _init_override_state() -> None:
    if "input_overrides" not in st.session_state:
        st.session_state["input_overrides"] = {
            "tariff": None,
            "dam": None,
            "settlement": None,
            "profiles": [],
        }


def _capture_overrides() -> None:
    overrides = st.session_state["input_overrides"]
    tariff_upload = st.file_uploader("Tariff Excel override", type=["xlsx"], accept_multiple_files=False, key="ov_tariff")
    dam_upload = st.file_uploader("DAM CSV override", type=["csv"], accept_multiple_files=False, key="ov_dam")
    settlement_upload = st.file_uploader(
        "Settlement CSV override",
        type=["csv"],
        accept_multiple_files=False,
        key="ov_settlement",
    )
    profile_uploads = st.file_uploader(
        "Profile JSON overrides (multiple)",
        type=["json"],
        accept_multiple_files=True,
        key="ov_profiles",
    )

    if tariff_upload is not None:
        overrides["tariff"] = {"name": tariff_upload.name, "data": tariff_upload.getvalue()}
    if dam_upload is not None:
        overrides["dam"] = {"name": dam_upload.name, "data": dam_upload.getvalue()}
    if settlement_upload is not None:
        overrides["settlement"] = {"name": settlement_upload.name, "data": settlement_upload.getvalue()}
    if profile_uploads:
        overrides["profiles"] = [{"name": f.name, "data": f.getvalue()} for f in profile_uploads]


def _resolve_sources() -> dict[str, Any]:
    overrides = st.session_state["input_overrides"]
    sources: dict[str, Any] = {}

    if overrides["tariff"] is not None:
        src = overrides["tariff"]
        sources["tariff_obj"] = _uploaded_like(src["data"], src["name"])
        sources["tariff_type"] = "uploaded"
        sources["tariff_label"] = f"Uploaded: {src['name']}"
    else:
        sources["tariff_obj"] = DEFAULT_TARIFF if DEFAULT_TARIFF.exists() else None
        sources["tariff_type"] = "default" if DEFAULT_TARIFF.exists() else "missing"
        sources["tariff_label"] = f"Default: {DEFAULT_TARIFF.name}" if DEFAULT_TARIFF.exists() else "Missing input"

    if overrides["dam"] is not None:
        src = overrides["dam"]
        sources["dam_obj"] = _uploaded_like(src["data"], src["name"])
        sources["dam_type"] = "uploaded"
        sources["dam_label"] = f"Uploaded: {src['name']}"
    else:
        sources["dam_obj"] = DEFAULT_DAM if DEFAULT_DAM.exists() else None
        sources["dam_type"] = "default" if DEFAULT_DAM.exists() else "missing"
        sources["dam_label"] = f"Default: {DEFAULT_DAM.name}" if DEFAULT_DAM.exists() else "Missing input"

    if overrides["settlement"] is not None:
        src = overrides["settlement"]
        sources["settlement_obj"] = _uploaded_like(src["data"], src["name"])
        sources["settlement_type"] = "uploaded"
        sources["settlement_label"] = f"Uploaded: {src['name']}"
    else:
        sources["settlement_obj"] = DEFAULT_SETTLEMENT if DEFAULT_SETTLEMENT.exists() else None
        sources["settlement_type"] = "default" if DEFAULT_SETTLEMENT.exists() else "missing"
        sources["settlement_label"] = (
            f"Default: {DEFAULT_SETTLEMENT.name}" if DEFAULT_SETTLEMENT.exists() else "Missing input"
        )

    if overrides["profiles"]:
        sources["profile_objs"] = [_uploaded_like(item["data"], item["name"]) for item in overrides["profiles"]]
        sources["profiles_type"] = "uploaded"
        sources["profiles_label"] = f"Uploaded {len(overrides['profiles'])} profile file(s)"
    else:
        defaults = discover_default_profile_paths(BASE_DIR)
        sources["profile_objs"] = defaults
        sources["profiles_type"] = "default" if defaults else "missing"
        sources["profiles_label"] = f"Default {len(defaults)} profile file(s)" if defaults else "Missing profile JSON files"

    return sources


def _reset_default_inputs() -> None:
    st.session_state["input_overrides"] = {
        "tariff": None,
        "dam": None,
        "settlement": None,
        "profiles": [],
    }
    st.session_state.pop("comparison_results", None)
    st.session_state["comparison_run_completed"] = False


_init_override_state()

hero_banner(
    "Run Comparison And Build Outputs",
    "The page is demo-ready by default: built-in project files are used automatically, and optional uploads can override them.",
)
section_intro(
    "Input Workflow",
    "Default project files are active on first load. Upload only when you want temporary session overrides.",
)

top_left, top_right = st.columns([1.25, 1.0], gap="large")
with top_left:
    with st.expander("Optional Upload Overrides", expanded=True):
        _capture_overrides()
with top_right:
    info_panel("Demo Reliability", "If uploads fail or are unavailable, this page still runs from built-in defaults.")
    if st.button("Use Default Demo Files (Reset Inputs)", use_container_width=True):
        _reset_default_inputs()
        st.success("Inputs reset. Default demo files are active again.")
        st.rerun()

sources = _resolve_sources()

st.markdown("### Active Input Sources")
s1, s2, s3, s4 = st.columns(4)
with s1:
    source_badge(sources["tariff_type"], "Tariff Excel")
    st.caption(sources["tariff_label"])
with s2:
    source_badge(sources["dam_type"], "DAM CSV")
    st.caption(sources["dam_label"])
with s3:
    source_badge(sources["settlement_type"], "Settlement CSV")
    st.caption(sources["settlement_label"])
with s4:
    source_badge(sources["profiles_type"], "Profiles")
    st.caption(sources["profiles_label"])

ctrl1, ctrl2, ctrl3 = st.columns([0.8, 1.1, 1.1], gap="large")
with ctrl1:
    standing_area = st.radio("Standing Charge Area", options=["urban", "rural"], horizontal=True)
with ctrl2:
    margin_options = [5.0, 10.0, 20.0, 30.0]
    selected_margins = st.multiselect(
        "Margin Scenarios (%)",
        options=margin_options,
        default=[5.0, 10.0, 20.0],
        help="10% is always retained as the primary benchmark anchor.",
    )
    if not selected_margins:
        selected_margins = [10.0]
with ctrl3:
    st.markdown("**How to read outputs**")
    st.caption("Supplier tariffs are compared against DAM + margin and Settlement + margin on the same demand profile baseline.")

input_status = {
    "tariff": {"ok": None, "source_label": sources["tariff_label"]},
    "dam": {"ok": None, "source_label": sources["dam_label"]},
    "settlement": {"ok": None, "source_label": sources["settlement_label"]},
    "profiles": {"ok": None, "source_label": sources["profiles_label"]},
}

validation_rows: list[dict[str, Any]] = []
tariff_df = pd.DataFrame()
dam_df = pd.DataFrame()
settlement_df = pd.DataFrame()
profiles: dict[str, dict[str, Any]] = {}
all_valid = True

try:
    tariff_obj = sources["tariff_obj"]
    if tariff_obj is None:
        result = ValidationResult(False, ["Tariff file is missing."])
        all_valid = False
    else:
        tariff_df = load_tariff_excel(tariff_obj, sheet_name="Validated Data")
        result = validate_tariff_df(tariff_df)
        all_valid &= result.is_valid
    input_status["tariff"]["ok"] = result.is_valid
    validation_rows.append(_result_row("Tariff Excel", sources["tariff_label"], result))
except Exception as exc:
    all_valid = False
    input_status["tariff"]["ok"] = False
    validation_rows.append(_result_row("Tariff Excel", sources["tariff_label"], ValidationResult(False, [str(exc)])))

try:
    dam_obj = sources["dam_obj"]
    if dam_obj is None:
        result = ValidationResult(False, ["DAM file is missing."])
        all_valid = False
    else:
        dam_df = load_dam_csv(dam_obj)
        result = validate_dam_df(dam_df)
        all_valid &= result.is_valid
    input_status["dam"]["ok"] = result.is_valid
    validation_rows.append(_result_row("DAM CSV", sources["dam_label"], result))
except Exception as exc:
    all_valid = False
    input_status["dam"]["ok"] = False
    validation_rows.append(_result_row("DAM CSV", sources["dam_label"], ValidationResult(False, [str(exc)])))

try:
    settlement_obj = sources["settlement_obj"]
    if settlement_obj is None:
        result = ValidationResult(False, ["Settlement file is missing."])
        all_valid = False
    else:
        settlement_df = load_settlement_csv(settlement_obj)
        result = validate_settlement_df(settlement_df)
        all_valid &= result.is_valid
    input_status["settlement"]["ok"] = result.is_valid
    validation_rows.append(_result_row("Settlement CSV", sources["settlement_label"], result))
except Exception as exc:
    all_valid = False
    input_status["settlement"]["ok"] = False
    validation_rows.append(_result_row("Settlement CSV", sources["settlement_label"], ValidationResult(False, [str(exc)])))

if not sources["profile_objs"]:
    result = ValidationResult(False, ["No profile JSON files available."])
    all_valid = False
    input_status["profiles"]["ok"] = False
    validation_rows.append(_result_row("Profiles", sources["profiles_label"], result))
else:
    try:
        profiles = load_profiles(sources["profile_objs"])
        profile_ok = True
        for profile_name, profile_data in profiles.items():
            result = validate_profile_json(profile_data, profile_label=profile_name)
            validation_rows.append(_result_row(f"Profile: {profile_name}", sources["profiles_label"], result))
            profile_ok &= result.is_valid
            all_valid &= result.is_valid
        input_status["profiles"]["ok"] = profile_ok
    except Exception as exc:
        all_valid = False
        input_status["profiles"]["ok"] = False
        validation_rows.append(_result_row("Profiles", sources["profiles_label"], ValidationResult(False, [str(exc)])))

_store_input_status(input_status)

st.markdown("### Validation Summary")
render_validation_summary(validation_rows)

profile_names = sorted(profiles.keys())
scope_options = ["Every profile"] + profile_names
selected_scope = st.selectbox(
    "Profile Selection",
    options=scope_options,
    index=0,
    help="Run all profiles for full ranking coverage, or choose a single profile for quick demo cycles.",
)

run_button = st.button("Run Comparison", type="primary", use_container_width=True)
if run_button:
    if not all_valid:
        st.error("Cannot run comparison until all required files are valid.")
    else:
        with st.spinner("Running tariff comparison..."):
            profile_subset = None if selected_scope == "Every profile" else [selected_scope]
            results = build_all_profiles_run(
                profiles=profiles,
                tariff_df=tariff_df,
                dam_df=dam_df,
                settlement_df=settlement_df,
                standing_area=standing_area,
                margins=selected_margins,
                profile_subset=profile_subset,
            )
            st.session_state["comparison_results"] = results
            st.session_state["comparison_run_completed"] = True
            st.success(
                f"Comparison completed for {len(results['profiles'])} profile(s). "
                f"Anchor benchmark margin is fixed to 10% for KPI interpretation."
            )

if st.session_state.get("comparison_run_completed") and "comparison_results" in st.session_state:
    comparison = st.session_state["comparison_results"]
    combined = comparison["combined_summary_df"]
    st.markdown("### Export Outputs")
    st.caption("Use these downloads directly in your demo presentation or report appendix.")
    c1, c2, c3 = st.columns(3)
    with c1:
        st.download_button(
            "Combined Summary (CSV)",
            data=df_to_csv_bytes(combined),
            file_name="tariff_comparison_summary.csv",
            mime="text/csv",
            use_container_width=True,
        )
    with c2:
        excel_bytes = dfs_to_excel_bytes(
            {
                "combined_summary": combined,
                **{f"{name[:20]}_summary": payload["summary_df"] for name, payload in comparison["profiles"].items()},
            }
        )
        st.download_button(
            "Combined Summary (Excel)",
            data=excel_bytes,
            file_name="tariff_comparison_summary.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
        )
    with c3:
        detail_profile = st.selectbox(
            "Selected Detail Export",
            options=sorted(comparison["profiles"].keys()),
            index=0,
            key="detail_export_profile",
        )
        detail_df = comparison["profiles"][detail_profile]["detail_df"]
        st.download_button(
            "Selected Profile Detail (CSV)",
            data=df_to_csv_bytes(detail_df),
            file_name=f"{detail_profile.lower().replace(' ', '_')}_detail.csv",
            mime="text/csv",
            use_container_width=True,
        )
