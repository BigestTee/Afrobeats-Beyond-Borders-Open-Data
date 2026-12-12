"""Phase 3 views backed by the Phase 2 research exports."""

from os import environ
from pathlib import Path

import re

import pandas as pd
import plotly.express as px
import streamlit as st

from presentation import CHART_MARKET_SHARE, COUNTRY_NAMES, EARLIER_PERIOD, RECENT_PERIOD, PERIOD_NAMES, artist_style, plot_chart
from portrait_credits import PORTRAITS, replacement_portrait


ROOT = Path(__file__).resolve().parent
RUNTIME_DIR = Path(environ.get("AFROBEATS_RUNTIME_DIR", ROOT)).expanduser().resolve()
RESEARCH = RUNTIME_DIR / "data" / "commercial_research"
FILES = {
    "artists": "top5_artist_performance.csv",
    "popularity": "artist_popularity_metrics.csv",
    "activities": "artist_commercial_activities.csv",
    "revenue": "artist_verified_revenue.csv",
    "regions": "regional_market_performance.csv",
    "markets": "top5_market_comparison.csv",
    "sources": "research_sources.csv",
}
ARTIST_COLORS = {
    "Tyla": "#A585F4",
    "GIMS": "#48C8D7",
    "Tems": "#668BFF",
    "Aya Nakamura": "#FF7A85",
    "DopeNation": "#D5B66C",
}
ARTIST_METRICS = {
    "Foreign countries": "international_countries",
    "Foreign attributed streams": "international_attributed_streams",
    "Chart appearances": "international_appearances",
    "Mean chart rank": "international_avg_rank",
    "Median chart rank": "international_median_rank",
    "Selected chart dates with appearances": "international_weeks",
    "Matched tracks": "international_matched_tracks",
}
POPULARITY = {
    "Spotify monthly listeners": "spotify_monthly_listeners",
    "Spotify followers": "spotify_followers",
    "YouTube subscribers": "youtube_subscribers",
    "YouTube channel views": "youtube_channel_views",
}
FIXED_SCOPE = "Fixed benchmark · 37 selected chart dates from 4 January 2024 to 8 October 2026. Sidebar filters do not change this benchmark."


@st.cache_data(show_spinner=False, max_entries=8)
def read_export(filename, modified_ns):
    return pd.read_csv(RESEARCH / filename)


def load(*names):
    frames = []
    try:
        for name in names:
            filename = FILES[name]
            frames.append(read_export(filename, (RESEARCH / filename).stat().st_mtime_ns))
    except (OSError, pd.errors.ParserError, pd.errors.EmptyDataError):
        st.warning("A commercial research export is missing or unreadable. Restore the CSV in data/commercial_research to view this section.")
        return None
    return frames


def draw(fig, layout, key, alt):
    fig.update_layout(**layout(390))
    if key in {"phase3-market-windows", "phase3-popularity-scatter", "industry-region-trend", "industry-popularity-scatter"}:
        fig.update_layout(legend=dict(orientation="h", x=0, y=-0.27, yanchor="top", title_text=""))
    fig.update_xaxes(automargin=True)
    fig.update_yaxes(automargin=True)
    plot_chart(fig, key=key, alt=alt, config={"displayModeBar": "hover"})


TABLE_LABELS = {
    "market_name": "Country",
    "cohort_tracks": "Songs",
    "cohort_chart_appearances": "Chart appearances",
    "cohort_chart_streams": "Recorded chart streams",
    "matched_chart_streams": "Recorded chart streams",
    "share_of_covered_top200_pct": CHART_MARKET_SHARE,
    "matched_share_of_covered_chart_streams_pct": CHART_MARKET_SHARE,
    "scope": "Data coverage",
    "reporting_scope": "Data coverage",
    "snapshots": "Selected chart dates",
}


def display_terms(value):
    value = re.sub(r"\bcohort\b", "selected five artists", value, flags=re.IGNORECASE)
    value = re.sub(r"\bdeduplicated\b", "with repeated records removed", value, flags=re.IGNORECASE)
    value = re.sub(r"\bsnapshots\b", "selected chart dates", value, flags=re.IGNORECASE)
    return re.sub(r"\bsnapshot\b", "selected chart date", value, flags=re.IGNORECASE)


