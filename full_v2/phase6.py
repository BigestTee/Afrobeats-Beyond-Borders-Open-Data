"""Industry benchmark views for the existing Streamlit dashboard."""

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from phase3 import RUNTIME_DIR, draw, table as full_table
from portrait_credits import replacement_portrait
from presentation import ARTIST_COLORS as COLORS
from presentation import (
    ARTIST_SYMBOLS, CHART_MARKET_SHARE, CHART_SHARE_NOTE, CYAN, EARLIER_PERIOD,
    GOLD, PALETTE, PERIOD_NAMES, PURPLE, RECENT_PERIOD, artist_label, compact,
)


DATA = RUNTIME_DIR / "data" / "industry_benchmark"
ORDER = list(COLORS)
PANEL = "37 balanced country-chart dates, 4 January 2024 to 8 October 2026"
BENCHMARK = "Spotify's worldwide Afrobeats ranking released 29 September 2025"
SOURCES = "research_sources"
PROFILE_METRICS = {
    "Spotify monthly listeners": "spotify_monthly_listeners",
    "Spotify followers": "spotify_followers",
    "YouTube subscribers": "youtube_subscribers",
    "YouTube channel views": "youtube_channel_views",
}
STREAM_METRICS = {
    "Lifetime Spotify streams": "lifetime_streams",
    "Reported 2025 Spotify streams": "annual_streams",
    "Streams added in 31 days": "accrual_31d",
    "Catalogue growth (%)": "growth_pct_of_starting_bank",
    **PROFILE_METRICS,
    "Foreign country charts": "markets",
    "Foreign chart streams": "attributed_chart_streams",
    "Foreign chart appearances": "appearances",
    "Selected chart dates with appearances": "snapshot_weeks",
    "Mean foreign chart rank": "mean_rank",
    "Median foreign chart rank": "median_rank",
    "Distinct foreign chart tracks": "tracks",
}
TRADING = [
    ("Burna Boy", "Broadest any-credit chart reach and documented French touring", "Test city-level ticket conversion before choosing a venue. Use local promoter data and vary capacity by city."),
    ("Rema", "Widest first-listed foreign reach in the panel", "Test locally targeted promotion and a co-release that matches the audience. Measure retention after the release cycle."),
    ("Wizkid", "Largest lifetime catalogue and persistent shared-credit exposure", "Use collaboration campaigns to acquire listeners and track which listeners return for a solo release."),
    ("Asake", "Highest 31-day growth relative to his opening catalogue", "Validate newer audience locations before routing shows. Test short-form discovery, mailing-list signups and presales."),
    ("Ayra Starr", "Documented brand, publishing and merchandise activity", "Pitch audience-fit brands and clear composition and recording rights before licensing. Pilot merchandise with small runs."),
]


@st.cache_data(show_spinner=False, max_entries=64)
def read_file(path, modified):
    return pd.read_csv(path)


def load(*names):
    frames = {}
    try:
        for name in names:
            path = DATA / f"{name}.csv"
            frames[name] = read_file(path, path.stat().st_mtime_ns)
    except (OSError, pd.errors.ParserError, pd.errors.EmptyDataError):
        st.warning("An industry benchmark export is missing or unreadable. Restore the file in data/industry_benchmark.")
        return None
    return frames


def cite(frame, sources):
    return frame.merge(sources[["source_id", "source_url"]], how="left", on="source_id",
                       validate="many_to_one").drop(columns="source_id")


def introduction():
    st.subheader("How artists earn from international attention")
    st.markdown("**Does greater international popularity create greater opportunities for artists to generate revenue?**")
    st.write("This study follows the path from genre demand to artist chart performance, then checks what commercial evidence is available for the same five artists.")
    channels = [
        ("headphones", "Streaming royalties",
         "Spotify pays rightsholders by **streamshare**: their share of eligible streams in a market that month. "
         "Labels, distributors and publishing partners pass payments to artists and songwriters under their agreements."),
        ("confirmation_number", "Concerts and touring",
         "Promoters pay an agreed fee, a share of ticket sales, or both. Venue and production costs and the deal terms determine what the artist takes home."),
        ("handshake", "Brand endorsements",
         "Brands pay for campaigns, appearances or ambassador work under negotiated agreements. Public announcements often leave fees undisclosed."),
        ("smart_display", "YouTube monetisation",
         "Eligible partners can share ad, Premium and fan-funding revenue. "
         "Payments generally come through AdSense for YouTube. Some public views generate no income."),
        ("library_music", "Publishing and licensing",
         "Publishers and collection societies distribute royalties to songwriters and other rightsholders. "
         "Placing music in a film, game or ad can require licensing both the composition and the recording."),
        ("shopping_bag", "Merchandise",
         "Artists sell merchandise online and at shows. Earnings depend on the sales agreement and costs such as production, fulfilment and venue commissions."),
    ]
    with st.container(key="intro-revenue-model"):
        for start in range(0, len(channels), 3):
            columns = st.columns(3, gap="small")
            for index, (column, (icon, title, detail)) in enumerate(zip(columns, channels[start:start + 3]), start):
                with column, st.container(border=True, height="stretch", key=f"intro-revenue-{icon}"):
                    accent = PALETTE[index]
                    st.markdown(f'**:color[:material/{icon}:]{{foreground="{accent}"}} {title}**')
                    st.markdown(detail)
    st.caption("Streams and public views are audience measures. Neither platform pays artists a universal fixed rate per play.")
    st.caption("[Spotify royalties guide](https://artists.spotify.com/en/royalties-guide) · [YouTube partner earnings](https://support.google.com/youtube/answer/72902) · [YouTube monetised playbacks](https://support.google.com/youtube/answer/9314357)")


