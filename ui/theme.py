"""Visual theme: colour palette, a little CSS, and status-pill helpers."""

from __future__ import annotations

import streamlit as st

PRIMARY = "#1F3A5F"
ACCENT = "#2A9D8F"
DEADLINE_COLOR = "#D62828"
IDLE_COLOR = "#C5CCD6"

TASK_COLORS = [
    "#2A9D8F", "#E76F51", "#457B9D", "#E9C46A", "#8E7DBE",
    "#F4A261", "#264653", "#E63946", "#70A288", "#B56576",
    "#6A4C93", "#43AA8B",
]

_CSS = """
<style>
.block-container { padding-top: 1.6rem; padding-bottom: 3rem; max-width: 1280px; }
h1 { font-weight: 700; letter-spacing: -0.02em; }
h2, h3 { letter-spacing: -0.01em; }
.lab-subtitle { color: #6b7280; margin-top: -0.6rem; font-size: 1.02rem; }
.lab-pill {
  display: inline-block; padding: 2px 10px; border-radius: 999px;
  font-size: 0.78rem; font-weight: 600; margin: 0 6px 4px 0; vertical-align: middle;
}
.pill-ok { background: rgba(42,157,143,0.18); color: #17776b; }
.pill-warn { background: rgba(233,196,106,0.30); color: #7a5d00; }
.pill-bad { background: rgba(214,40,40,0.14); color: #b42323; }
.pill-info { background: rgba(69,123,157,0.18); color: #2d5f80; }
.lab-chip {
  display: inline-block; padding: 3px 9px; margin: 2px 4px 2px 0; border-radius: 6px;
  background: rgba(31,58,95,0.12); font-family: monospace; font-size: 0.85rem;
}
.lab-chip-run { background: #2A9D8F; color: #ffffff; }
.lab-kicker {
  text-transform: uppercase; font-size: 0.72rem; font-weight: 700;
  letter-spacing: 0.08em; color: #2A9D8F; margin-bottom: 0.1rem;
}
</style>
"""


def inject_css() -> None:
    """Add the lab stylesheet once per page run."""
    st.markdown(_CSS, unsafe_allow_html=True)


def pill(text: str, tone: str = "info") -> str:
    """HTML for a small coloured status label. ``tone``: ok, warn, bad or info."""
    return f'<span class="lab-pill pill-{tone}">{text}</span>'


def page_header(title: str, subtitle: str, kicker: str = "") -> None:
    """Consistent page heading used by every screen."""
    if kicker:
        st.markdown(f'<div class="lab-kicker">{kicker}</div>', unsafe_allow_html=True)
    st.title(title)
    st.markdown(f'<div class="lab-subtitle">{subtitle}</div>', unsafe_allow_html=True)
