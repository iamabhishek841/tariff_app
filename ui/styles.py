"""Styling utilities for a polished Streamlit look."""

from __future__ import annotations

import streamlit as st


def apply_global_styles() -> None:
    """Inject global CSS."""
    st.markdown(
        """
        <style>
            @import url('https://fonts.googleapis.com/css2?family=Manrope:wght@400;600;700;800&family=Source+Serif+4:wght@600&display=swap');

            :root {
                --bg-soft: #f4f7fb;
                --card-bg: #ffffff;
                --card-border: #e1e8f0;
                --text-main: #132238;
                --text-muted: #526273;
                --accent: #0d6f7c;
                --accent-light: #eaf7f8;
                --ink-strong: #0d1b2a;
                --ok: #1f8f4f;
                --warn: #a46a00;
                --bad: #b43030;
            }

            .stApp {
                background:
                    radial-gradient(circle at 0% 0%, #e9f6f8 0%, transparent 28%),
                    radial-gradient(circle at 100% 0%, #edf4ff 0%, transparent 32%),
                    var(--bg-soft);
                color: var(--text-main);
                font-family: "Manrope", sans-serif;
            }

            h1, h2, h3 {
                font-family: "Source Serif 4", serif;
                color: var(--text-main);
                letter-spacing: 0.1px;
            }

            .hero-banner {
                border-radius: 18px;
                padding: 1.15rem 1.3rem;
                border: 1px solid #dbe5ee;
                background: linear-gradient(135deg, #ffffff 0%, #f8fbff 55%, #f0f8fa 100%);
                box-shadow: 0 10px 24px rgba(16, 35, 55, 0.07);
                margin-bottom: 1rem;
            }

            .hero-title {
                color: var(--ink-strong);
                font-size: 1.35rem;
                font-weight: 800;
                margin: 0 0 0.25rem 0;
            }

            .hero-sub {
                color: var(--text-muted);
                font-size: 0.92rem;
                margin: 0;
            }

            .app-card {
                background: var(--card-bg);
                border: 1px solid var(--card-border);
                border-radius: 16px;
                padding: 1rem 1.1rem;
                box-shadow: 0 8px 20px rgba(16, 35, 55, 0.05);
            }

            .panel-card {
                background: var(--card-bg);
                border: 1px solid var(--card-border);
                border-radius: 14px;
                padding: 0.9rem 1rem;
                box-shadow: 0 6px 16px rgba(16, 35, 55, 0.04);
            }

            .panel-title {
                margin: 0 0 0.2rem 0;
                font-weight: 800;
                font-size: 0.95rem;
                color: var(--ink-strong);
            }

            .panel-subtitle {
                margin: 0;
                color: var(--text-muted);
                font-size: 0.82rem;
            }

            .kpi-good {
                border-left: 5px solid #2c9e5a;
            }

            .kpi-neutral {
                border-left: 5px solid #3c89b2;
            }

            .kpi-bad {
                border-left: 5px solid #d35b5b;
            }

            .status-pill {
                display: inline-block;
                border-radius: 999px;
                padding: 0.25rem 0.7rem;
                font-size: 0.82rem;
                font-weight: 700;
                margin-top: 0.2rem;
            }

            .status-ok { background: #eaf8ef; color: var(--ok); }
            .status-warn { background: #fff5e8; color: var(--warn); }
            .status-bad { background: #fdecec; color: var(--bad); }

            .source-badge {
                display: inline-block;
                border-radius: 999px;
                padding: 0.23rem 0.62rem;
                font-size: 0.76rem;
                font-weight: 700;
                margin-left: 0.35rem;
            }
            .source-default { background:#ebf4ff; color:#1f4f85; border:1px solid #c7def8; }
            .source-upload { background:#edf9f0; color:#1f7a43; border:1px solid #bfe5c9; }
            .source-missing { background:#fdecec; color:#8f2f2f; border:1px solid #efc0c0; }
        </style>
        """,
        unsafe_allow_html=True,
    )