def industry_overview(kpis):
    st.subheader("Worldwide Afrobeats industry evidence")
    data = load("global_afrobeats_consumption", "regional_streaming_trends", SOURCES)
    if data is None:
        return
    world = data["global_afrobeats_consumption"]
    streams = world.loc[world.metric.eq("Afrobeats Spotify streams")].iloc[0]
    growth = world.loc[world.metric.eq("Afrobeats streams growth multiple")].iloc[0]
    leading = world.loc[world.metric.eq("Named among biggest Afrobeats consumers"), "market"].tolist()
    kpis([
        ("Spotify Afrobeats streams", f">{streams.value / 1e9:.0f} billion", streams.reporting_period, "◈"),
        ("Growth in Spotify genre streams", f"{growth.value:.0f}×", growth.reporting_period, "↗"),
        ("Major consumers named", str(len(leading)), "Spotify’s June 2023 disclosure", "◎"),
    ], columns=3)
    st.write("Spotify names " + ", ".join(leading[:-1]) + " and " + leading[-1] +
             " as major consumers. This disclosure gives neither ordinal ranks nor country stream totals.")
    st.markdown("**What each dataset measures**")
    st.write("Spotify’s industry figures describe worldwide genre consumption. The research workbook follows United Kingdom chart-validated song and artist matches. The benchmark panel follows five artists across the recovered Spotify Top 200 charts. The three populations have separate totals and reporting periods.")
    with st.expander("Worldwide and regional industry observations"):
        full_table(cite(world, data[SOURCES]), "Worldwide, country and dated genre measurements from Spotify.")
        full_table(cite(data["regional_streaming_trends"], data[SOURCES]), "Regional genre evidence and data gaps.")


def leading_countries(markets, layout):
    st.subheader("Leading countries")
    scope = st.radio("Countries to rank", ["All Countries", "International Markets Only"],
                     horizontal=True, key="industry-country-scope")
    international = scope == "International Markets Only"
    candidates = markets.loc[markets.cc.ne("ng")] if international else markets
    leaders = candidates.sort_values(["matched_chart_streams", "market_name"],
                                     ascending=[False, True]).head(5)
    labels = {"matched_chart_streams": "Recorded chart streams", "market_name": "Country"}
    fig = px.bar(leaders, x="matched_chart_streams", y="market_name", color="market_name",
                 orientation="h", labels=labels, color_discrete_sequence=PALETTE,
                 hover_data={"matched_chart_streams": ":,.0f", "market_name": False})
    fig.update_yaxes(categoryorder="array", categoryarray=leaders.market_name.tolist()[::-1], title_text="")
    fig.update_xaxes(rangemode="tozero")
    fig.update_traces(showlegend=False)
    draw(fig, layout, "industry-leading-countries", f"Five leading markets by recorded chart streams. {scope}.")
    leader = leaders.iloc[0]
    if international:
        st.caption(f"{leader.market_name} led outside Nigeria with {leader.matched_chart_streams:,} recorded chart streams. "
                   "Use the rankings to shortlist countries for audience research and promotion tests. "
                   "They measure performance for these five artists on the sampled chart dates.")
    else:
        share = leader.matched_chart_streams / markets.matched_chart_streams.sum()
        st.caption(f"{leader.market_name} contributed {share:.1%} of the recorded streams for these five artists "
                   "across the countries covered. Select International Markets Only to compare demand outside Nigeria.")