def table(frame, label):
    frame = frame.copy()
    coverage_notes = []
    for field in frame.columns.intersection(["scope", "reporting_scope"]):
        values = frame[field].dropna().unique()
        if len(values) == 1 and frame[field].notna().all():
            coverage_notes.append(display_terms(str(values[0])).rstrip("."))
            frame = frame.drop(columns=field)
    if "window" in frame:
        frame["window"] = frame["window"].replace(PERIOD_NAMES)
    for field in frame.columns.intersection(["covered_country_codes", "observed_country_codes"]):
        country_label = field.removesuffix("_codes").replace("_country", "_countries")
        frame[country_label] = frame.pop(field).map(
            lambda codes: " · ".join(COUNTRY_NAMES.get(code.casefold(), "Unmapped chart")
                                     for code in str(codes).split(" | ")) if pd.notna(codes) else ""
        )
    for field in frame.select_dtypes(include=["object", "string"]):
        if field not in {"source_url", "download_url", "official_profile_url"}:
            frame[field] = frame[field].replace({
                r"\bUK\b": "United Kingdom", r"\bUS\b": "United States",
                r"\bGLOBAL\b": "Global Chart",
            }, regex=True)
    config = {}
    if "source_url" in frame.columns:
        config["source_url"] = st.column_config.LinkColumn("Source", display_text="Open source")
    if "amount" in frame.columns:
        config["amount"] = st.column_config.TextColumn("Amount")
    for field in frame.select_dtypes(include="number"):
        if field.endswith("_pct"):
            config[field] = st.column_config.NumberColumn(format="%.2f")
        elif "rank" in field.lower():
            config[field] = st.column_config.NumberColumn(format="%.1f" if frame[field].dtype.kind == "f" else "%d")
        else:
            config[field] = st.column_config.NumberColumn(format="%,.0f" if frame[field].dtype.kind in "iu" else "%,.1f")
    labels = {field: field.removesuffix("_pct").replace("_", " ").capitalize() + (" (%)" if field.endswith("_pct") else "")
              for field in frame.columns if "_" in field and field != "source_url"}
    labels = {field: TABLE_LABELS.get(field, display_terms(title)) for field, title in labels.items()}
    labels.update({field: TABLE_LABELS[field] for field in frame.columns if field in TABLE_LABELS})
    for field, title in labels.items():
        if field in config:
            config[field]["label"] = title
        else:
            config[field] = title
    artist_columns = [field for field in ("artist", "Benchmark artist") if field in frame]
    display = frame.style.map(artist_style, subset=artist_columns) if artist_columns else frame
    st.dataframe(display, hide_index=True, column_config=config, alt=label)
    if coverage_notes:
        st.caption("Data coverage · " + " · ".join(dict.fromkeys(coverage_notes)) + ".")


def executive():
    st.subheader("Executive overview")
    st.markdown("### International Artist Performance, Revenue & Commercial Growth Opportunities")
    st.write("Streaming platforms, live promoters, brands and music rights holders offer different routes from audience attention to income. Which artists carry validated Afrobeats repertoire into the most overseas charts, and where does that visibility warrant testing promotion, touring or partnerships?")
    pack = load("artists", "markets", "regions")
    if pack:
        artists, markets, regions = pack
        lead = cohort(artists)
        widest = lead.sort_values("international_selection_rank").iloc[0]
        market = markets.sort_values("stream_rank").iloc[0]
        st.write(
            f"{widest.artist} leads on foreign reach with {widest.international_countries:,.0f} countries. "
            f"{market.market_name} leads on recorded chart streams. The five leading markets represent "
            f"{markets.reported_streams.sum() / regions.reported_streams.sum():.1%} of the observed country stream volume."
        )
    with st.expander("How chart visibility can become commercial opportunity"):
        st.write("Repeated overseas chart presence gives teams places to test local promotion, fan sign-ups and ticket demand. Streaming can generate recording and composition royalties through rights holders. Touring can generate ticket and merchandise revenue after costs. Endorsements pay for brand work. Publishing administers composition rights, and licensing grants specific uses such as soundtrack or game placement. Demand, fees, expenses and contracts determine what an artist ultimately receives.")


