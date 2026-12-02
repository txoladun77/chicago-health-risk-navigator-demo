"""Chicago Health Risk Navigator - Demo Version (public, standalone).

Template for the public demo repository. `scripts/build_public_demo.py` copies this
file next to a public-only data bundle:

    data/public_tracts.csv    GEOID, community_area, total_pop, is_chicago_city,
                              public_action, public_theme
    data/cook_tracts.geojson  simplified Cook County tract outlines (GEOID only)
    theme.py                  THEME_CSS copied from the private dashboard
    assets/sage-logo.png

No scores, model drivers, weights, or model code are shipped with the demo.
"""

import base64
import html
import json
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from theme import THEME_CSS

ROOT = Path(__file__).parent
DATA_DIR = ROOT / "data"
LOGO = ROOT / "assets" / "sage-logo.png"

ACTION_ORDER = ["Act First", "Plan Next", "Monitor", "Maintain"]
PUBLIC_SOURCES = (
    "- **U.S. Census ACS** - 5-year estimates, 2020-2024\n"
    "- **CDC PLACES** - 2025 release (2023 survey year); modeled health estimates\n"
    "- **Chicago Data Portal - Crimes** - 2023-2025\n"
    "- **Census TIGER/Line** - 2022 tract boundaries; scope = tracts with >= 50% of area in the City of Chicago\n"
    "- **Chicago community-area birth outcomes** - used to validate the ranking, not to score it"
)
ACTION_COLORS = {
    "Act First": "#c44a3d",
    "Plan Next": "#d9822b",
    "Monitor": "#d6a93a",
    "Maintain": "#2f9c8f",
}
POSTURE = {
    "Act First": "Coordinate outreach and partner review.",
    "Plan Next": "Prepare prevention outreach and monitor adjacent areas.",
    "Monitor": "Track conditions and align existing services.",
    "Maintain": "Maintain baseline prevention coverage.",
}


@st.cache_data(show_spinner=False)
def load_tracts() -> pd.DataFrame:
    df = pd.read_csv(DATA_DIR / "public_tracts.csv", dtype={"GEOID": str})
    df["public_posture"] = df["public_action"].map(POSTURE)
    return df


@st.cache_data(show_spinner="Loading tract geometry...")
def load_geojson() -> dict:
    return json.loads((DATA_DIR / "cook_tracts.geojson").read_text(encoding="utf-8"))


@st.cache_data(show_spinner=False)
def logo_data_uri() -> str:
    if not LOGO.exists():
        return ""
    return "data:image/png;base64," + base64.b64encode(LOGO.read_bytes()).decode("ascii")


def metric_card(label: str, value: str, subtitle: str, tone: str = "") -> None:
    st.markdown(
        f"""
        <div class="metric-card {tone}">
            <div class="metric-label">{label}</div>
            <div class="metric-value">{value}</div>
            <div class="metric-subtitle">{subtitle}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def decision_card(label: str, value: str, body: str) -> None:
    st.markdown(
        f"""
        <div class="decision-card">
            <div class="decision-label">{label}</div>
            <div class="decision-value">{value}</div>
            <div class="decision-copy">{body}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def make_map(df: pd.DataFrame, context_df: pd.DataFrame, geojson: dict, opacity: float) -> go.Figure:
    rank = {"Maintain": 1, "Monitor": 2, "Plan Next": 3, "Act First": 4}
    map_df = df.assign(map_value=df["public_action"].map(rank))
    colorscale = [
        [0.00, ACTION_COLORS["Maintain"]],
        [0.33, ACTION_COLORS["Monitor"]],
        [0.66, ACTION_COLORS["Plan Next"]],
        [1.00, ACTION_COLORS["Act First"]],
    ]

    fig = go.Figure()
    if not context_df.empty:
        fig.add_trace(
            go.Choroplethmap(
                geojson=geojson,
                locations=context_df["GEOID"],
                z=[0] * len(context_df),
                colorscale=[[0, "#9ca3af"], [1, "#9ca3af"]],
                zmin=0,
                zmax=1,
                marker_opacity=0.18,
                marker_line_width=0.35,
                marker_line_color="rgba(255,255,255,0.18)",
                customdata=context_df[["GEOID", "community_area"]].values,
                hovertemplate="<b>%{customdata[1]}</b><br>Outside current Chicago public scope<extra></extra>",
                showscale=False,
                name="Context",
            )
        )

    fig.add_trace(
        go.Choroplethmap(
            geojson=geojson,
            locations=map_df["GEOID"],
            z=map_df["map_value"],
            colorscale=colorscale,
            zmin=1,
            zmax=4,
            marker_opacity=opacity,
            marker_line_width=0.45,
            marker_line_color="rgba(243,244,246,0.34)",
            customdata=map_df[["community_area", "public_action", "public_theme", "public_posture", "total_pop"]].values,
            hovertemplate=(
                "<b>%{customdata[0]}</b><br>"
                "Action category: %{customdata[1]}<br>"
                "Primary need theme: %{customdata[2]}<br>"
                "Public-health posture: %{customdata[3]}<br>"
                "Population context: %{customdata[4]:,}<extra></extra>"
            ),
            colorbar=dict(
                title=dict(text="Action", font=dict(color="#f3f4f6", size=12)),
                thickness=12,
                len=0.50,
                x=0.985,
                bgcolor="rgba(17,24,39,0.88)",
                bordercolor="rgba(255,255,255,0.08)",
                borderwidth=1,
                tickvals=[1, 2, 3, 4],
                ticktext=["Maintain", "Monitor", "Plan Next", "Act First"],
                tickfont=dict(color="#d1d5db", size=11),
            ),
        )
    )
    fig.update_layout(
        map=dict(style="carto-darkmatter", zoom=9.5, center={"lat": 41.84, "lon": -87.68}),
        margin={"r": 0, "t": 0, "l": 0, "b": 0},
        height=700,
        paper_bgcolor="#07111f",
        plot_bgcolor="#07111f",
        font=dict(color="#f3f4f6", family="Inter, sans-serif"),
        showlegend=False,
        uirevision="chicago-public-demo",
    )
    return fig


def priority_areas(df: pd.DataFrame) -> pd.DataFrame:
    """One row per community: highest action category, tracts in it, most common theme, population."""
    columns = ["Priority Area", "Action Category", "Need Theme", "Tracts", "Population Context"]
    if df.empty:
        return pd.DataFrame(columns=columns)
    ranked = df.assign(action_rank=df["public_action"].map({a: i for i, a in enumerate(ACTION_ORDER)}))
    top = ranked[ranked["action_rank"] == ranked.groupby("community_area")["action_rank"].transform("min")]
    grouped = (
        top.groupby("community_area", as_index=False)
        .agg(
            action_rank=("action_rank", "first"),
            theme=("public_theme", lambda s: s.mode().iloc[0]),
            tracts=("GEOID", "count"),
            population=("total_pop", "sum"),
        )
        .sort_values(["action_rank", "tracts", "population"], ascending=[True, False, False])
    )
    return pd.DataFrame({
        "Priority Area": grouped["community_area"],
        "Action Category": grouped["action_rank"].map(dict(enumerate(ACTION_ORDER))),
        "Need Theme": grouped["theme"],
        "Tracts": grouped["tracts"],
        "Population Context": grouped["population"].astype(int),
    }).head(25)


def main() -> None:
    st.set_page_config(
        page_title="Chicago Health Risk Navigator - Demo Version",
        page_icon="PH",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    st.markdown(THEME_CSS, unsafe_allow_html=True)

    tracts = load_tracts()
    geojson = load_geojson()
    chicago = tracts[tracts["is_chicago_city"] == 1].copy()
    context = tracts[tracts["is_chicago_city"] != 1].copy()

    with st.sidebar:
        st.markdown('<div class="eyebrow">Public Version</div>', unsafe_allow_html=True)
        st.markdown("### Chicago Health Risk Navigator - Demo Version")
        st.caption("A public-facing view that protects model internals and proprietary recommendation logic.")
        action_filter = st.multiselect("Action categories", ACTION_ORDER, default=ACTION_ORDER)
        theme_filter = st.multiselect(
            "Need themes",
            sorted(chicago["public_theme"].dropna().unique()),
            default=[],
            placeholder="All themes",
        )
        opacity = st.slider("Map opacity", 0.35, 0.95, 0.74, 0.05)
        st.divider()
        st.markdown("#### Protected IP")
        st.caption(
            "This version does not expose exact scores, model weights, feature contributions, "
            "full tract rankings, or proprietary intervention recommendations."
        )
        with st.expander("Data sources & years"):
            st.markdown(PUBLIC_SOURCES)

    filtered = chicago[chicago["public_action"].isin(action_filter)].copy()
    if theme_filter:
        filtered = filtered[filtered["public_theme"].isin(theme_filter)]

    logo = logo_data_uri()
    brand = (
        f'<img src="{logo}" alt="Sage Analytics & Insights" />'
        if logo
        else '<span class="sage-mark-fallback">Sage Analytics & Insights</span>'
    )
    st.markdown(
        f"""
        <div class="hero">
            <div class="sage-mark" aria-label="Sage Analytics & Insights">{brand}</div>
            <div class="hero-content">
                <div class="eyebrow">Chicago, IL | Public demo</div>
                <h1 class="title">Chicago Health Risk Navigator&nbsp;- Demo Version</h1>
                <div class="subtitle">
                    A public, decision-friendly view of where upstream prevention outreach may need attention.
                    Exact scoring logic, model explanations, and proprietary recommendations are reserved for the protected intelligence version.
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.write("")

    act_first = int((filtered["public_action"] == "Act First").sum())
    plan_next = int((filtered["public_action"] == "Plan Next").sum())
    priority_pop = int(filtered.loc[filtered["public_action"].isin(["Act First", "Plan Next"]), "total_pop"].sum())
    leading_theme = filtered["public_theme"].mode().iloc[0] if not filtered.empty else "No active theme"

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        metric_card("Act First", f"{act_first:,}", "Chicago tracts in the highest public action category.", tone="critical")
    with k2:
        metric_card("Plan Next", f"{plan_next:,}", "Areas for near-term prevention planning.", tone="warning")
    with k3:
        metric_card("Population Context", f"{priority_pop:,}", "Residents in Act First or Plan Next areas.", tone="warning")
    with k4:
        theme_value = (
            '<span style="display:block;font-size:1.3rem;line-height:1.25;">'
            f"{html.escape(leading_theme)}</span>"
        )
        metric_card("Leading Need Theme", theme_value, "Broad theme only; detailed drivers are protected.")

    st.write("")
    c1, c2, c3 = st.columns(3)
    with c1:
        decision_card("What This Shows", "Where to focus first", "Broad action categories for Chicago prevention conversations without exposing the proprietary score.")
    with c2:
        decision_card("What It Protects", "Model internals", "No exact scores, technical model detail, feature weights, raw drivers, or full tract export are shown.")
    with c3:
        decision_card("Best Use", "Open a CDPH conversation", "Use this as a public demonstration; the protected version adds methodology, validation, and pilot planning.")

    st.write("")
    map_col, table_col = st.columns([3.2, 1.2], gap="large")
    with map_col:
        st.markdown('<div class="section-heading">Public Chicago View</div>', unsafe_allow_html=True)
        st.markdown(
            '<div class="section-caption">Chicago tracts are categorized for public interpretation. Surrounding areas are gray context only.</div>',
            unsafe_allow_html=True,
        )
        st.plotly_chart(
            make_map(filtered, context, geojson, opacity),
            width="stretch",
            config={"displaylogo": False, "responsive": True, "scrollZoom": True},
        )
    with table_col:
        st.markdown('<div class="section-heading">Public Priority Areas</div>', unsafe_allow_html=True)
        st.markdown(
            '<div class="section-caption">Community-level summary. Full tract rankings are reserved for the protected version.</div>',
            unsafe_allow_html=True,
        )
        st.dataframe(priority_areas(filtered), hide_index=True, width="stretch", height=520)

    with st.expander("What is available in the protected version?", expanded=False):
        st.markdown(
            """
            - Exact tract-level scoring and percentiles
            - Full ranked tract queue and CSV export
            - Detailed model explanations and feature contribution charts
            - Scientific validation metrics and technical methodology
            - Program-lane, partner-path, and implementation recommendations
            - Commissioner/pilot briefing artifacts
            """
        )


if __name__ == "__main__":
    main()