def benchmark_map(markets, layout):
    st.subheader("Where the benchmark artists charted")
    metric = st.radio("Benchmark map metric", ["Reported chart streams", CHART_MARKET_SHARE],
                      horizontal=True, key="industry-map-metric")
    exclude_nigeria = st.checkbox("Exclude Nigeria from the colour scale", key="industry-map-exclude-nigeria")
    share = metric == CHART_MARKET_SHARE
    field = "share_of_covered_top200_pct" if share else "matched_chart_streams"
    observed = markets.loc[markets.cohort_chart_appearances.gt(0)]
    no_observations = markets.loc[markets.cohort_chart_appearances.eq(0)]
    excluded = observed.loc[observed.cc.eq("ng")] if exclude_nigeria else observed.iloc[:0]
    plotted = observed.drop(index=excluded.index)
    value_format = "%{z:.2f}%" if share else "%{z:,.0f}"

    fig = go.Figure(go.Choropleth(
        locations=plotted.market_name, locationmode="country names", z=plotted[field],
        customdata=plotted[["matched_chart_streams", "cohort_chart_appearances"]],
        coloraxis="coloraxis",
        hovertemplate=f"<b>%{{location}}</b><br>{metric}: {value_format}"
                      + ("<br>Recorded chart streams: %{customdata[0]:,.0f}" if share else "")
                      + "<br>Chart appearances: %{customdata[1]:,d}<extra></extra>",
    ))
    for rows, color, status in (
        (no_observations, "#8491A7", "Covered country · no qualifying observations"),
        (excluded, GOLD, "Nigeria · excluded from the colour scale"),
    ):
        if not rows.empty:
            fig.add_trace(go.Choropleth(
                locations=rows.market_name, locationmode="country names", z=[0] * len(rows),
                zmin=0, zmax=1, colorscale=[[0, color], [1, color]], showscale=False,
                customdata=rows[["matched_chart_streams", "share_of_covered_top200_pct"]],
                hovertemplate=f"<b>%{{location}}</b><br>{status}"
                              "<br>Recorded chart streams: %{customdata[0]:,.0f}"
                              "<br>Chart Market Share: %{customdata[1]:.2f}%<extra></extra>",
            ))
    fig.update_layout(coloraxis=dict(
        colorscale=["#385DB5", "#478BFF", CYAN], cmin=0,
        colorbar=dict(title=CHART_MARKET_SHARE if share else "Recorded chart streams",
                      ticksuffix="%" if share else "", tickformat=".2~s" if not share else ".2~f"),
    ))
    fig.update_geos(bgcolor="rgba(0,0,0,0)", showcountries=True, showframe=False)
    draw(fig, layout, "industry-benchmark-map", f"{metric} by country for the five-artist benchmark.")
    legend = "**Blue to cyan** shows lower to higher values. **Light grey** means the country was covered and had no qualifying observations. **Dark slate** means the country was outside the study coverage."
    if exclude_nigeria:
        legend += " **Gold** identifies Nigeria, whose figures remain visible in the tooltip."
    st.markdown(legend)
    st.caption("Use the map to shortlist covered countries for audience research. Compare the chart volume and the share before investing in promotion.")
    if share:
        st.caption("This percentage is the five artists’ share of all Spotify Top 200 streams recorded in a "
                   "covered country on the 37 selected chart dates. For example, 1% means one in every 100 covered chart streams.")
    else:
        st.caption("This measure adds the recorded streams for the five artists’ qualifying tracks in each country "
                   "on the selected chart dates. Repeated records were removed, so a shared track counts once per country and date.")


def geography(layout, kpis):
    st.subheader("Global performance at a glance")
    data = load("benchmark_country_market_performance", "benchmark_regional_chart_trends")
    if data is None:
        return
    markets = data["benchmark_country_market_performance"]
    regions = data["benchmark_regional_chart_trends"]
    full_panel = regions.loc[regions.window.eq("full balanced panel")].nlargest(2, "cohort_chart_streams")
    leader, runner_up = list(full_panel.itertuples(index=False))
    country = markets.loc[markets.matched_chart_streams.idxmax()]
    total = int(markets.matched_chart_streams.sum())
    start = pd.Timestamp(leader.start)
    end = pd.Timestamp(leader.end)
    st.markdown("**Selected artists:** " + ", ".join(ORDER[:-1]) + " and " + ORDER[-1] + ".")
    kpis([
        ("Recorded chart streams", compact(total), f"{total:,} across {len(markets)} covered countries", "◈"),
        ("Leading country", country.market_name, f"{int(country.matched_chart_streams):,} recorded streams", "◎"),
        ("Leading region", leader.region, f"{int(leader.cohort_chart_streams):,} recorded streams", "▤"),
        ("Study period", f"{start.year}–{end.year}", f"{start.day} {start:%b} {start.year} to {end.day} {end:%b} {end.year} · {leader.snapshots} chart dates", "◷"),
    ], columns=4)
    st.caption("These figures cover the five selected artists’ qualifying tracks on Spotify Top 200 country charts. "
               "The worldwide genre figures on Overview count a broader audience. Global Chart is separate. "
               "The sidebar date and country filters do not change this benchmark.")
    leading_countries(markets, layout)
    benchmark_map(markets, layout)
    st.subheader("How regions changed over time")
    choice = st.radio("Regional chart measure", ["Reported chart streams", CHART_MARKET_SHARE],
                      horizontal=True, key="industry-region-metric")
    field = "cohort_chart_streams" if choice == "Reported chart streams" else "share_of_covered_top200_pct"
    windows = regions[regions.window.ne("full balanced panel")].copy()
    windows["window"] = windows.window.replace(PERIOD_NAMES)
    periods = windows.drop_duplicates("window").set_index("window")
    earlier, recent = periods.loc[EARLIER_PERIOD], periods.loc[RECENT_PERIOD]
    def period_dates(row):
        return f"{pd.Timestamp(row.start):%d %b %Y} to {pd.Timestamp(row.end):%d %b %Y}"
    st.caption(f"Earlier Period: {period_dates(earlier)} · Recent Period: {period_dates(recent)}. "
               f"Each period uses {earlier.snapshots} selected chart dates.")
    fig = px.bar(windows, x="region", y=field, color="window", barmode="group",
                 color_discrete_sequence=[PURPLE, CYAN],
                 labels={field: choice, "window": "Period", "region": "Region"},
                 hover_data={field: ":.2f" if choice == CHART_MARKET_SHARE else ":,.0f", "start": True, "end": True, "covered_countries": True, "observed_countries": True})
    fig.update_xaxes(title_text="")
    if choice == CHART_MARKET_SHARE:
        fig.update_yaxes(ticksuffix="%")
    draw(fig, layout, "industry-region-trend", "Earlier and Recent Periods by region.")
    st.caption(f"{leader.region} led the covered regions with {compact(leader.cohort_chart_streams)} recorded chart streams for the selected five artists "
               f"across the full panel, followed by {runner_up.region} with {compact(runner_up.cohort_chart_streams)}. "
               "The regional totals include domestic Nigeria and depend on which countries the panel covers.")
    if choice == "Reported chart streams":
        st.caption("Recorded chart streams rose in Europe and fell in South America. That can guide where to test promotion with a small budget before scaling.")
    else:
        st.caption(CHART_SHARE_NOTE + " Here the comparison combines the covered countries in each region.")
    st.caption("Africa covers Nigeria and South Africa. Zero in Asia means the covered charts recorded no qualifying tracks from the five artists.")
    with st.expander("Regional and country comparison tables"):
        full_table(regions.drop(columns="source_id"), "Coverage, sampled dates and denominators by region.")
        full_table(markets.drop(columns=["cc", "source_id"]), "All 37 covered country charts.")