def global_markets(layout):
    pack = load("markets", "regions")
    if pack is None:
        return
    markets, regions = pack
    st.subheader("Five leading markets by recorded chart streams")
    st.caption(FIXED_SCOPE)
    frame = markets.sort_values("stream_rank", ascending=False)
    fig = px.bar(frame, x="reported_streams", y="market_name", orientation="h",
                 labels={"reported_streams": "Reported matched streams", "market_name": "Country"},
                 hover_data={"distinct_tracks": True, "country_stream_share_pct": ":.2f"},
                 color_discrete_sequence=["#48C8D7"])
    draw(fig, layout, "phase3-market-volume", "Recorded chart streams rank France first and Nigeria second.")
    st.caption("France leads on stream volume. Nigeria has the broadest matched catalogue of the five. The deep dive shows how much of each market's volume comes from its leading artist.")
    st.subheader("Regional streams and Chart Market Share (%)")
    choices = {
        "Matched stream volume": "reported_streams",
        CHART_MARKET_SHARE: "matched_share_of_covered_chart_streams_pct",
    }
    view = st.radio("Regional comparison metric", list(choices), horizontal=True, key="phase3-region-metric")
    metric = choices[view]
    fig = px.bar(regions.sort_values(metric), x=metric, y="region", orientation="h",
                 labels={metric: view + (" (%)" if metric.endswith("_pct") else ""), "region": "Region"},
                 hover_data={"covered_country_count": True, "observed_country_count": True, "chart_appearances": True},
                 color_discrete_sequence=["#A585F4"])
    draw(fig, layout, "phase3-regions", "Europe leads on volume. Africa has the greatest matched share of covered charts.")
    st.caption("Europe accounts for the largest matched stream volume. Africa's higher matched share comes from two covered charts, Nigeria and South Africa. Global Chart is excluded and sparse observations limit comparisons in Asia and South America.")
    st.caption("Matched share divides the workbook's reported matched streams by all reported Top 200 streams in the same covered charts and 37 dates.")
    table(regions[["region", "reported_streams", "matched_share_of_covered_chart_streams_pct",
                   "covered_country_count", "observed_country_count", "covered_country_codes"]],
          "Regional chart coverage, stream volume and matched share.")


def country_deep_dive(layout):
    pack = load("markets")
    if pack is None:
        return
    markets, = pack
    st.subheader("Country and regional deep dive")
    st.caption(FIXED_SCOPE)
    table(markets[["market_name", "region", "reported_streams", "distinct_tracks", "snapshot_weeks_present",
                   "average_best_rank", "median_best_rank", "matched_share_of_covered_chart_streams_pct",
                   "leading_first_listed_artist", "leading_artist_stream_share_pct"]],
          "Compare the five leading markets, chart persistence, chart position and leading-artist concentration.")
    metric = st.radio("Early versus latest metric", ["Reported streams", "Distinct matched tracks"], horizontal=True,
                      key="phase3-market-window-metric")
    suffix = "reported_streams" if metric == "Reported streams" else "distinct_tracks"
    comparison = markets.set_index("market_name")[[f"early12_{suffix}", f"latest12_{suffix}"]]
    comparison.columns = [EARLIER_PERIOD, RECENT_PERIOD]
    comparison = comparison.rename_axis("Window", axis=1).stack().rename(metric).reset_index()
    fig = px.bar(comparison, x="market_name", y=metric, color="Window", barmode="group",
                 labels={"market_name": "Country"}, color_discrete_sequence=["#A585F4", "#48C8D7"])
    draw(fig, layout, "phase3-market-windows", "Compare equal periods with 12 selected chart dates each for each leading market.")
    st.caption("Nigeria's later window contains a broader matched catalogue and more reported streams. South Africa's matched breadth narrowed. Windows are sampled dates and exposure varies by release.")
    st.caption("Leading artist stream share divides the leading first-listed artist’s matched streams by all matched streams in that market. Matched share of Top 200 uses the full covered Top 200 as its denominator.")
    st.info("The top five here are ranked by streams. The original workbook opportunity shortlist in Growth Opportunities uses its own prioritisation and commercial rationale.")


def cohort(artists, attribution="first_listed"):
    selected = artists[artists["selected_top5"]]
    order = selected[selected["attribution"].eq("first_listed")].sort_values("international_selection_rank")["artist"]
    frame = selected[selected["attribution"].eq(attribution)].set_index("artist")
    return frame.reindex(order).reset_index()


