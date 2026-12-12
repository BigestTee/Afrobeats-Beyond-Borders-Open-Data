"""Open-data routes in the full V2 dashboard shell."""
from html import escape
from pathlib import Path
import re

import pandas as pd
import plotly.express as px
import streamlit as st

from presentation import ARTIST_COLORS, COUNTRY_NAMES, MAP_SCALE, PALETTE, plot_chart

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BENCHMARK = list(ARTIST_COLORS)
INDICATORS = {
    "IT.NET.USER.ZS": "Internet users (% of population)",
    "NY.GDP.PCAP.CD": "GDP per capita (current US$)",
    "SP.POP.TOTL": "Population (people)",
}


@st.cache_data
def read(path, modified):
    return pd.read_csv(path)


def table(name):
    path = ROOT / f"{name}.csv"
    return read(path, path.stat().st_mtime_ns) if path.is_file() else pd.DataFrame()


def evidence(label, frame):
    with st.expander(label):
        st.dataframe(frame, hide_index=True, width="stretch")


def portrait(artist):
    slug = re.sub(r"[^a-z0-9]+", "-", artist.lower()).strip("-")
    credits = table("licensed_image_inventory")
    for row in credits.itertuples(index=False):
        if str(row.subject).lower() not in {artist.lower(), slug} and Path(row.asset).stem != slug:
            continue
        path = next((HERE / "assets").glob(f"*/{row.asset}"), None)
        if path:
            st.image(str(path), width="stretch")
            st.caption(f"Photo by [{row.creator}]({row.source_url}) · [{row.licence}]({row.licence_url})")
            return
    st.markdown(
        '<div class="track-cover" role="img" aria-label="Artist initials"><div class="cover-placeholder">'
        f'<b>{escape("".join(word[0] for word in artist.split()[:2]).upper())}</b></div></div>',
        unsafe_allow_html=True,
    )
    st.caption("Openly licensed portrait pending.")