def country_context():
    st.subheader("How the five leading countries compare")
    data = load("benchmark_country_market_performance")
    if data is None:
        return
    leading = data["benchmark_country_market_performance"].nlargest(5, "matched_chart_streams")
    st.write("Nigeria led in recorded streams. The United States led outside Nigeria, while the five artists "
             "accounted for a larger share of the covered chart in the United Kingdom than in the United States. "
             "That gives a team two different signals when deciding where to test promotion.")
    headline = leading[["market_name", "matched_chart_streams", "share_of_covered_top200_pct"]].copy()
    headline["matched_chart_streams"] = headline.matched_chart_streams.map(compact)
    headline["share_of_covered_top200_pct"] = headline.share_of_covered_top200_pct.map("{:.2f}%".format)
    full_table(headline.rename(columns={"market_name": "Country", "matched_chart_streams": "Recorded chart streams",
                                       "share_of_covered_top200_pct": CHART_MARKET_SHARE}),
               "Five leading countries with recorded streams and share of the covered country chart.")
    st.caption(CHART_SHARE_NOTE + " Data coverage: 37 chart dates from 4 January 2024 to 8 October 2026. Expand the track counts for exact stream totals.")
    with st.expander("Leading-country track counts and chart appearances"):
        full_table(leading[["market_name", "region", "cohort_tracks", "cohort_chart_appearances",
                            "matched_chart_streams", "share_of_covered_top200_pct"]],
                   "Five leading benchmark markets with volume, catalogue breadth and concentration.")


def metric_inputs(data, attribution):
    chart = data["artist_chart_performance"]
    foreign = chart[(chart.panel == "balanced 37 country dates") &
                    (chart.scope == "Foreign country charts") &
                    (chart.attribution == attribution)].set_index("artist")
    audience = data["artist_audience_metrics"].pivot(index="artist", columns="metric", values="value")
    annual = data["artist_annual_streams"]
    frame = foreign.join(data["artist_catalogue_growth"].set_index("artist")[[
        "lifetime_streams", "accrual_31d", "growth_pct_of_starting_bank"]]).join(audience)
    frame = frame.join(annual[annual.year.eq(2025)].set_index("artist").value.rename("annual_streams"))
    return frame.reindex(ORDER).reset_index()