def artist_performance(observations, layout, kpi_grid, country_names):
    pack = load("artists", "popularity")
    if pack is None:
        return
    artists, popularity = pack
    st.subheader("Restricted-sample artist performance")
    st.caption(FIXED_SCOPE)
    mode = st.radio("Artist credit attribution", ["First-listed artist", "Individual credited artists"],
                    horizontal=True, key="phase3-attribution")
    first = mode == "First-listed artist"
    attribution = "first_listed" if first else "individual_credited"
    frame = cohort(artists, attribution)
    st.caption("The five artists stay fixed in the lead-credit shortlist order. Individual credit counts each collaborator's chart exposure and divides each observation's streams equally across its credits. These allocations are unrelated to royalties.")
    if not first:
        sensitivity = artists.loc[artists.attribution.eq(attribution)].nsmallest(5, "international_selection_rank")
        st.write("All-candidate top five under individual credit: " + ", ".join(sensitivity.artist))
    focus = st.selectbox("Artist for KPI cards and country profile", frame["artist"].tolist(), key="phase3-artist")
    record = frame.set_index("artist").loc[focus]
    stem = focus.lower().replace(" ", "-")
    portrait = RUNTIME_DIR / "assets" / "phase3" / f"{stem}.jpg"
    credit = None
    if stem in PORTRAITS:
        portrait, credit = replacement_portrait(stem)
    if focus == "Tems":
        portrait = RUNTIME_DIR / "assets" / "afrobeats_legends" / "tems.jpg"
        credit = "[Patrick Cristiano](https://commons.wikimedia.org/wiki/File:Tems_in_2025.jpg) · [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)"
    if portrait.is_file():
        with st.container(key="commercial-artist-portrait"):
            st.image(str(portrait), width=160, alt=f"Portrait of {focus}")
    st.markdown(f"### {focus}")
    profile = popularity.loc[popularity.artist.eq(focus), "official_profile_url"].iloc[0]
    if credit:
        st.caption(f"Photo by {credit}. [Spotify artist profile]({profile})")
    elif focus == "DopeNation":
        st.caption(f"Original local portrait · publication permission pending. [Spotify artist profile]({profile})")
    kpi_grid([
        (metric, f"{record[field]:,.1f}".removesuffix(".0") if pd.notna(record[field]) else "Unavailable",
         "Full benchmark", "◈") for metric, field in ARTIST_METRICS.items()
    ], columns=3)
    home = country_names.get(record.home_market, {"gh": "Ghana"}.get(record.home_market, "Unassigned"))
    st.caption(f"Assigned home chart: {home}. Domestic chart coverage: {'available' if record.home_market_covered else 'unavailable'}.")
    metric = st.selectbox("Five-artist comparison metric", list(ARTIST_METRICS), key="phase3-artist-metric")
    field = ARTIST_METRICS[metric]
    fig = px.bar(frame, x=field, y="artist", color="artist", orientation="h",
                 color_discrete_map=ARTIST_COLORS, labels={field: metric, "artist": "Artist"},
                 hover_data={"international_selection_rank": True})
    fig.update_yaxes(categoryorder="array", categoryarray=frame.artist.tolist()[::-1])
    fig.update_traces(showlegend=False)
    draw(fig, layout, "phase3-artist-comparison", f"Compare the five selected artists by {metric.lower()}.")
    st.caption("Tyla leads the first-listed shortlist on foreign reach, GIMS leads on number of selected chart dates with appearances, and Aya Nakamura records the strongest mean and median rank among these five.")
    table(frame[["artist", *ARTIST_METRICS.values()]].rename(columns={v: k for k, v in ARTIST_METRICS.items()}),
          "All seven comparison measures for the fixed group of five selected artists.")
    st.markdown(f"### {focus}'s foreign country charts")
    st.caption("This country drill-down responds to the sidebar date and market filters. The benchmark above uses all 37 selected chart dates.")
    credits = observations["artists"].str.split(" | ", regex=False)
    owned = credits.str[0].eq(focus) if first else credits.map(lambda names: focus in names)
    foreign = observations.loc[owned & ~observations.cc.str.lower().isin(["global", record.home_market])].copy()
    if foreign.empty:
        st.info("No foreign chart observations for this artist under the current filters.")
        return
    foreign["attributed_streams"] = foreign["streams_sum"]
    if not first:
        foreign["attributed_streams"] = foreign["streams_sum"] / credits.loc[foreign.index].str.len()
    geo = foreign.groupby("market_name", as_index=False).agg(
        attributed_streams=("attributed_streams", "sum"), appearances=("week_end", "size"),
        snapshot_weeks=("week_end", "nunique"))
    fig = px.choropleth(geo, locations="market_name", locationmode="country names",
                        color="attributed_streams", hover_name="market_name",
                        hover_data=["appearances", "snapshot_weeks"],
                        labels={"attributed_streams": "Attributed streams", "snapshot_weeks": "Selected chart dates with appearances"}, color_continuous_scale="Purples")
    fig.update_geos(bgcolor="rgba(0,0,0,0)", showcountries=True, showframe=False)
    draw(fig, layout, "phase3-artist-geography", f"{focus}'s foreign chart stream distribution.")
    table(geo.sort_values("attributed_streams", ascending=False), "Country totals and coverage for the selected artist.")