def render(section, filters, heading, legends, kpis, chart_layout):
    artists = table("artists")["artist"].tolist()
    totals = table("artist_listening_totals")
    history = table("monthly_artist_performance")
    daily = table("daily_artist_performance")
    annual = table("annual_artist_performance")
    reported = table("reported_event_evidence")
    raw = table("historical_listening")
    views = table("artist_pageviews")
    views = views[views["project"].eq("en.wikipedia") & views["granularity"].eq("monthly")]
    pop = table("popularity_comparison")
    geo = table("world_bank_regions")
    markets = table("country_market_indicators").merge(geo[["economy_iso3", "region"]], on="economy_iso3", how="left")
    events = table("international_events")
    signals = table("commercial_evidence")
    releases = table("artist_releases")
    tracks = table("track_listening_totals")
    with filters:
        selected = st.multiselect("Artists", artists, placeholder="All 30 selected artists")
        regions = st.multiselect("World Bank regions", sorted(geo.region.unique()), placeholder="All regions")
        dates = pd.to_datetime(raw["date"]).dt.date
        period = st.date_input("Observation date range", (dates.min(), dates.max()), min_value=dates.min(), max_value=dates.max())
    scope = selected or artists
    history = history[history.artist.isin(scope)]
    raw = raw[raw.artist.isin(scope)]
    views = views[views.artist.isin(scope)]
    pop = pop[pop.artist.isin(scope)]
    totals = totals[totals.artist.isin(scope)]
    signals = signals[signals.artist.isin(scope)]
    events = events[events.artist.isin(scope)]
    reported = reported[reported.artist.isin(scope)]
    if not annual.empty:
        annual = annual[annual.artist.isin(scope)]
    tracks = tracks[tracks.artist.isin(scope)]
    tracks_ranked = tracks.dropna(subset=["listens"]).sort_values("listens", ascending=False)
    if regions:
        markets = markets[markets.region.isin(regions)]
        codes = geo[geo.region.isin(regions)].economy_iso2
        events = events[events.country_codes.isin(codes)]
        reported = reported[reported.country_iso2.isin(codes)]
    if len(period) == 2:
        raw = raw[pd.to_datetime(raw.date).dt.date.between(*period)]
        views = views[pd.to_datetime(views.date).dt.date.between(period[0].replace(day=1), period[1].replace(day=1))]
        history = history[pd.to_datetime(history.month).dt.date.between(period[0].replace(day=1), period[1].replace(day=1))]
        if not daily.empty:
            daily = daily[daily.artist.isin(scope) & pd.to_datetime(daily.period).dt.date.between(*period)]

    labels = {"artist": "Artist", "listens": "ListenBrainz listens", "unique_listeners": "Distinct ListenBrainz users",
              "month": "Month", "period": "Date (UTC)", "date": "Date", "views": "English Wikipedia pageviews",
              "year_growth_pct": "2024–2025 pageview change (%)", "en_views_2025": "2025 English Wikipedia pageviews"}

    def chart(fig, key):
        fig.update_layout(**chart_layout(400))
        plot_chart(fig, key=key, config={"displayModeBar": "hover", "responsive": True})

    def bars(frame, x, y, key, colour=None):
        if frame.empty:
            st.info("No sourced observations match this selection.")
            return
        chart(px.bar(frame, x=x, y=y, color=colour or y, labels=labels,
                     color_discrete_map=ARTIST_COLORS, color_discrete_sequence=PALETTE), key)

    def listen_line(frame, date, key):
        if frame.empty:
            st.info("No dated observations match this selection.")
            return
        chart(px.line(frame.sort_values(date), x=date, y="listens", color="artist", markers=True,
                      labels=labels, color_discrete_map=ARTIST_COLORS, color_discrete_sequence=PALETTE), key)

    if section == "Overview":
        heading("GLOBAL MARKET INTELLIGENCE", "Afrobeats Beyond Borders",
                f"Welcome, {st.session_state.display_name}. Explore listening activity, international performances and commercial evidence.")
        kpis([("Selected artists", f"{len(totals):,}", "MusicBrainz identities", "◈"),
              ("Artist-attributed listens", f"{totals.listens.sum():,}", "All-time · shared credits can overlap", "♫"),
              ("Dated observation rows", f"{len(raw):,}", "Filtered export sample", "◷"),
              ("Documented event entries", f"{len(events):,}", "MusicBrainz source rows", "◉")])
        trend = st.selectbox("Historical measure", ["Monthly English Wikipedia pageviews", "Daily ListenBrainz sample", "Monthly ListenBrainz sample", "Annual ListenBrainz sample"])
        if trend.startswith("Monthly English"):
            chart(px.line(views, x="date", y="views", color="artist", labels=labels,
                          color_discrete_map=ARTIST_COLORS), "overview-pages")
        elif trend.startswith("Daily") and not daily.empty:
            listen_line(daily, "period", "overview-daily")
        elif trend.startswith("Annual"):
            listen_line(annual, "period", "overview-annual")
        else:
            listen_line(history, "month", "overview-monthly")
        st.caption("Monthly bins include all available sampled records from intersecting months. Annual bins show each sampled calendar year in full as collected. Incremental archive samples do not establish complete listening coverage.")
        evidence("Dated listening evidence", raw)
    elif section in {"Global Market Performance", "Country Comparison"}:
        heading("INTERNATIONAL MARKETS", section, "World Bank indicators and documented performance locations.")
        metric = st.selectbox("World Bank indicator", list(INDICATORS), format_func=INDICATORS.get)
        year = st.selectbox("Indicator year", sorted(markets.year.unique(), reverse=True))
        subset = markets[markets.indicator.eq(metric) & markets.year.eq(year)].copy()
        subset = subset.rename(columns={"value": INDICATORS[metric]})
        value = INDICATORS[metric]
        if section == "Global Market Performance":
            map_measure = st.radio("Map measure", [value, "Documented concerts and festivals"], horizontal=True)
            mapping = subset
            if map_measure != value:
                eligible = events[events.event_type.isin(["Concert", "Festival"])
                                  & events.date.astype(str).ge("2024")
                                  & events.country_codes.notna() & ~events.cancelled.fillna(True)]
                map_counts = eligible.groupby("country_codes").event_mbid.nunique().rename(map_measure)
                mapping = geo.merge(map_counts, left_on="economy_iso2", right_index=True, how="inner")
            fig = px.choropleth(mapping, locations="economy_iso3", color=map_measure, hover_name="economy", color_continuous_scale=MAP_SCALE)
            fig.update_geos(bgcolor="rgba(0,0,0,0)", showframe=False, showcoastlines=True)
            chart(fig, "world-map")
            market_events = table("market_event_counts")
            market_events["Country"] = market_events.country_iso2.map(lambda c: COUNTRY_NAMES.get(c.lower(), c))
            if selected or regions:
                matched_events = events[events.event_type.isin(["Concert", "Festival"])
                                       & events.date.astype(str).ge("2024")
                                       & events.country_codes.notna()
                                       & ~events.cancelled.fillna(True)]
                by_country = matched_events.groupby("country_codes").event_mbid.nunique().rename("recorded_events")
                market_events = by_country.rename_axis("country_iso2").reset_index()
                market_events["Country"] = market_events.country_iso2.map(lambda c: COUNTRY_NAMES.get(c.lower(), c))
            bars(market_events, "recorded_events", "Country", "event-markets")
            reported_counts = reported.groupby(["country_iso2", "status"]).event.nunique().rename("Distinct event listings").reset_index()
            bars(reported_counts, "Distinct event listings", "country_iso2", "reported-markets", "status")
        else:
            choices = sorted(subset.economy.unique())
            defaults = [name for name in ("Nigeria", "United Kingdom", "United States", "South Africa", "France") if name in choices]
            show = st.multiselect("Compare economies", choices, default=defaults)
            subset = subset[subset.economy.isin(show)]
            bars(subset, value, "economy", "country-comparison")
        st.caption("Market indicators describe economies. Documented events describe performance locations. Listener geography is unavailable.")
        evidence("Country indicator evidence", subset)
        evidence("MusicBrainz event evidence", events)
        evidence("Additional sourced event listings and performances", reported)
    elif section == "Top Five International Artists":
        heading("ARTIST INTELLIGENCE", section, "Original five-artist benchmark with ListenBrainz and MusicBrainz measures.")
        cohort = totals[totals.artist.isin(BENCHMARK)].sort_values("listens", ascending=False)
        for column, row in zip(st.columns(5), cohort.itertuples(index=False)):
            with column, st.container(border=True):
                portrait(row.artist)
                st.markdown(f"**{row.artist}**")
                st.metric("All-time listens", f"{row.listens:,}")
        artist = st.selectbox("Explore artist profile", cohort.artist.tolist() or BENCHMARK)
        bars(cohort, "listens", "artist", "five")
        listen_line(history[history.artist.eq(artist)], "month", "five-trend")
        evidence("Artist release evidence", releases[releases.artist.eq(artist)])
        evidence("Artist recording evidence", tracks[tracks.artist.eq(artist)])
    elif section == "Popularity vs Streaming":
        heading("ARTIST COMPARISON", "Popularity vs Listening",
                "English Wikipedia readership in 2025 and all-time submitted ListenBrainz activity.")
        paired = pop.dropna(subset=["en_views_2025", "listens"])
        rho = paired[["en_views_2025", "listens"]].rank().corr().iloc[0, 1]
        kpis([("Spearman correlation", f"{rho:+.3f}" if pd.notna(rho) else "Unavailable", f"{len(paired)} paired artists", "◷"),
              ("Pairing", "2025 / all-time", "Wikipedia pageviews / ListenBrainz listens", "◎")])
        chart(px.scatter(paired, x="en_views_2025", y="listens", color="artist", hover_name="artist",
                         labels=labels, color_discrete_map=ARTIST_COLORS, color_discrete_sequence=PALETTE), "popularity")
        evidence("Correlation inputs", paired)
    elif section == "Revenue & Commercial Opportunities":
        heading("COMMERCIAL RESEARCH", section, "Artist-specific evidence from venues, publishers, labels and brand announcements.")
        categories = sorted(signals.category.unique())
        chosen = st.multiselect("Evidence categories", categories, placeholder="All documented categories")
        focused = signals[signals.category.isin(chosen)] if chosen else signals
        summary = focused.groupby("category").size().rename("Documented facts").reset_index()
        kpis([("Verified facts", f"{len(focused):,}", "Public, individually attributed evidence", "◇"),
              ("Artists with evidence", f"{focused.artist.nunique():,}", "Selected commercial records", "◎")])
        bars(summary, "Documented facts", "category", "commercial")
        st.dataframe(focused, width="stretch", hide_index=True, column_config={"source_url": st.column_config.LinkColumn("Source")})
        revenue = table("industry_revenue")
        if not revenue.empty:
            st.subheader("US streaming wholesale revenue")
            chart(px.bar(revenue, x="year", y="value", color="year",
                         labels={"value": "Revenue (USD million)", "year": "Calendar year"},
                         color_discrete_sequence=PALETTE), "industry-revenue")
            evidence("Industry revenue context", revenue)
        output = table("industry_gross_output")
        if not output.empty:
            st.subheader("US sound recording industry gross output")
            chart(px.line(output, x="year", y="value", markers=True,
                          labels={"value": "Gross output (USD million)", "year": "Calendar year"}), "industry-output")
            evidence("U.S. Bureau of Economic Analysis source figures", output)
        st.caption("US industry series cover different measures. Event- and artist-level earnings require separately verified financial figures.")
    elif section == "Growth Opportunities":
        heading("MARKET DEVELOPMENT", section, "Compare two complete calendar years of documented Wikipedia interest.")
        bars(pop.sort_values("year_growth_pct"), "year_growth_pct", "artist", "growth")
        trend = history.pivot(index="artist", columns="month", values="listens").dropna(axis=1, how="all")
        if not trend.empty:
            chart(px.imshow(trend, aspect="auto", color_continuous_scale=MAP_SCALE, labels={"color": "Sampled listens"}), "growth-heatmap")
        st.caption("The heatmap shows submitted listens in partial archive samples. Missing artist-months remain blank.")
        evidence("Growth calculations and dates", pop)
    elif section == "Strategic Recommendations":
        heading("ARTIST STRATEGY", section, "Explore release and market signals for an artist.")
        artist = st.selectbox("Artist", scope)
        profile = pop[pop.artist.eq(artist)]
        artist_events = events[events.artist.eq(artist)]
        artist_tracks = tracks_ranked[tracks_ranked.artist.eq(artist)].head(8)
        left, right = st.columns([1, 3])
        with left:
            portrait(artist)
        with right:
            if not profile.empty:
                item = profile.iloc[0]
                kpis([("Pageview change", f"{item.year_growth_pct:+.1f}%", "English Wikipedia · 2024 to 2025", "✦"),
                      ("Documented event entries", f"{len(artist_events):,}", "MusicBrainz source records", "◉")])
            if not artist_tracks.empty:
                st.write(f"Test “{artist_tracks.iloc[0].title}” as a catalogue entry point. It leads the retrieved {artist} recordings by submitted ListenBrainz listens.")
            confirmed = artist_events.country_codes.dropna().str.split("|").explode()
            if not confirmed.empty:
                country = confirmed.mode().iloc[0]
                st.write(f"Audit repeat bookings in {COUNTRY_NAMES.get(country.lower(), country)} against the sourced events and current market indicators.")
            bars(artist_tracks, "listens", "title", "strategy-tracks")
        evidence("Event and performance evidence", artist_events)
        evidence("Additional performance sources", reported[reported.artist.eq(artist)])
        evidence("Commercial evidence", signals[signals.artist.eq(artist)])
    elif section == "Track & Artist Performance":
        heading("RANKINGS", section, "Rank artists and retrieved recordings by submitted ListenBrainz activity.")
        by = st.selectbox("Rank by", ["listens", "unique_listeners"], format_func=labels.get)
        entity = st.radio("Ranking", ["Artists", "Recordings"], horizontal=True)
        source = totals if entity == "Artists" else tracks.drop_duplicates("recording_mbid")
        ranked = source.dropna(subset=[by]).sort_values(by, ascending=False)
        bars(ranked.head(20), by, "artist" if entity == "Artists" else "title", "rankings")
        evidence("Complete ranking evidence", ranked)
        evidence("Sampled track activity for the observation date range", raw)
        consistency = table("track_sample_consistency")
        if not consistency.empty:
            evidence("Track presence across all sampled dates", consistency[consistency.artist.isin(scope)])
    elif section == "Afrobeats Artists & Tracks":
        heading("MUSIC CATALOGUE", section, "Explore MusicBrainz recordings, releases and shared credits.")
        artist = st.selectbox("Artist catalogue", scope)
        label, body = st.columns([1, 4])
        with label:
            portrait(artist)
        with body:
            items = tracks[tracks.artist.eq(artist)].copy()
            items = items[items.title.str.contains(st.text_input("Find a recording"), regex=False, case=False, na=False)]
            page_count = max(1, (len(items) + 7) // 8)
            page = st.selectbox("Catalogue page", list(range(1, page_count + 1)))
            entries = list(items.iloc[(page - 1) * 8 : page * 8].itertuples(index=False))
            for start in range(0, len(entries), 4):
                for column, row in zip(st.columns(4), entries[start:start + 4]):
                    count = f"{row.listens:,.0f} listens" if pd.notna(row.listens) else "Listen count unavailable"
                    with column:
                        st.markdown(
                            f'<div class="track-tile"><div class="track-cover"><div class="cover-placeholder">'
                            f'<b>{escape(str(row.title)[:1].upper())}</b><small>RECORDING</small></div></div>'
                            f'<div class="track-tile-title">{escape(str(row.title))}</div>'
                            f'<div class="track-tile-artist">{escape(str(row.credit))}</div>'
                            f'<div class="track-tile-stats"><span>{count}</span></div></div>', unsafe_allow_html=True)
                        st.link_button("MusicBrainz record", f"https://musicbrainz.org/recording/{row.recording_mbid}")
            evidence("Recorded release and label evidence", releases[releases.artist.eq(artist)])
            collaborations = table("artist_collaborations")
            evidence("Collaboration credits", collaborations[collaborations.artist.eq(artist)])
    elif section == "Afrobeats Legends":
        legends()
    elif section == "Data & Methodology":
        heading("RESEARCH SOURCES", section, "Source coverage, reuse conditions and definitions for the open-data working copy.")
        st.markdown("### Data Sources, Licences & Attribution")
        st.write("Afrobeats Beyond Borders is BigestTee’s portfolio project. Original application development, dashboard design, research methodology and strategic analysis are credited to the portfolio author. Source providers and photographers are credited below.")
        st.dataframe(table("source_and_licence_register"), width="stretch", hide_index=True,
                     column_config={"licence_url": st.column_config.LinkColumn("Licence terms")})
        st.caption("Listen counts apply to the ListenBrainz community. Distinct listeners are calculated within each row and should not be summed. All-time metrics, calendar-year pageviews, and annual World Bank indicators retain their source periods when the observation date changes.")
        evidence("Export date coverage", table("history_export_coverage"))
        evidence("MusicBrainz endpoint coverage", table("pagination_coverage"))
        evidence("Photographer credits and file licences", table("licensed_image_inventory"))
        evidence("Data dictionary and missing values", table("data_dictionary"))