def compare_artists(layout):
    st.subheader("Top five international Afrobeats artists")
    data = load("global_artist_rankings", "artist_chart_performance", "artist_catalogue_growth",
                "artist_audience_metrics", "artist_annual_streams", "artist_chart_observations",
                "artist_international_chart_tracks", "benchmark_country_market_performance", SOURCES)
    if data is None:
        return
    ranking = data["global_artist_rankings"].sort_values("benchmark_rank")
    st.write("The five artists come from Spotify’s worldwide Afrobeats ranking released on 29 September 2025. "
             "The cards compare how many Spotify streams each artist had accumulated by 11 November 2026.")
    with st.expander("How the five artists were selected"):
        st.caption(f"The benchmark uses {BENCHMARK}, as reported by Pulse Nigeria and The Guardian Nigeria. "
                   "The exact 2025 counting cut-off was undisclosed. The research found no comparable public worldwide ranking for 2026.")
    editions = cite(ranking, data[SOURCES])
    lifetime = data["artist_catalogue_growth"].set_index("artist").lifetime_streams
    with st.container(horizontal=True, gap="small", key="benchmark-portraits"):
        for row in editions.itertuples(index=False):
            stem = row.artist.lower().replace(" ", "-")
            with st.container(border=True, key=f"benchmark-portrait-{stem}"):
                if row.artist == "Burna Boy":
                    portrait = RUNTIME_DIR / "assets" / "afrobeats_legends" / f"{stem}.jpg"
                    credit = "[Ameyaw Debrah](https://commons.wikimedia.org/wiki/File:Burna_Boy.jpg) · [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/)"
                elif row.artist == "Wizkid":
                    portrait = RUNTIME_DIR / "assets" / "afrobeats_legends" / f"{stem}.jpg"
                    credit = "[Muhammed Amine Benloulou](https://commons.wikimedia.org/wiki/File:Wizkid_in_Canex_-_Algiers_2025_(cropped).jpg) · [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)"
                else:
                    portrait, credit = replacement_portrait(stem)
                if portrait.is_file():
                    st.image(str(portrait), width="stretch", alt=f"Portrait of {row.artist}")
                artist_label(row.artist, row.benchmark_rank)
                streams = lifetime.get(row.artist)
                st.metric("Streams", compact(streams) if pd.notna(streams) else "Unavailable")
                st.caption(f"Photo by {credit}. [Spotify profile](https://open.spotify.com/artist/{row.spotify_artist_id})")
    st.caption(f"Cards show lifetime Spotify streams observed 11 November 2026. [Ranking release report]({editions.source_url.iloc[0]})")
    attribution = st.radio("Foreign chart attribution", ["any credit", "first listed"],
                           format_func=lambda x: "Any credited artist" if x == "any credit" else "First-listed artist",
                           horizontal=True, key="industry-attribution")
    st.caption("For charts outside Nigeria, choose whether shared songs count for every credited artist or only the first name listed.")
    with st.expander("How shared songs and reporting dates are counted"):
        st.write("The any-credit method splits each track’s streams equally across all credited artists. "
                 "The first-listed method assigns the streams to the first name. These allocations describe chart performance.")
        st.caption(f"Foreign chart metrics use {PANEL}. Lifetime counters are from 11 November 2026. "
                   "Catalogue change covers 11 October to 11 November 2026. The growth percentage divides streams added "
                   "during that month by the lifetime total at the start. Worldwide 2025 totals come from secondary reporting. "
                   "Audience evidence has individual collection dates.")
    frame = metric_inputs(data, attribution)
    choice = st.selectbox("Benchmark artist comparison metric", list(STREAM_METRICS), key="industry-artist-metric")
    col = STREAM_METRICS[choice]
    plotted = frame.dropna(subset=[col])
    if plotted.empty:
        st.info("No qualifying values are available for this comparison.")
    else:
        fig = px.bar(plotted, x=col, y="artist", color="artist", orientation="h",
                     color_discrete_map=COLORS, labels={col: choice, "artist": "Benchmark artist"},
                     hover_data={col: ":,.2f" if col == "growth_pct_of_starting_bank" or "rank" in col else ":,.0f"})
        fig.update_yaxes(categoryorder="array", categoryarray=ORDER[::-1])
        fig.update_traces(showlegend=False)
        draw(fig, layout, "industry-artist-comparison", f"Compare the fixed five benchmark artists by {choice.lower()}.")
    leaders = frame.set_index("artist")
    st.caption(f"Wizkid leads lifetime streams at {leaders.at['Wizkid', 'lifetime_streams'] / 1e9:.2f} billion. "
               f"Burna Boy gained {leaders.at['Burna Boy', 'accrual_31d'] / 1e6:.1f} million in 31 days. "
               f"Asake grew {leaders.at['Asake', 'growth_pct_of_starting_bank']:.2f}% relative to his opening catalogue total.")
    if attribution == "any credit":
        st.caption(f"Burna Boy reached {leaders.at['Burna Boy', 'markets']:,} foreign country charts. "
                   f"Wizkid appeared abroad on all {leaders.at['Wizkid', 'snapshot_weeks']:,} balanced dates under any credit.")
    else:
        st.caption(f"Rema led first-listed reach across {leaders.at['Rema', 'markets']:,} foreign country charts.")
    st.caption(f"Charts outside Nigeria use {PANEL}. "
               "Use country reach to shortlist markets, then look at chart streams and appearances to decide where to test promotion.")
    with st.expander("Full comparison table for charts outside Nigeria"):
        chart_cols = {label: field for label, field in STREAM_METRICS.items() if field in
                      {"markets", "attributed_chart_streams", "appearances", "snapshot_weeks", "mean_rank", "median_rank", "tracks"}}
        full_table(frame[["artist", *chart_cols.values()]].rename(columns={v: k for k, v in chart_cols.items()}),
                   "Foreign chart reach, streams, appearances, positions and persistence by artist.")

    with st.expander("Lifetime, annual, catalogue growth and audience source tables"):
        full_table(cite(data["artist_catalogue_growth"], data[SOURCES]), "Lifetime streams and opening-bank catalogue growth.")
        full_table(cite(data["artist_annual_streams"], data[SOURCES]), "Annual stream observations and unavailable periods.")
        full_table(cite(data["artist_audience_metrics"], data[SOURCES]), "Dated audience metrics and collection limitations.")

    dates = balanced_dates()
    observations = data["artist_chart_observations"]
    foreign = observations[observations.week_end.isin(dates) & ~observations.cc.isin(["ng", "global"])]
    if attribution == "first listed":
        foreign = foreign[foreign.credit_position.eq(1)]
    with st.expander("Compare artist reach across regions"):
        regional_reach(foreign, data["benchmark_country_market_performance"], layout)
    with st.expander("Explore one artist’s countries, track results and trends"):
        focus = st.selectbox("Artist for foreign country and trend detail", ORDER, key="industry-artist-focus")
        st.markdown(f"#### {focus} across the balanced foreign charts")
        geo = foreign[foreign.artist.eq(focus)]
        value = "reported_streams" if attribution == "first listed" else "fractional_streams"
        if geo.empty:
            st.info("This artist has no qualifying foreign observations under the selected credit rule.")
            return
        country = geo.groupby("market_name", as_index=False).agg(streams=(value, "sum"), appearances=("week_end", "size"))
        fig = px.choropleth(country, locations="market_name", locationmode="country names",
                            color="streams", color_continuous_scale=["#263659", COLORS[focus]],
                            hover_name="market_name", hover_data={"market_name": False, "streams": ":,.0f", "appearances": ":,d"},
                            labels={"streams": "Attributed streams", "appearances": "Appearances"})
        fig.update_geos(bgcolor="rgba(0,0,0,0)", showcountries=True, showframe=False)
        draw(fig, layout, "industry-artist-map", f"{focus}'s weighted foreign chart streams by country.")
        trend = geo.groupby("week_end")[value].sum().reindex(dates, fill_value=0).rename("streams").rename_axis("week_end").reset_index()
        fig = px.line(trend, x="week_end", y="streams", markers=True, color_discrete_sequence=[COLORS[focus]],
                      labels={"week_end": "Selected chart date", "streams": "Attributed foreign chart streams"},
                      hover_data={"streams": ":,.0f"})
        fig.update_traces(line_width=2.8, marker_size=6)
        draw(fig, layout, "industry-artist-trend", f"{focus}'s foreign streams on balanced chart dates.")
        st.caption("Zeros represent no qualifying observation on a covered date. This is historical chart visibility, with no assumption about off-chart demand.")
        with st.expander("Track-level results and leading countries"):
            full_table(country.sort_values("streams", ascending=False), "Foreign chart exposure by country.")
            tracks = data["artist_international_chart_tracks"]
            full_table(tracks.loc[tracks.artist.eq(focus)].drop(columns="track_id"),
                       "Leading any-credit foreign track observations for the focused artist.")