def popularity_view(layout):
    pack = load("artists", "popularity", "sources")
    if pack is None:
        return
    artists, audience, sources = pack
    st.subheader("Popularity vs streaming performance")
    st.caption(FIXED_SCOPE)
    choice = st.selectbox("Popularity measure", list(POPULARITY), key="phase3-popularity")
    observed = audience.loc[audience.metric.eq(POPULARITY[choice])]
    frame = cohort(artists).merge(observed, on="artist", validate="one_to_one").merge(
        sources[["source_id", "source_url"]], on="source_id", how="left", validate="many_to_one")
    stream = "international_attributed_streams"
    frame["value"] = pd.to_numeric(frame["value"], errors="coerce")
    complete = frame.dropna(subset=["value", stream]).copy()
    complete["Popularity rank"] = complete["value"].rank(ascending=False, method="min")
    complete["Foreign stream rank"] = complete[stream].rank(ascending=False, method="min")
    coefficient = complete["value"].rank().corr(complete[stream].rank()) if len(complete) >= 2 else float("nan")
    st.metric("Spearman rank correlation", f"{coefficient:+.2f}" if pd.notna(coefficient) else "Unavailable")
    st.caption(f"{len(complete)} of five artists have paired values. The historical benchmark covers 4 January 2024 to 8 October 2026. Audience figures were collected on 3 December 2026, with observation dates shown below.")
    if not complete.empty:
        fig = px.scatter(complete, x="value", y=stream, color="artist", hover_name="artist",
                         hover_data=["observed_date", "reporting_scope"], color_discrete_map=ARTIST_COLORS,
                         labels={"value": choice, stream: "Historical foreign chart streams", "artist": "Artist"})
        fig.update_traces(marker_size=15)
        draw(fig, layout, "phase3-popularity-scatter", f"Dated {choice.lower()} compared with historical foreign streams.")
        audience_leader = complete.loc[complete["value"].idxmax(), "artist"]
        stream_leader = complete.loc[complete[stream].idxmax(), "artist"]
        st.caption(f"{audience_leader} leads this audience measure, while {stream_leader} leads historical foreign streams among the paired artists. "
                   "Spearman compares ordering. The five observations have different reporting periods, chart coverage and catalogue coverage.")
    table(frame.merge(complete[["artist", "Popularity rank", "Foreign stream rank"]], on="artist", how="left")[
        ["artist", "value", "observed_date", "collection_date", "Popularity rank", "Foreign stream rank", "source_url"]],
        "Audience values, dates, popularity ranks, historical stream ranks and evidence links.")


