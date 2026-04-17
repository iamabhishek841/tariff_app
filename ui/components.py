"""Reusable UI components."""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st


def section_intro(title: str, text: str) -> None:
    st.markdown(f"## {title}")
    st.caption(text)


def hero_banner(title: str, subtitle: str) -> None:
    st.markdown(
        f"""
        <div class="hero-banner">
            <div class="hero-title">{title}</div>
            <p class="hero-sub">{subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def info_panel(title: str, subtitle: str) -> None:
    st.markdown(
        f"""
        <div class="panel-card">
            <p class="panel-title">{title}</p>
            <p class="panel-subtitle">{subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def kpi_card(title: str, value: str, subtitle: str = "", tone: str = "neutral") -> None:
    tone_class = "kpi-neutral"
    if tone == "good":
        tone_class = "kpi-good"
    elif tone == "bad":
        tone_class = "kpi-bad"

    st.markdown(
        f"""
        <div class="app-card {tone_class}">
            <div style="font-size:0.85rem;color:#526273;font-weight:700;">{title}</div>
            <div style="font-size:1.5rem;font-weight:800;line-height:1.2;margin:0.4rem 0;">{value}</div>
            <div style="font-size:0.82rem;color:#526273;">{subtitle}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def status_chip(label: str, ok: bool | None, source_label: str = "") -> None:
    if ok is True:
        css, state = "status-ok", "Ready"
    elif ok is False:
        css, state = "status-bad", "Missing/Invalid"
    else:
        css, state = "status-warn", "Not checked"

    st.markdown(
        f"""
        <div class="app-card">
            <div style="font-weight:700;">{label}</div>
            <span class="status-pill {css}">{state}</span>
            <div style="margin-top:0.5rem;color:#526273;font-size:0.82rem;">{source_label}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def source_badge(source_type: str, label: str) -> None:
    mapping = {
        "default": ("source-default", "Default file"),
        "uploaded": ("source-upload", "Uploaded file"),
        "missing": ("source-missing", "Missing"),
    }
    css, text = mapping.get(source_type, ("source-missing", source_type.title()))
    st.markdown(
        f"""
        <div style="margin-bottom:0.35rem;">
            <strong>{label}</strong>
            <span class="source-badge {css}">{text}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_validation_summary(rows: list[dict[str, Any]]) -> None:
    if not rows:
        st.info("No validation results yet.")
        return
    df = pd.DataFrame(rows)
    st.dataframe(df, use_container_width=True, hide_index=True)