def regional_reach(foreign, markets, layout):
    regions = ["Africa", "Europe", "North America", "South America", "Asia", "Oceania"]
    matched = foreign.merge(markets[["cc", "region"]], on="cc", validate="many_to_one")
    counts = matched.groupby(["region", "artist"]).cc.nunique().unstack(fill_value=0)
    counts = counts.reindex(index=regions, columns=ORDER, fill_value=0)
    axis_labels = [f'<b style="color:{COLORS[artist]}">{artist}</b>' for artist in ORDER]
    fig = go.Figure(go.Heatmap(
        x=ORDER, y=regions, z=counts.to_numpy(), texttemplate="%{z}",
        colorscale=[[0, "#182135"], [.55, "#2A4D79"], [1, "#3B6794"]],
        zmin=0, xgap=3, ygap=3, showscale=False,
        hovertemplate="%{x}<br>%{y}<br>Distinct foreign countries: %{z}<extra></extra>",
    ))
    fig.update_xaxes(tickvals=ORDER, ticktext=axis_labels, tickangle=-55)
    fig.update_yaxes(autorange="reversed")
    draw(fig, layout, "industry-regional-artist-reach", "Distinct foreign country charts reached by each artist and region.")
    st.caption("Each cell counts distinct foreign country charts under the selected credit rule. Zero means no qualifying appearance in covered countries. Nigeria and Global Chart are excluded.")


@st.cache_data(show_spinner=False)
def read_balanced_dates(path, modified):
    source = pd.read_csv(path, usecols=["cc", "week_end"])
    markets = source[source.cc.ne("global")].groupby("week_end").cc.nunique()
    return markets[markets.eq(markets.max())].index.sort_values().tolist()


def balanced_dates():
    path = RUNTIME_DIR / "data" / "spotify_top200_cleaned.csv"
    return read_balanced_dates(path, path.stat().st_mtime_ns)


def popularity_frame(data):
    audience = data["artist_audience_metrics"].query("metric == 'spotify_monthly_listeners'")
    chart = data["artist_chart_performance"].query(
        "panel == 'balanced 37 country dates' and scope == 'Foreign country charts' and attribution == 'any credit'"
    )
    return audience.merge(chart, on="artist", validate="one_to_one").set_index("artist").reindex(ORDER).reset_index()


