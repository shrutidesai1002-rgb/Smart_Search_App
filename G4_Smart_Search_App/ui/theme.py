"""Central color palette and responsive styling for the Streamlit app."""

import streamlit as st


ACCENT = "#0D7A72"
ACCENT_DARK = "#0A5E59"
NEUTRAL_MID = "color-mix(in srgb, var(--text-color) 68%, transparent)"
SUCCESS = "#287A45"
WARNING = "#A15C00"
ERROR = "#B42318"


def apply_theme() -> None:
    """Inject shared styling once on each Streamlit page run."""
    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

        :root {{
            --g4-accent: {ACCENT};
            --g4-accent-dark: {ACCENT_DARK};
            --g4-neutral-mid: {NEUTRAL_MID};
            --g4-success: color-mix(in srgb, {SUCCESS} 82%, var(--text-color));
            --g4-warning: color-mix(in srgb, {WARNING} 82%, var(--text-color));
            --g4-error: color-mix(in srgb, {ERROR} 82%, var(--text-color));
        }}

        html, body, [data-testid="stAppViewContainer"], button, input, textarea {{
            font-family: 'Inter', 'Segoe UI', sans-serif;
        }}

        [data-testid="stIconMaterial"] {{
            font-family: 'Material Symbols Rounded' !important;
            font-feature-settings: 'liga';
            font-weight: normal;
            font-style: normal;
            line-height: 1;
            letter-spacing: normal;
            text-transform: none;
            white-space: nowrap;
            word-wrap: normal;
            direction: ltr;
            -webkit-font-feature-settings: 'liga';
            -webkit-font-smoothing: antialiased;
        }}

        [data-testid="stAppViewContainer"] {{
            background: var(--background-color);
            color: var(--text-color);
        }}

        [data-testid="stSidebar"] {{
            border-right: 1px solid color-mix(in srgb, var(--text-color) 12%, transparent);
        }}

        [data-testid="stTabs"] button,
        [data-testid="stExpander"],
        [data-testid="stDataFrame"],
        [data-testid="stTable"] {{ color: var(--text-color); }}

        [data-testid="stTextInput"] input,
        [data-testid="stTextArea"] textarea,
        [data-testid="stSelectbox"] [data-baseweb="select"],
        [data-testid="stMultiSelect"] [data-baseweb="select"] {{
            color: var(--text-color);
            background-color: var(--secondary-background-color);
        }}

        [data-testid="stSidebarNav"] {{ padding: 0.35rem 0 0.75rem; }}
        [data-testid="stSidebarNavItems"] {{ gap: 0.2rem; }}
        [data-testid="stSidebarNavLink"] {{
            min-height: 2.5rem;
            margin: 0.1rem 0.45rem;
            padding: 0.45rem 0.7rem;
            border-radius: 6px;
        }}
        [data-testid="stSidebarNavLink"] [data-testid="stIconMaterial"] {{
            flex-shrink: 0;
        }}
        [data-testid="stSidebarNavLinkText"] {{ line-height: 1.3; }}

        .g4-brand {{
            display: flex;
            align-items: center;
            gap: 10px;
            margin: 0 0 1.25rem;
            color: var(--text-color);
            font-size: 1.1rem;
            font-weight: 700;
        }}

        .g4-brand-mark {{
            display: inline-grid;
            width: 32px;
            height: 32px;
            place-items: center;
            border-radius: 8px;
            background: var(--g4-accent);
            color: #FFFFFF;
            font-size: 0.9rem;
        }}

        .g4-sidebar-footer {{
            margin-top: 1.5rem;
            padding-top: 0.9rem;
            border-top: 1px solid color-mix(in srgb, var(--text-color) 12%, transparent);
            color: var(--g4-neutral-mid);
            font-size: 0.75rem;
            line-height: 1.5;
        }}

        @media (prefers-color-scheme: dark) {{
            :root {{ color-scheme: dark; }}
        }}

        .g4-page-header {{ margin: 0 0 1.1rem; }}
        .g4-page-header h1 {{ margin: 0; font-size: 1.75rem; line-height: 1.2; }}
        .g4-page-header p {{ margin: 0.4rem 0 0; color: var(--g4-neutral-mid); }}

        .g4-hero {{
            margin: 0 0 1rem;
            padding: 1.35rem 1.5rem;
            border: 1px solid color-mix(in srgb, var(--g4-accent) 24%, transparent);
            border-radius: 8px;
            background: linear-gradient(
                110deg,
                color-mix(in srgb, var(--g4-accent) 13%, var(--background-color)),
                var(--secondary-background-color)
            );
        }}

        .g4-hero h1 {{ margin: 0; font-size: 1.85rem; line-height: 1.2; }}
        .g4-hero p {{ margin: 0.5rem 0 0; color: var(--g4-neutral-mid); }}

        .g4-card {{
            height: 100%;
            padding: 1rem 1.05rem;
            border: 1px solid color-mix(in srgb, var(--text-color) 13%, transparent);
            border-radius: 8px;
            background: var(--secondary-background-color);
            color: var(--text-color);
            box-shadow: 0 2px 8px color-mix(in srgb, var(--text-color) 5%, transparent);
        }}

        .g4-metric-label {{ color: var(--g4-neutral-mid); font-size: 0.82rem; }}
        .g4-metric-value {{ margin-top: 0.35rem; font-size: 1.45rem; font-weight: 700; }}
        .g4-card h3 {{ margin: 0 0 0.5rem; font-size: 1rem; }}
        .g4-card p {{ margin: 0.25rem 0; color: var(--g4-neutral-mid); font-size: 0.9rem; }}
        .g4-section-title {{ margin: 1.35rem 0 0.65rem; font-size: 1.05rem; font-weight: 600; }}

        .g4-callout {{
            padding: 0.85rem 1rem;
            border-left: 4px solid var(--g4-accent);
            border-radius: 4px;
            background: color-mix(in srgb, var(--g4-accent) 9%, var(--secondary-background-color));
            color: var(--text-color);
        }}

        .g4-empty-state {{
            padding: 1.1rem;
            border: 1px dashed color-mix(in srgb, var(--text-color) 25%, transparent);
            border-radius: 8px;
            color: var(--g4-neutral-mid);
            text-align: center;
        }}

        .g4-complexity {{ color: var(--g4-accent); font-weight: 600; }}
        .stButton > button[kind="primary"] {{ background: var(--g4-accent); border-color: var(--g4-accent); }}
        .stButton > button[kind="primary"]:hover {{ background: var(--g4-accent-dark); border-color: var(--g4-accent-dark); }}
        .stFooter {{ display: none; }}

        @media (max-width: 760px) {{
            div[data-testid="stHorizontalBlock"] {{ flex-wrap: wrap; gap: 0.65rem; }}
            div[data-testid="stHorizontalBlock"] > div[data-testid="column"] {{
                flex: 1 1 calc(50% - 0.65rem) !important;
                min-width: calc(50% - 0.65rem) !important;
            }}
        }}

        @media (max-width: 480px) {{
            div[data-testid="stHorizontalBlock"] > div[data-testid="column"] {{
                flex: 1 1 100% !important;
                min-width: 100% !important;
            }}
            .g4-hero {{ padding: 1rem; }}
            .g4-hero h1 {{ font-size: 1.5rem; }}
        }}

        /* Dashboard-only decoration; shared page styles above remain unchanged. */
        .dash-hero {{
            position: relative;
            overflow: hidden;
            isolation: isolate;
            padding: 1.65rem 1.75rem;
            border: 1px solid color-mix(in srgb, #4F46E5 34%, transparent);
            border-radius: 16px;
            background: linear-gradient(115deg,
                color-mix(in srgb, #0F766E 24%, var(--background-color)),
                color-mix(in srgb, #4F46E5 22%, var(--background-color)) 58%,
                color-mix(in srgb, #7C3AED 22%, var(--background-color)));
            box-shadow: 0 12px 30px color-mix(in srgb, #4F46E5 12%, transparent);
        }}
        .dash-hero::after {{
            content: "";
            position: absolute;
            z-index: -1;
            width: 12rem;
            height: 12rem;
            right: 8%;
            top: -8rem;
            border-radius: 50%;
            background: color-mix(in srgb, #DB2777 20%, transparent);
            filter: blur(2px);
        }}
        .dash-hero h1, .dash-hero p {{ position: relative; }}
        .dash-hero h1 {{ font-size: 2rem; }}
        .dash-hero p {{ color: var(--text-color); opacity: 0.82; }}

        [class*="st-key-dash-metric-"] .g4-card {{
            min-height: 8rem;
            border-radius: 16px;
            border-top: 4px solid var(--dash-metric-accent, #0F766E);
            background: linear-gradient(160deg,
                color-mix(in srgb, var(--dash-metric-accent, #0F766E) 10%, var(--secondary-background-color)),
                var(--secondary-background-color) 72%);
            box-shadow: 0 5px 16px color-mix(in srgb, var(--dash-metric-accent, #0F766E) 10%, transparent);
            transition: transform 180ms ease, box-shadow 180ms ease;
        }}
        .st-key-dash-metric-total-contacts {{ --dash-metric-accent: #0F766E; }}
        .st-key-dash-metric-dictionary-words {{ --dash-metric-accent: #4F46E5; }}
        .st-key-dash-metric-binary-search {{ --dash-metric-accent: #D97706; }}
        .st-key-dash-metric-auxiliary-space {{ --dash-metric-accent: #DB2777; }}
        [class*="st-key-dash-metric-"] .g4-metric-label::before {{
            content: "✦";
            display: inline-grid;
            width: 1.55rem;
            height: 1.55rem;
            margin: 0 0.45rem 0.35rem 0;
            place-items: center;
            border-radius: 50%;
            background: color-mix(in srgb, var(--dash-metric-accent, #0F766E) 18%, transparent);
            color: var(--dash-metric-accent, #0F766E);
            vertical-align: middle;
        }}
        .dash-section-title {{ display: flex; align-items: center; gap: 0.55rem; }}
        .dash-section-title::before {{ content: ""; width: 4px; height: 1.15rem; border-radius: 4px; background: linear-gradient(#0F766E, #7C3AED); }}
        .st-key-dash-quick-panel {{
            padding: 1rem 1.1rem 0.75rem;
            border-left: 5px solid #0F766E;
            border-radius: 14px;
            background: color-mix(in srgb, #0F766E 7%, var(--secondary-background-color));
        }}
        .st-key-dash-quick-panel [data-testid="stTextInput"] input:focus {{
            border-color: #4F46E5;
            box-shadow: 0 0 0 0.18rem color-mix(in srgb, #4F46E5 28%, transparent);
        }}
        .dash-algorithm-card {{ min-height: 10.5rem; border-radius: 16px; }}
        .dash-binary-card {{ border-top: 4px solid #0F766E; background: linear-gradient(145deg, color-mix(in srgb, #0F766E 9%, var(--secondary-background-color)), var(--secondary-background-color) 76%); }}
        .dash-linear-card {{ border-top: 4px solid #EA580C; background: linear-gradient(145deg, color-mix(in srgb, #EA580C 9%, var(--secondary-background-color)), var(--secondary-background-color) 76%); }}
        .dash-algorithm-card .g4-complexity {{ display: inline-block; padding: 0.12rem 0.55rem; border-radius: 999px; background: color-mix(in srgb, #4F46E5 12%, var(--secondary-background-color)); color: var(--text-color); }}
        .dash-binary-card .g4-complexity {{ background: color-mix(in srgb, #0F766E 15%, var(--secondary-background-color)); }}
        .dash-linear-card .g4-complexity {{ background: color-mix(in srgb, #EA580C 15%, var(--secondary-background-color)); }}
        .st-key-dash-performance-card .g4-callout {{ border: 1px dashed color-mix(in srgb, #D97706 60%, transparent); border-left: 5px dashed #D97706; border-radius: 16px; background: linear-gradient(110deg, color-mix(in srgb, #D97706 10%, var(--secondary-background-color)), color-mix(in srgb, #7C3AED 7%, var(--secondary-background-color))); padding: 1.05rem 1.1rem; }}
        .st-key-dash-performance-card .g4-callout::before {{ content: "✨"; margin-right: 0.55rem; }}
        .dash-project-card {{ border-radius: 16px; border-top: 4px solid #7C3AED; }}
        .dash-module-list {{ display: flex; flex-wrap: wrap; gap: 0.45rem; margin-top: 0.7rem !important; }}
        .dash-module-chip {{ display: inline-block; padding: 0.28rem 0.65rem; border: 1px solid color-mix(in srgb, #7C3AED 22%, transparent); border-radius: 999px; background: color-mix(in srgb, #7C3AED 10%, var(--secondary-background-color)); color: var(--text-color); font-size: 0.82rem; }}
        [class*="st-key-dash-metric-"] .g4-card:hover, .dash-algorithm-card:hover, .dash-project-card:hover {{ transform: translateY(-3px); box-shadow: 0 10px 24px color-mix(in srgb, var(--text-color) 13%, transparent); }}
        @media (prefers-reduced-motion: no-preference) {{
            .dash-hero {{ animation: dash-float 7s ease-in-out infinite alternate; }}
            @keyframes dash-float {{ from {{ background-position: 0% 50%; }} to {{ background-position: 100% 50%; }} }}
        }}
        @media (max-width: 768px) {{
            .dash-hero {{ padding: 1.15rem; border-radius: 14px; }}
            .dash-algorithm-card {{ min-height: auto; }}
            .st-key-dash-quick-panel {{ padding: 0.8rem 0.75rem 0.5rem; }}
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )
