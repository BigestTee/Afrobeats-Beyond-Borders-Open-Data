"""Shared presentation styles for the Streamlit dashboard."""
from html import escape
from numbers import Real

import streamlit as st

PURPLE = "#9365F5"
CYAN = "#22D3EE"
GOLD = "#F5C451"
CORAL = "#FF6584"
EMERALD = "#34D399"
BLUE = "#478BFF"
PALETTE = [PURPLE, CYAN, GOLD, CORAL, EMERALD, BLUE]
ARTIST_COLORS = {
    "Burna Boy": GOLD, "Rema": PURPLE, "Wizkid": CYAN,
    "Asake": EMERALD, "Ayra Starr": CORAL,
}
ARTIST_SYMBOLS = dict(zip(ARTIST_COLORS, ["circle", "diamond", "square", "triangle-up", "cross"]))
CHART_MARKET_SHARE = "Chart Market Share (%)"
CHART_SHARE_NOTE = ("Chart Market Share is the percentage of recorded Spotify Top 200 streams from the studied "
                    "artists or songs out of all recorded Top 200 streams in the same covered markets and chart dates.")
EARLIER_PERIOD = "Earlier Period"
RECENT_PERIOD = "Recent Period"
PERIOD_NAMES = {"first 12 snapshots": EARLIER_PERIOD, "last 12 snapshots": RECENT_PERIOD,
                "latest 12 snapshots": RECENT_PERIOD}
MAP_SCALE = ["#263659", BLUE, CYAN]

# Common market codes in the Spotify chart files. Unmapped codes remain in
# metrics and tables; only mapped codes can be placed on the country map.
COUNTRY_NAMES = {
    "ar": "Argentina", "at": "Austria", "au": "Australia", "be": "Belgium",
    "bo": "Bolivia", "br": "Brazil", "ca": "Canada", "ch": "Switzerland",
    "cl": "Chile", "co": "Colombia", "cr": "Costa Rica", "cz": "Czechia",
    "de": "Germany", "dk": "Denmark", "do": "Dominican Republic", "ec": "Ecuador",
    "ee": "Estonia", "es": "Spain", "fi": "Finland", "fr": "France",
    "gb": "United Kingdom", "gr": "Greece", "gt": "Guatemala", "hk": "Hong Kong",
    "hn": "Honduras", "hu": "Hungary", "id": "Indonesia", "ie": "Ireland",
    "il": "Israel", "in": "India", "is": "Iceland", "it": "Italy",
    "jp": "Japan", "kr": "South Korea", "lt": "Lithuania", "lu": "Luxembourg",
    "lv": "Latvia", "mx": "Mexico", "my": "Malaysia", "ng": "Nigeria", "nl": "Netherlands",
    "no": "Norway", "nz": "New Zealand", "pa": "Panama", "pe": "Peru",
    "ph": "Philippines", "pl": "Poland", "pt": "Portugal", "py": "Paraguay",
    "ro": "Romania", "se": "Sweden", "sg": "Singapore", "sk": "Slovakia",
    "th": "Thailand", "tr": "Türkiye", "tw": "Taiwan", "ua": "Ukraine",
    "us": "United States", "uy": "Uruguay", "vn": "Vietnam", "za": "South Africa",
    "global": "Global Chart",
}


def artist_label(artist, rank=None):
    label = artist if rank is None else f"{rank}. {artist}"
    color = ARTIST_COLORS.get(artist, CYAN)
    st.markdown(f'<strong class="artist-label" style="--artist-accent:{color}">{escape(label)}</strong>',
                unsafe_allow_html=True)


def artist_style(artist):
    color = ARTIST_COLORS.get(artist)
    return f"color: {color}; font-weight: 700" if color else ""


def compact(value):
    for limit, suffix in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if abs(value) >= limit:
            return f"{value / limit:.2f}".rstrip("0").rstrip(".") + suffix
    return f"{value:,.2f}".rstrip("0").rstrip(".")


def plot_chart(fig, *, key, config, alt=None, width="stretch"):
    """Format chart marks while retaining the figures' original data and scales."""
    fig.update_xaxes(automargin=True)
    fig.update_yaxes(automargin=True)
    for trace in fig.data:
        if trace.type == "bar" and trace.text is None:
            horizontal = trace.orientation == "h"
            axis = fig.layout.xaxis if horizontal else fig.layout.yaxis
            values = trace.x if horizontal else trace.y
            if values is None or not all(isinstance(value, Real) for value in values):
                continue
            percent = "%" in (axis.title.text or "")
            labels = [f"{value:.2f}%" if percent else compact(value) for value in values]
            if fig.layout.barmode == "group":
                labels = [label if value else "" for value, label in zip(values, labels)]
            trace.update(text=labels,
                         texttemplate="%{text}", textposition="outside", cliponaxis=False)
        if trace.type == "choropleth":
            trace.update(marker_line_color="#101827", marker_line_width=0.5)
            fig.update_geos(showland=True, landcolor="#30384D", showcountries=True,
                            countrycolor="#566379", showcoastlines=False, domain_y=[.16, 1],
                            projection_type="natural earth", lataxis_range=[-62, 85])
            titled = bool(fig.layout.title.text)
            fig.update_layout(height=365 if key == "industry-benchmark-map" else (320 if titled else 290),
                              margin=dict(l=6, r=6, t=48 if titled else 18, b=8))
            fig.update_layout(coloraxis_colorbar=dict(
                orientation="h", x=.5, xanchor="center", y=.02, yanchor="bottom",
                len=.75, thickness=9, title_side="top",
            ))
    if fig.layout.title.text:
        alt = alt or fig.layout.title.text
    if alt is None:
        axes = [axis.title.text for axis in (fig.layout.xaxis, fig.layout.yaxis) if axis.title.text]
        alt = " · ".join(axes) if axes else key.replace("-", " ").capitalize()
    st.plotly_chart(fig, key=key, width=width, config=config, alt=alt, theme=None)