def popularity(layout):
    st.subheader("Popularity versus historical chart performance")
    data = load("artist_audience_metrics", "artist_chart_performance", SOURCES)
    if data is None:
        return
    frame = popularity_frame(data)
    choices = {"Foreign country reach": "markets", "Fractionally attributed foreign chart streams": "attributed_chart_streams"}
    labels = {"Foreign country reach": "Countries reached outside Nigeria",
              "Fractionally attributed foreign chart streams": "Streams outside Nigeria (shared tracks split)"}
    choice = st.radio("Compare monthly listeners with", list(choices), horizontal=True,
                      format_func=labels.get, key="industry-correlation")
    valid = frame.dropna(subset=["value", choices[choice]]).copy()
    if len(valid) < 2:
        st.info("There are too few paired observations to calculate Spearman correlation.")
        return
    valid["Listener rank"] = valid["value"].rank(ascending=False)
    valid["Chart metric rank"] = valid[choices[choice]].rank(ascending=False)
    rho = valid["Listener rank"].corr(valid["Chart metric rank"])
    st.metric("How closely the rankings agree", f"{rho:+.2f}" if pd.notna(rho) else "Unavailable")
    st.caption("A score of +1 means the two rankings agree exactly. Near zero means little consistent agreement.")
    st.write("Each dot is one artist. Further right means more monthly Spotify listeners. "
             + ("Higher means the artist appeared in more country charts outside Nigeria."
                if choice == "Foreign country reach" else
                "Higher means more chart streams outside Nigeria after splitting shared tracks across their credited artists."))
    st.caption(f"Listener counts were collected on 3 December 2026. The chart history covers {PANEL}.")
    fig = px.scatter(valid, x="value", y=choices[choice], color="artist", hover_name="artist",
                     color_discrete_map=COLORS, symbol="artist", symbol_map=ARTIST_SYMBOLS,
                     category_orders={"artist": ORDER}, labels={"value": "Spotify monthly listeners", choices[choice]: labels[choice]},
                     hover_data={"observed_date": True, "Listener rank": ":.1f", "Chart metric rank": ":.1f",
                                 "value": ":,.0f", choices[choice]: ":,.0f", "artist": False})
    fig.update_traces(marker_size=14, marker_line_width=1.2, marker_line_color="#E7EEFF")
    draw(fig, layout, "industry-popularity-scatter", f"Monthly listeners versus {choice.lower()} for the fixed benchmark.")
    st.markdown("**What this means.** Artists with more monthly listeners generally ranked higher on the selected "
                "historical chart measure. Use both signals when shortlisting markets. Five artists and different "
                "reporting periods limit what this can tell us about cause or earnings.")
    with st.expander("How to read the score and compare artist ranks"):
        st.write("Spearman compares the order of artists on two measures. A value near +1 means the rankings "
                 "mostly agree. Near zero means little consistent agreement. The two measures can rank artists differently.")
        full_table(valid[["artist", "value", "observed_date", "Listener rank", "Chart metric rank"]].rename(
            columns={"value": "Spotify monthly listeners"}), "Rank comparison with audience observation date.")


def commercial():
    st.subheader("How benchmark artists monetise their reach")
    data = load("artist_touring_boxoffice", "artist_brand_partnerships", "artist_revenue_channels", SOURCES)
    if data is None:
        return
    artists = st.multiselect("Benchmark artists for commercial review", ORDER, default=ORDER, key="industry-commercial-artists")
    if not artists:
        st.info("Select at least one benchmark artist to review the evidence.")
        return
    sources = data[SOURCES]
    tours = data["artist_touring_boxoffice"].query("artist in @artists")
    brands = data["artist_brand_partnerships"].query("artist in @artists")
    st.write("Tours and brand deals show two ways these artists turn audience attention into business. "
             "Reported ticket sales measure money taken at the box office before costs. Artist take-home pay is a separate figure.")
    st.caption("Each source record gives its own period. Not Disclosed means the research found no published figure for that item.")
    st.markdown("#### Commercial highlights by artist")
    with st.container(horizontal=True, gap="small", key="benchmark-commercial-highlights"):
        for artist in artists:
            events = tours.loc[tours.artist.eq(artist)]
            partnerships = brands.loc[brands.artist.eq(artist)]
            with st.container(border=True, width="stretch"):
                artist_label(artist)
                if not events.empty:
                    event = events.iloc[0]
                    st.caption("Touring · " + str(event.artist_role))
                    st.write(event.event)
                if not partnerships.empty:
                    st.caption("Brand partnership")
                    st.write(partnerships.iloc[0].counterparty)
                if events.empty and partnerships.empty:
                    st.caption("No touring or brand evidence in the research register.")
    with st.expander("Touring evidence, ticket sales and attendance"):
        st.markdown("#### Touring, tickets and attendance")
        full_table(cite(tours, sources), "Event role, period, original currency, reported gross, ticket sales and attendance.")
        st.caption("Ticket gross belongs to the engagement before costs and settlements. Support slots do not inherit the headliner’s gross. Announcements establish routing only. Not Disclosed means a qualifying figure was unavailable.")

    with st.expander("What each revenue source can tell us"):
        st.markdown("#### Revenue channels and what the evidence can establish")
        channel_guide = [
            ("Streaming", "Chart streams indicate exposure. Royalty payouts depend on rights agreements."),
            ("Touring", "Ticket grosses measure event sales before costs and settlements."),
            ("Brand partnerships", "Public campaigns identify partners. Compensation is often undisclosed."),
            ("YouTube", "Audience figures describe reach. Eligible views and programme terms shape payouts."),
            ("Rights and licensing", "Publishing and master agreements govern who is paid for a use."),
            ("Merchandise", "Public stores establish sales channels. Revenue and margins require sales records."),
        ]
        with st.container(horizontal=True, gap="small"):
            for index, (title, detail) in enumerate(channel_guide):
                with st.container(border=True, width=230):
                    st.markdown(
                        f'<strong class="artist-label" style="--artist-accent:{PALETTE[index]}">{title}</strong>',
                        unsafe_allow_html=True,
                    )
                    st.caption(detail)

    with st.expander("Filter the evidence by revenue channel"):
        st.markdown("#### Commercial channel evidence matrix")
        channels = data["artist_revenue_channels"].query("artist in @artists")
        options = sorted(data["artist_revenue_channels"]["channel"].unique())
        selected = st.multiselect("Commercial channels", options, key="industry-commercial-channel",
                                  placeholder="All documented and unverified channels")
        if selected:
            channels = channels.query("channel in @selected")
        full_table(cite(channels, sources), "Evidence and artist income disclosure by artist and revenue channel.")
        st.caption("Touring and commercial partnerships show different paths to revenue. Reported grosses cover different dates and markets; artist royalties, licensing terms, sponsorship fees and take-home income do not support an earnings comparison.")

    with st.expander("Brand partnership details"):
        full_table(cite(brands, sources), "Documented partnerships, campaign territories, periods and fee disclosure.")


