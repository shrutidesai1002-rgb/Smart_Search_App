"""Small reusable Streamlit components with escaped dynamic text."""

from html import escape

import streamlit as st

from ui.theme import ACCENT, ERROR, SUCCESS, WARNING


def page_header(title: str, subtitle: str = "") -> None:
    """Show a consistent page title and optional short subtitle."""
    safe_title = escape(title)
    safe_subtitle = escape(subtitle)
    subtitle_html = f"<p>{safe_subtitle}</p>" if subtitle else ""
    st.markdown(
        f'<div class="g4-page-header"><h1>{safe_title}</h1>{subtitle_html}</div>',
        unsafe_allow_html=True,
    )


def metric_card(label: str, value: object, caption: str = "") -> None:
    """Display one metric while safely escaping every displayed value."""
    safe_label = escape(str(label))
    safe_value = escape(str(value))
    safe_caption = escape(str(caption))
    caption_html = f"<p>{safe_caption}</p>" if caption else ""
    st.markdown(
        f"""
        <div class="g4-card">
            <div class="g4-metric-label">{safe_label}</div>
            <div class="g4-metric-value">{safe_value}</div>
            {caption_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def empty_state(message: str, title: str = "Nothing to show yet") -> None:
    """Show a quiet empty state for blank input or unavailable results."""
    safe_title = escape(title)
    safe_message = escape(message)
    st.markdown(
        f'<div class="g4-empty-state"><strong>{safe_title}</strong><br>{safe_message}</div>',
        unsafe_allow_html=True,
    )


def info_callout(message: str, tone: str = "info") -> None:
    """Show a compact callout using only the supported semantic colors."""
    tone_colors = {
        "info": ACCENT,
        "success": SUCCESS,
        "warning": WARNING,
        "error": ERROR,
    }
    safe_message = escape(message)
    color = tone_colors.get(tone, ACCENT)
    st.markdown(
        f'<div class="g4-callout" style="border-left-color:{color}">{safe_message}</div>',
        unsafe_allow_html=True,
    )