def commercial():
    pack = load("activities", "revenue", "sources")
    if pack is None:
        return
    activities, revenue, sources = pack
    st.subheader("Revenue and commercial opportunities")
    st.caption("Documented external evidence · Each record carries its own reporting period. Sidebar chart filters do not apply.")
    names = st.multiselect("Artists", list(ARTIST_COLORS), default=list(ARTIST_COLORS), key="phase3-commercial-artists")
    categories = st.multiselect("Commercial activity categories", sorted(activities.activity_type.unique()),
                                key="phase3-commercial-types", placeholder="All activity categories")
    activities = activities[activities.artist.isin(names)]
    if categories:
        activities = activities[activities.activity_type.isin(categories)]
    st.markdown("### Evidence-based monetisation matrix")
    if activities.empty:
        st.info("No commercial activities match the selected artists and categories.")
    else:
        evidence = activities.merge(sources[["source_id", "source_url"]], on="source_id", how="left", validate="many_to_one")
        table(evidence.drop(columns=["source_id"]), "Commercial activities by artist, category, market, evidence status and source.")
    st.markdown("### Reported ticket gross and disclosure gaps")
    show_missing = st.toggle("Include Not Disclosed financial records", key="phase3-disclosure")
    revenue = revenue[revenue.artist.isin(names)]
    if not show_missing:
        revenue = revenue[revenue.status.eq("Reported")]
    if revenue.empty:
        st.info("No verified gross is available for the current selection. Undisclosed values can be viewed with the disclosure toggle.")
    else:
        revenue = revenue.merge(sources[["source_id", "source_url"]], on="source_id", how="left", validate="many_to_one")
        table(revenue.drop(columns=["source_id"]), "Box-office evidence with original currencies, reporting periods and sources.")
    st.caption("Concert gross is reported ticket revenue before expenses and contractual distributions. The records cover different engagements, currencies and periods. The evidence does not establish comparable artist earnings. Not Disclosed means the reviewed sources did not supply a qualifying figure.")
    st.write("Emerging teams can test ticket intent before booking, build a sponsor pitch around verified audience fit, and confirm master and composition permissions before pitching licensing. Distributors, publishers and touring partners can support these activities under different commercial terms.")


def strategy():
    st.subheader("Strategic recommendations")
    table(pd.DataFrame([
        ("Tyla", "Wide foreign chart exposure", "Test geographically targeted promotion and measure conversion to fan sign-ups before expanding tour commitments."),
        ("GIMS", "Persistent presence and concentration in France and Belgium", "Validate demand by city with local promoters, and use venue history to set realistic capacity and budgets."),
        ("Tems", "Current listener lead with fewer matched foreign chart markets", "Combine catalogue campaigns with time-aligned platform and city-level evidence before committing to a new market."),
        ("Aya Nakamura", "Strong peak positioning across a narrower observed footprint", "Build campaigns around strong releases and test partnerships or sync placements where rights can be cleared."),
        ("DopeNation", "A narrow observed matched catalogue and documented distribution campaign", "Test follow-up releases and independent audience development. Collect Ghana data before drawing domestic comparisons."),
    ], columns=["Case study", "Observed evidence", "Strategy to test"]), "Five artist case studies linked to proposed actions.")
    st.write("Before treating a market as commercially viable, compare audience retention, ticket conversion, engagement costs and rights terms. Use a commercial pilot to test the decision.")


def growth():
    st.subheader("Commercial hypotheses from the new market evidence")
    st.write("France and Belgium show strong concentration around GIMS, so validate artist-specific demand before generalising to the genre. Nigeria shows the broadest matched catalogue among the leading stream markets, which supports testing multi-artist campaigns. In the United Kingdom, pair chart evidence with diaspora event and audience data. In South Africa, investigate local demand across more releases before generalising from Tyla's footprint.")
    st.caption("These are proposed tests. The workbook shortlist and its validated observations appear in the original analysis above.")


def methodology():
    st.subheader("Commercial research methodology and sources")
    st.write("The recovered CSV and workbook reconciled across 939 observations, including nine Global Chart observations kept outside geography. Spotify reports chart-eligible weekly streams. These totals describe chart visibility within the sample and cannot establish unique listeners or track royalties.")
    st.write("International reach is the count of observed country charts outside the assigned home market. The shortlist ranks first-listed credit by reach, appearances and streams. Individual credits share each row's stream allocation equally. Chart persistence counts distinct sampled dates, and mean and median positions use each matched observation's best rank.")
    st.write("Popularity uses dated profiles and public platform figures, separate from the historical chart panel. Spearman correlates the ranks of available artist pairs. Box-office gross, attendance and other commercial activity use the source's own coverage and dates.")
    pack = load("sources")
    if pack:
        sources, = pack
        table(sources, "Research source register with publication, collection and reporting dates.")
    for name, label in [("data_dictionary.md", "Commercial research data dictionary"),
                        ("methodology_and_limitations.md", "Commercial findings, methodology and limitations")]:
        path = RESEARCH / name
        if path.is_file():
            st.download_button(label, path.read_text(encoding="utf-8"), file_name=name, mime="text/markdown",
                               key=f"phase3-download-{name}")