def growth():
    st.subheader("Commercial opportunities to test")
    st.write("Start with a small test before committing to a full tour, campaign or partnership. "
             "The five artists’ country-chart results cover 37 selected dates from January 2024 to October 2026.")
    st.markdown(
        "- **Test live demand in the United States or United Kingdom.** Start with a local promoter and measure presale interest before booking more dates.\n"
        "- **Test local promotion in Spain or Mexico.** A few tracks drove much of the benchmark volume. Track repeat listening and sign-ups as well as streams.\n"
        "- **Track what happens after a collaboration.** Burna Boy and Wizkid reached more country charts when shared credits were included. Agree rights early and check whether new listeners return for the next lead release.\n"
        "- **Test one commercial offer at a time.** Try a small merchandise run, a brand pitch or a licensing opportunity. Use actual sales and costs to judge the result."
    )
    st.caption("The separate workbook shortlist below ranks markets by confirmed song coverage. Use it alongside the five-artist results when choosing where to test.")


def conclusion():
    st.subheader("Conclusion and recommendations")
    st.write("Among the five artists, higher monthly listener counts generally went with stronger historical chart performance outside Nigeria. Use both signals to shortlist markets. Validate ticket demand, sponsorship interest or sales before budgeting for a launch.")
    st.write("Nigeria leads the sampled country charts. The United States and United Kingdom also appear among Spotify’s major markets for the genre. Burna Boy led outside Nigeria when shared tracks were included for every credited artist. Rema led when only the first name counted. Wizkid led lifetime streams. The available financial records cannot establish who earned more.")
    with st.expander("Artist-by-artist evidence and recommendations"):
        full_table(pd.DataFrame(TRADING, columns=["Benchmark artist", "Observed evidence", "Recommendation to test"]),
                   "Five benchmark case studies and actions for emerging artists.")



def methodology():
    st.subheader("What the research covers")
    data = load("completeness_matrix", SOURCES)
    if data is None:
        return
    st.write("The study uses three sources: published figures for the Afrobeats genre, the original workbook of 57 song–artist matches, and the selected Spotify charts for five benchmark artists. The September 2025 ranking determines the five artists. The study treats Nigeria as their home market.")
    with st.expander("How chart share, growth and rank agreement are calculated"):
        st.write(CHART_SHARE_NOTE + " Repeated records were removed before adding streams for the selected five artists. "
                 "Growth divides streams added over 31 days by the lifetime total at the start. "
                 "Spearman measures how closely the listener and historical chart ranks agree across the five artists.")
    st.write("First-listed and any-credit results use different exposure rules. Missing revenue is marked Not Disclosed. Popularity is time-stamped and net earnings are unobserved. The original workbook and code-based extraction remain available separately.")
    with st.expander("Which evidence is available for each artist"):
        full_table(data["completeness_matrix"], "Evidence completeness by benchmark artist.")
    with st.expander("Industry benchmark source register"):
        full_table(data[SOURCES], "Industry source addresses, publication dates, collection dates and coverage.")
    for filename in ("data_dictionary.md", "methodology_and_limitations.md", "findings_report.md"):
        path = DATA / filename
        if path.is_file():
            st.download_button(filename.removesuffix(".md").replace("_", " ").capitalize(),
                               path.read_text(encoding="utf-8"), file_name=filename, mime="text/markdown",
                               key=f"industry-download-{filename}")
