"""Research dashboard for international Spotify chart performance."""

from pathlib import Path
from hashlib import blake2s
from math import log10
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
import base64
import json
import re
import unicodedata
from html import escape
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

import pandas as pd
import plotly.express as px
import streamlit as st
import phase3
import phase6
from portrait_credits import PORTRAITS, replacement_portrait
from presentation import COUNTRY_NAMES, BLUE, CORAL, CYAN, EMERALD, GOLD, MAP_SCALE, PALETTE, PURPLE, compact, plot_chart

from zoneinfo import ZoneInfo


def bar_colors(categories, signatures=None):
    """Key colour to the category so sorting and filtering do not change it."""
    signatures = signatures or {}
    return [
        signatures.get(str(category), PALETTE[int.from_bytes(
            blake2s(str(category).encode("utf-8"), digest_size=2).digest(), "big"
        ) % len(PALETTE)])
        for category in categories
    ]


def stream_axis(fig, maximum):
    """Use explicit B labels for billions across Plotly renderers."""
    if maximum < 1_000_000_000:
        fig.update_xaxes(tickformat=".3s", automargin=True)
        return
    target = maximum / 5
    magnitude = 10 ** int(log10(target))
    step = next(magnitude * multiple for multiple in (1, 2, 2.5, 5, 10)
                if magnitude * multiple >= target)
    ticks = [step * i for i in range(int(maximum // step) + 1)]
    fig.update_xaxes(tickmode="array", tickvals=ticks, ticktext=[compact(value) for value in ticks],
                     automargin=True)


PROJECT_DIR = Path(__file__).resolve().parent
DATA_FILE = PROJECT_DIR / "data" / "spotify_top200_cleaned.csv"
RESEARCH_FILE = PROJECT_DIR / "Research" / "Afrobeats_Capstone_Final_Research_Workbook.xlsx"
WELCOME_ART_FILE = Path(__file__).resolve().parent / "assets" / "licensed-source" / "welcome-papa-yaw.jpg"
NAV_ITEMS = [
    "Overview",
    "Global Market Performance",
    "Country Comparison",
    "Top Five International Artists",
    "Popularity vs Streaming",
    "Revenue & Commercial Opportunities",
    "Growth Opportunities",
    "Strategic Recommendations",
    "Track & Artist Performance",
    "Afrobeats Artists & Tracks",
    "Afrobeats Legends",
    "Data & Methodology",
]
NAVY = "#080C18"
PANEL = "#111827"
ACCENT_GOLD = GOLD
ACCENT_PURPLE = PURPLE
ACCENT_BLUE = BLUE
ACCENT_TURQUOISE = CYAN
ACCENT_CORAL = CORAL
ACCENT_ELECTRIC = BLUE
TEXT = "#F8FAFF"
MUTED = "#B5C0D1"
CHART_CONFIG = {"displayModeBar": "hover", "responsive": True}

st.set_page_config(
    page_title="Afrobeats Beyond Borders | Global Market Intelligence",
    page_icon="◈",
    layout="wide",
    initial_sidebar_state="expanded",
)


def apply_theme():
    welcome_image_layer = "none"
    if WELCOME_ART_FILE.is_file():
        image_data = base64.b64encode(WELCOME_ART_FILE.read_bytes()).decode("ascii")
        welcome_image_layer = f"url('data:image/jpeg;base64,{image_data}')"
    st.markdown(
        f"""
        <style>
        :root {{ color-scheme: dark; }}
        .stApp {{ background: radial-gradient(ellipse at 82% -12%, #21183C 0%, #0C1020 36%, #07080D 78%); color: {TEXT}; }}
        [data-testid="stHeader"] {{ background: rgba(7,8,13,.88); }}
        [data-testid="stSidebar"] {{ background: linear-gradient(180deg, #11101E 0%, #0A0B13 55%, #08090E 100%); border-right: 1px solid #282438; }}
        [data-testid="stSidebar"] * {{ color: {TEXT}; }}
        .block-container {{ max-width: 1640px; padding: 1.15rem clamp(1rem, 2.8vw, 2.65rem) 2.6rem; }}
        h1, h2, h3, h4 {{ color: {TEXT} !important; letter-spacing: -.035em; }}
        h2 {{ margin-top: .7rem; margin-bottom:.35rem; }} h3 {{ margin-top:.45rem; margin-bottom:.25rem; }} h4 {{ margin-top:.25rem; margin-bottom:.2rem; }}
        p, label, .stCaption {{ color: {MUTED}; }}
        [data-testid="stCaptionContainer"] p {{ color:#CCD6E7; }}
        [data-testid="stCaptionContainer"] a {{ color:#8EE7F6; }}
        [class*="st-key-intro-revenue-"][data-testid="stVerticalBlock"] {{
            border-color:var(--revenue-accent); background:linear-gradient(145deg,color-mix(in srgb,var(--revenue-accent) 10%,#121827),#111725 75%);
        }}
        .st-key-intro-revenue-model [data-testid="stColumn"] > [data-testid="stVerticalBlock"] {{ height:100%; }}
        .st-key-intro-revenue-headphones {{ --revenue-accent:{ACCENT_PURPLE}; }}
        .st-key-intro-revenue-confirmation_number {{ --revenue-accent:{ACCENT_TURQUOISE}; }}
        .st-key-intro-revenue-handshake {{ --revenue-accent:{ACCENT_GOLD}; }}
        .st-key-intro-revenue-smart_display {{ --revenue-accent:{ACCENT_CORAL}; }}
        .st-key-intro-revenue-library_music {{ --revenue-accent:{EMERALD}; }}
        .st-key-intro-revenue-shopping_bag {{ --revenue-accent:{ACCENT_BLUE}; }}
        .eyebrow {{ color:{ACCENT_TURQUOISE}; text-transform:uppercase; letter-spacing:.16em; font-size:.66rem; font-weight:800; margin-bottom:.45rem; }}
        .hero {{ position:relative; overflow:hidden; padding:clamp(1.25rem, 2.5vw, 2.15rem); border:1px solid #373047; border-top:2px solid {ACCENT_GOLD}; border-radius:22px;
          background:radial-gradient(ellipse at 84% 14%, rgba(128,79,231,.25), transparent 34%), linear-gradient(120deg,#171323 0%,#101322 54%,#0B101B 100%);
          box-shadow:0 18px 50px rgba(0,0,0,.34); margin-bottom:.8rem; }}
        .hero-overview {{ min-height:470px; border-top-color:#A88AF5;
          background-image:linear-gradient(90deg,rgba(5,7,16,.98) 0%,rgba(7,8,19,.91) 37%,rgba(7,8,19,.58) 62%,rgba(7,8,19,.32) 100%),linear-gradient(0deg,rgba(5,7,16,.94) 0%,transparent 48%),{welcome_image_layer},linear-gradient(120deg,#171323 0%,#101322 54%,#0B101B 100%);
          background-position:center,center,left center,center; background-size:cover; }}
        .hero-overview .hero-grid {{ min-height:190px; }}
        .welcome-shell {{ max-width:1450px; margin:0 auto; }}
        .st-key-welcome-experience {{ min-height:0; margin:0 auto 1rem; padding:clamp(.8rem,2vw,1.6rem); overflow:hidden; position:relative; isolation:isolate; border:1px solid rgba(186,160,248,.27); border-top:2px solid #A98CF5; border-radius:28px; box-shadow:0 26px 70px rgba(0,0,0,.38);
          background-image:linear-gradient(90deg,rgba(5,7,16,.99) 0%,rgba(6,8,19,.95) 34%,rgba(6,8,19,.72) 55%,rgba(6,8,19,.28) 78%,rgba(6,8,19,.18) 100%),linear-gradient(0deg,rgba(5,7,16,.94) 0%,rgba(5,7,16,.10) 56%),{welcome_image_layer},linear-gradient(130deg,#171323 0%,#0E1421 55%,#090B14 100%);
          background-position:center,center,left center,center; background-size:cover; }}
        .st-key-welcome-experience > div {{ position:relative; z-index:1; }}
        .welcome-topbar {{ display:flex; justify-content:space-between; align-items:center; gap:1rem; }}
        .welcome-badge {{ display:inline-flex; align-items:center; gap:.5rem; padding:.45rem .72rem; border:1px solid rgba(93,216,211,.25); border-radius:999px; background:rgba(9,15,25,.62); color:#C9F4F0; font-size:.63rem; font-weight:800; letter-spacing:.12em; text-transform:uppercase; backdrop-filter:blur(12px); }}
        .welcome-live-dot {{ width:7px; height:7px; border-radius:50%; background:#63E0CE; box-shadow:0 0 14px rgba(99,224,206,.85); }}
        .welcome-date {{ color:#D2D0DE; font-size:.72rem; letter-spacing:.04em; white-space:nowrap; }}
        .welcome-copy {{ max-width:650px; margin:.45rem 0 .5rem; }}
        .welcome-kicker {{ margin-bottom:.72rem; color:#7DE1D7; font-size:.69rem; font-weight:850; letter-spacing:.2em; text-transform:uppercase; }}
        .welcome-copy .welcome-heading {{ max-width:650px; color:#FFF; font-size:clamp(2.3rem,4.3vw,4.15rem); line-height:.91; letter-spacing:-.065em; font-weight:880; margin:0; text-wrap:balance; }}
        .welcome-copy .welcome-heading span {{ color:#C8B4FF; text-shadow:0 0 32px rgba(159,122,255,.24); }}
        .welcome-copy .welcome-copy-text {{ color:#E1DFEA; max-width:600px; margin:.95rem 0 0; font-size:clamp(.91rem,1.45vw,1.08rem); line-height:1.55; }}
        .welcome-player {{ display:flex; align-items:center; gap:.8rem; width:min(550px,100%); padding:.65rem .8rem; border:1px solid rgba(203,192,232,.18); border-radius:17px; background:rgba(8,10,19,.72); box-shadow:0 12px 34px rgba(0,0,0,.28); backdrop-filter:blur(16px); }}
        .welcome-cover-art {{ width:54px; height:54px; flex:0 0 auto; display:grid; place-items:center; overflow:hidden; position:relative; border-radius:12px; border:1px solid rgba(204,182,255,.38); background:radial-gradient(circle at 75% 20%,rgba(85,221,216,.8),transparent 30%),radial-gradient(circle at 30% 82%,rgba(180,118,255,.92),transparent 52%),linear-gradient(145deg,#251744,#0C2532); color:#FFF; font-size:.65rem; font-weight:950; letter-spacing:.1em; }}
        .welcome-cover-art:after {{ content:''; position:absolute; width:72px; height:72px; border:1px solid rgba(255,255,255,.25); border-radius:50%; transform:translate(24px,-21px); }}
        .welcome-player-copy {{ min-width:0; flex:1; display:flex; flex-direction:column; gap:.17rem; }}
        .welcome-player-copy span {{ color:#79DCD5; font-size:.53rem; font-weight:850; letter-spacing:.12em; text-transform:uppercase; }}
        .welcome-player-copy strong {{ color:#FFF; font-size:.82rem; line-height:1.2; }}
        .welcome-player-copy small {{ color:#A9A7B8; font-size:.61rem; }}
        .welcome-player-controls {{ display:flex; align-items:center; gap:.65rem; color:#EDE9F8; }}
        .welcome-play-mark {{ width:30px; height:30px; display:grid; place-items:center; border:1px solid rgba(185,162,245,.35); border-radius:50%; background:rgba(138,105,216,.17); font-size:.7rem; }}
        .welcome-player-bars {{ display:flex; align-items:center; height:26px; gap:3px; }}
        .welcome-player-bars i {{ width:3px; height:12px; border-radius:3px; background:linear-gradient(180deg,#B397FF,#52DAD7); }}
        .welcome-progress {{ height:2px; flex:0 0 32px; overflow:hidden; border-radius:99px; background:rgba(255,255,255,.18); }}
        .welcome-progress span {{ display:block; width:55%; height:100%; border-radius:inherit; background:linear-gradient(90deg,#A97AFF,#4ED8D4); }}
        .welcome-form-kicker {{ color:#7EDFD8; font-size:.63rem; font-weight:850; letter-spacing:.17em; text-transform:uppercase; }}
        .welcome-form-title {{ margin:.35rem 0 .1rem; color:#FFF; font-size:1.12rem; font-weight:800; }}
        .st-key-welcome-onboarding-panel {{ width:min(100%,570px); padding:1rem 1.1rem; border:1px solid rgba(181,157,235,.25); border-radius:18px; background:linear-gradient(145deg,rgba(15,15,27,.91),rgba(9,13,22,.91)); box-shadow:0 14px 40px rgba(0,0,0,.24); backdrop-filter:blur(16px); }}
        .welcome-note {{ padding:.62rem .68rem; border-left:2px solid #54D1C8; border-radius:0 9px 9px 0; background:rgba(52,155,151,.09); color:#C6E7E4; font-size:.68rem; line-height:1.45; }}
        .welcome-onboarding-footer {{ color:#81899D; font-size:.65rem; margin-top:.55rem; }}
        .hero-grid {{ display:grid; grid-template-columns:minmax(0,1fr) minmax(235px, .42fr); align-items:center; gap:1.4rem; }}
        .hero-side {{ display:flex; flex-direction:column; align-items:flex-end; gap:.15rem; }}
        .hero h1 {{ color:#FFF; margin:0; font-size:clamp(1.75rem,3.3vw,3.2rem); line-height:.98; letter-spacing:-.055em; font-weight:850; }}
        .hero-title-sub {{ display:block; color:#C7B6FF; font-size:.72em; letter-spacing:.025em; margin-top:.18em; }}
        .hero p {{ color:#D4D2DF; margin:.85rem 0 0; max-width:690px; font-size:1rem; line-height:1.55; }}
        .hero-status {{ display:inline-flex; align-items:center; gap:.45rem; border:1px solid rgba(57,184,169,.35); color:#9BE6D9; background:rgba(24,120,112,.13); border-radius:999px; padding:.3rem .62rem; font-size:.64rem; letter-spacing:.1em; font-weight:800; text-transform:uppercase; margin-bottom:.8rem; }}
        .hero-status-dot {{ width:7px; height:7px; border-radius:50%; background:#55DCC6; box-shadow:0 0 12px #55DCC6; }}
        .welcome-topline {{ display:flex; align-items:center; justify-content:space-between; gap:1rem; }}
        .welcome-heading {{ color:#FFF; margin:0; font-size:clamp(1.85rem,3.5vw,3.35rem); line-height:.98; letter-spacing:-.055em; font-weight:850; }}
        .welcome-heading span {{ color:#C1A6FF; }}
        .profile-panel {{ display:flex; align-items:center; gap:.65rem; border:1px solid rgba(255,255,255,.14); background:rgba(10,10,18,.56); border-radius:999px; padding:.42rem .72rem .42rem .45rem; box-shadow:0 6px 18px rgba(0,0,0,.2); }}
        .profile-avatar {{ width:38px; height:38px; display:grid; place-items:center; border-radius:50%; color:#FFF; font-size:.96rem; font-weight:900; background:linear-gradient(140deg,#9E68ED,#2FBCD0 70%,#FFC45B); box-shadow:0 0 18px rgba(119,94,230,.3); }}
        .profile-name {{ color:#FFF; font-size:.72rem; font-weight:800; letter-spacing:.06em; }} .profile-date {{ color:#AAA8BA; font-size:.61rem; margin-top:.12rem; white-space:nowrap; }}
        .hero-compact-title {{ color:#FFF; margin:0; font-size:clamp(1.5rem,2.7vw,2.4rem); line-height:1.02; letter-spacing:-.05em; font-weight:850; }}
        .waveform {{ height:82px; display:flex; align-items:center; justify-content:center; gap:5px; opacity:.9; }}
        .waveform span {{ display:block; width:5px; border-radius:8px; background:linear-gradient(180deg,#A78BFA,#48D7DE); box-shadow:0 0 14px rgba(121,104,243,.4); transform-origin:center; }}
        .equalizer i, .welcome-player-bars i {{ transform-origin:center; }}
        .waveform span:nth-child(4n+1), .equalizer i:nth-child(4n+1), .welcome-player-bars i:nth-child(4n+1) {{ animation-duration:1.05s; }}
        .waveform span:nth-child(4n+2), .equalizer i:nth-child(4n+2), .welcome-player-bars i:nth-child(4n+2) {{ animation-duration:1.38s; animation-delay:-.35s; }}
        .waveform span:nth-child(4n+3), .equalizer i:nth-child(4n+3), .welcome-player-bars i:nth-child(4n+3) {{ animation-duration:1.58s; animation-delay:-.62s; }}
        .waveform span:nth-child(4n), .equalizer i:nth-child(4n), .welcome-player-bars i:nth-child(4n) {{ animation-duration:1.22s; animation-delay:-.22s; }}
        @keyframes equalizerPulse {{ 0%,100% {{ transform:scaleY(.5); opacity:.72; }} 50% {{ transform:scaleY(1.28); opacity:1; }} }}
        .hero-metrics {{ display:grid; grid-template-columns:repeat(5,minmax(0,1fr)); gap:.55rem; margin-top:1.2rem; }}
        .hero-metric {{ padding:.68rem .8rem; border:1px solid rgba(180,168,215,.14); border-radius:12px; background:rgba(7,9,16,.45); min-width:0; }}
        .hero-metric-label {{ color:#A7A4B3; font-size:.59rem; text-transform:uppercase; letter-spacing:.12em; font-weight:750; }}
        .hero-metric-value {{ color:#FFF; display:block; font-size:1.1rem; font-weight:800; margin-top:.22rem; font-variant-numeric:tabular-nums; }}
        .hero-context {{ display:flex; flex-wrap:wrap; gap:.55rem; margin-top:.7rem; color:#BEBACB; font-size:.72rem; }}
        .hero-context span {{ padding:.24rem .55rem; border:1px solid #29283A; background:#0B0D15; border-radius:999px; }}
        .notice {{ border:1px solid rgba(213,182,108,.28); border-left:3px solid {ACCENT_GOLD}; background:linear-gradient(90deg,rgba(213,182,108,.09),rgba(20,17,29,.7)); color:#F1E8D4; padding:.65rem .85rem; border-radius:11px; font-size:.82rem; line-height:1.5; margin:.75rem 0 1.1rem; }}
        .section-heading {{ margin:1.25rem 0 .85rem; padding-bottom:.72rem; border-bottom:1px solid rgba(166,151,213,.16); }}
        .section-heading .eyebrow {{ margin-bottom:.22rem; color:#B49AF7; }} .section-heading h2 {{ margin:0; font-size:clamp(1.25rem,2vw,1.7rem); }}
        .section-heading p {{ margin:.28rem 0 0; font-size:.83rem; line-height:1.45; color:#9FA3B4; }}
        .panel-heading {{ display:flex; align-items:baseline; justify-content:space-between; gap:.5rem; margin:0 0 .35rem; }}
        .panel-heading strong {{ color:#F7F4FF; font-size:.96rem; }} .panel-heading span {{ color:#8C8A9D; font-size:.64rem; letter-spacing:.1em; text-transform:uppercase; }}
        .panel-copy {{ color:#A9A9B9; font-size:.77rem; line-height:1.45; margin:.15rem 0 .6rem; }}
        .kpi-card {{ min-height:126px; height:100%; padding:.86rem .9rem; border-radius:15px; border:1px solid #302D3E; background:linear-gradient(145deg,color-mix(in srgb,var(--card-accent) 10%,#131827) 0%,#101522 82%); box-shadow:0 9px 26px rgba(0,0,0,.2); position:relative; overflow:hidden; }}
        .kpi-card .kpi-icon {{ color:var(--card-accent); }}
        .artist-label {{ display:inline-block; color:var(--artist-accent); border-left:3px solid var(--artist-accent); padding-left:.55rem; }}
        .st-key-benchmark-portraits {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,128px),1fr)); align-items:stretch; }}
        .st-key-benchmark-commercial-highlights {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,220px),1fr)); align-items:stretch; }}
        [class*="st-key-benchmark-portrait-"] [data-testid="stImage"] img {{ width:100%; aspect-ratio:4/5; object-fit:cover; object-position:center 30%; border-radius:10px; }}
        .st-key-commercial-artist-portrait [data-testid="stImage"] img {{ aspect-ratio:1; object-fit:cover; object-position:center 30%; }}
        .kpi-card:after {{ content:''; position:absolute; top:0; right:0; width:56px; height:2px; background:linear-gradient(90deg,transparent,var(--card-accent)); }}
        .kpi-top {{ display:flex; align-items:center; gap:.5rem; }} .kpi-icon {{ width:26px; height:26px; display:grid; place-items:center; border-radius:8px; color:#C7B8FF; background:rgba(136,103,232,.16); font-size:.8rem; }}
        .kpi-label {{ color:#A7A5B4; font-size:.61rem; font-weight:800; letter-spacing:.1em; text-transform:uppercase; line-height:1.25; }}
        .kpi-value {{ color:#FFF; font-size:clamp(1.32rem,1.8vw,1.85rem); font-weight:850; line-height:1.15; margin:.6rem 0 .18rem; letter-spacing:-.04em; font-variant-numeric:tabular-nums; }}
        .kpi-detail {{ color:#BCC7D8; font-size:.74rem; line-height:1.35; }}
        .rank-card {{ padding:.7rem .8rem; border:1px solid #302D3E; border-radius:13px; background:linear-gradient(110deg,#191725,#10131D); margin:.42rem 0; }}
        .rank-head {{ display:flex; align-items:center; gap:.55rem; }} .rank-no {{ color:#C1A2FF; font:800 .7rem/1 ui-monospace,monospace; min-width:24px; flex:none; }}
        .rank-name {{ color:#F8F7FC; font-size:.85rem; font-weight:750; flex:1; }} .rank-value {{ color:#74E0D2; font-size:.83rem; font-weight:800; font-variant-numeric:tabular-nums; }}
        .rank-sub {{ color:#9293A4; font-size:.68rem; margin:.25rem 0 .35rem 29px; }} .rank-track {{ height:3px; border-radius:3px; background:#272638; margin-left:29px; overflow:hidden; }} .rank-track span {{ display:block; height:100%; border-radius:inherit; background:linear-gradient(90deg,#8F66EB,#44C9DB); }}
        .catalog-card {{ min-height:142px; height:100%; border:1px solid #383249; border-radius:14px; padding:.8rem .85rem; background:radial-gradient(circle at 100% 0,rgba(120,78,210,.18),transparent 44%),linear-gradient(145deg,#191725,#10131C); position:relative; overflow:hidden; }}
        .catalog-card:before {{ content:''; position:absolute; left:0; top:0; bottom:0; width:3px; background:linear-gradient(180deg,#A585F4,#48C8D7); }}
        .catalog-index {{ color:#A99BCE; font:700 .61rem/1 ui-monospace,monospace; letter-spacing:.1em; }} .catalog-title {{ color:#FFF; font-size:.91rem; font-weight:800; margin:.5rem 0 .2rem; line-height:1.2; }}
        .catalog-artist {{ color:#B5B1C5; font-size:.72rem; line-height:1.35; min-height:2em; }} .catalog-meta {{ display:flex; gap:.35rem; flex-wrap:wrap; margin-top:.65rem; }}
        .catalog-meta span {{ color:#82D9D2; border:1px solid rgba(78,191,184,.22); background:rgba(28,109,107,.12); border-radius:999px; padding:.2rem .42rem; font-size:.59rem; }}
        .track-tile {{ border:1px solid #353149; border-radius:16px; padding:.65rem; height:100%; min-height:260px; background:linear-gradient(155deg,#1A1727 0%,#11131D 80%); box-shadow:0 10px 26px rgba(0,0,0,.2); transition:transform .18s ease,border-color .18s ease,box-shadow .18s ease; }}
        .track-tile:hover {{ transform:translateY(-3px); border-color:rgba(168,136,250,.6); box-shadow:0 13px 28px rgba(61,45,110,.24); }}
        .track-cover {{ width:100%; aspect-ratio:1/1; border-radius:11px; overflow:hidden; background:radial-gradient(circle at 25% 20%,rgba(255,122,133,.62),transparent 30%),radial-gradient(circle at 80% 72%,rgba(57,184,169,.52),transparent 40%),linear-gradient(140deg,#4E288B,#17192A 65%,#123841); position:relative; display:grid; place-items:center; }}
        .track-cover img {{ width:100%; height:100%; object-fit:cover; display:block; }}
        .cover-placeholder {{ display:flex; flex-direction:column; align-items:center; justify-content:center; width:100%; height:100%; color:#F8F5FF; text-align:center; }}
        .cover-placeholder b {{ font-size:1.9rem; line-height:1; text-shadow:0 2px 15px rgba(0,0,0,.4); }} .cover-placeholder small {{ color:#E7DFFF; font-size:.5rem; font-weight:800; letter-spacing:.16em; margin-top:.48rem; }}
        .track-chip {{ display:inline-block; color:#FFD58A; border:1px solid rgba(255,200,112,.24); background:rgba(171,109,37,.13); padding:.16rem .38rem; border-radius:999px; text-transform:uppercase; letter-spacing:.08em; font-size:.53rem; font-weight:800; margin:.52rem 0 .34rem; }}
        .track-tile-title {{ color:#FFF; font-size:.83rem; font-weight:850; line-height:1.2; overflow-wrap:anywhere; }} .track-tile-artist {{ color:#B9B4C7; font-size:.67rem; line-height:1.35; min-height:2.3em; margin-top:.2rem; }}
        .track-tile-stats {{ display:flex; flex-wrap:wrap; gap:.3rem; margin-top:.55rem; }} .track-tile-stats span {{ color:#89DDE1; border:1px solid rgba(93,188,199,.22); background:rgba(42,106,130,.12); border-radius:7px; padding:.2rem .32rem; font-size:.57rem; white-space:nowrap; }}
        .artwork-credit {{ margin-top:.42rem; font-size:.54rem; line-height:1.25; }} .artwork-credit a {{ color:#B6A4F4; text-decoration:none; }} .artwork-credit a:hover {{ color:#84E1D7; text-decoration:underline; }}
        .playlist-heading {{ display:flex; align-items:baseline; justify-content:space-between; gap:.6rem; margin:.8rem 0 .45rem; }} .playlist-heading strong {{ color:#FFF; font-size:1rem; }} .playlist-heading span {{ color:#9D99AE; font-size:.65rem; }}
        .artist-tile {{ min-height:139px; border:1px solid #363147; border-radius:15px; padding:.82rem; background:radial-gradient(circle at 100% 0,rgba(255,122,133,.12),transparent 40%),linear-gradient(145deg,#1A1726,#10131C); }}
        .artist-top {{ display:flex; align-items:center; gap:.6rem; }} .artist-avatar {{ width:42px; height:42px; display:grid; place-items:center; border-radius:50%; color:#FFF; font-weight:900; background:linear-gradient(140deg,#6C4BC1,#258999); border:1px solid rgba(199,177,255,.42); box-shadow:0 0 14px rgba(111,79,190,.22); }}
        .artist-tile-name {{ color:#FFF; font-size:.82rem; font-weight:800; line-height:1.2; }} .artist-tile-rank {{ color:#FFB1B7; font-size:.6rem; font-weight:800; letter-spacing:.1em; text-transform:uppercase; }}
        .artist-metrics {{ color:#A8A4B6; font-size:.65rem; margin-top:.65rem; line-height:1.45; }} .artist-metrics b {{ color:#83DED4; font-weight:800; }}
        .insight-card {{ border:1px solid rgba(125,93,221,.24); border-radius:14px; padding:.86rem 1rem; background:linear-gradient(110deg,rgba(103,72,183,.12),rgba(16,18,28,.88)); color:#E4E0EF; line-height:1.5; font-size:.84rem; }}
        [data-testid="stVerticalBlockBorderWrapper"] {{ border-color:#302D3E !important; border-radius:16px !important; background:linear-gradient(145deg,rgba(22,21,33,.83),rgba(12,14,21,.82)); box-shadow:0 10px 28px rgba(0,0,0,.18); }}
        [data-testid="stMetric"] {{ background:linear-gradient(145deg,#191725,#10121C); border:1px solid #302D3E; border-radius:13px; padding:.8rem .9rem; min-height:95px; height:100%; }}
        [data-testid="stMetricLabel"] {{ color:#B8B4C5; font-size:.77rem; font-weight:650; white-space:normal; }} [data-testid="stMetricValue"] {{ color:#FFF; font-size:clamp(1.15rem,1.5vw,1.55rem); font-weight:800; line-height:1.2; white-space:normal; }}
        div[data-testid="stPlotlyChart"] {{ background:linear-gradient(135deg,#1B253733,#10172755); box-shadow:inset 0 0 0 1px #56658A55; border-radius:12px; padding:0; width:100%; max-width:100%; box-sizing:border-box; }}
        div[data-testid="stDataFrame"] {{ border:1px solid #302D3E; border-radius:12px; overflow:hidden; }} [data-testid="stDataFrame"] {{ max-width:100%; }}
        [data-testid="stSidebar"] [data-testid="stDateInput"], [data-testid="stSidebar"] [data-testid="stMultiSelect"] {{ margin-bottom:.55rem; }}
        [data-testid="stMultiSelect"] [data-baseweb="tag"], .stApp [data-baseweb="tag"] {{ background-color:#49356F !important; background-image:linear-gradient(105deg,#49356F,#205969) !important; border:1px solid rgba(134,205,213,.34) !important; border-radius:999px !important; color:#F7F5FF !important; }}
        [data-testid="stMultiSelect"] [data-baseweb="tag"] *, .stApp [data-baseweb="tag"] * {{ color:#F7F5FF !important; fill:#D9F5F2 !important; }}
        [data-testid="stSidebar"] [role="radiogroup"] {{ gap:.16rem; }}
        [data-testid="stSidebar"] [role="radiogroup"] label {{ border:1px solid transparent; border-radius:10px; padding:.3rem .45rem; transition:all .16s ease; }}
        [data-testid="stSidebar"] [role="radiogroup"] label:hover {{ background:rgba(139,99,232,.1); border-color:rgba(139,99,232,.22); }}
        [data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {{ background:linear-gradient(100deg,rgba(124,86,209,.2),rgba(55,166,187,.06)); border-color:rgba(157,126,227,.26); box-shadow:inset 2px 0 #B49AF7; }}
        [data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) p {{ color:#FFF; font-weight:750; }}
        [data-testid="stSidebar"] [data-testid="stBaseButton-primary"], [data-testid="stSidebar"] .stButton button[kind="primary"] {{ background:linear-gradient(105deg,#6D4CB8,#237E91) !important; color:#FFF !important; border:1px solid rgba(174,151,248,.42) !important; box-shadow:0 4px 14px rgba(86,63,150,.25); }}
        [data-testid="stSidebar"] [data-testid="stBaseButton-primary"]:hover, [data-testid="stSidebar"] .stButton button[kind="primary"]:hover {{ border-color:#64D8D5 !important; color:#FFF !important; }}
        [data-testid="stSidebar"] [data-testid="stBaseButton-secondary"], [data-testid="stSidebar"] .stButton button[kind="secondary"] {{ background:linear-gradient(110deg,#171622,#11131D) !important; border:1px solid #2B293A !important; color:#E7E4EF !important; }}
        [data-testid="stSidebar"] [data-testid="stBaseButton-secondary"]:hover, [data-testid="stSidebar"] .stButton button[kind="secondary"]:hover {{ border-color:rgba(117,207,210,.3) !important; color:#FFF !important; }}
        [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] h4 {{ color:#77768A !important; font-size:.62rem; text-transform:uppercase; letter-spacing:.16em; margin:1rem 0 .34rem; }}
        [data-baseweb="select"] > div, [data-baseweb="input"] > div {{ background-color:#15141F; border-color:#343143; border-radius:9px; }}
        .sidebar-brand {{ font-size:1.05rem; letter-spacing:.07em; font-weight:900; line-height:1.12; color:#F9F7FF; }}
        .sidebar-brand em {{ color:#B5A1FA; font-style:normal; }} .sidebar-tagline {{ color:#89889B; font-size:.68rem; margin-top:.52rem; }}
        .equalizer {{ height:19px; display:flex; align-items:center; gap:3px; margin:.7rem 0 .45rem; }} .equalizer i {{ display:block; width:3px; border-radius:2px; background:linear-gradient(180deg,#B39AFF,#42D0DB); }}
        .nav-note {{ color:#77768A; font-size:.63rem; letter-spacing:.12em; font-weight:800; text-transform:uppercase; margin:.75rem 0 .15rem; }}
        .section-note {{ color:#A2A2B2; font-size:.86rem; line-height:1.5; }} hr {{ border-color:#292637; margin:.75rem 0; }}
        [data-testid="stExpander"] {{ border-color:#302D3E; border-radius:12px; background:rgba(17,16,26,.65); }}
        @media (max-width:850px) {{ .hero-grid {{ grid-template-columns:1fr; }} .waveform {{ display:none; }} .hero-metrics {{ grid-template-columns:repeat(3,minmax(0,1fr)); }} .st-key-welcome-experience {{ min-height:0; background-position:center,center,left center,center; }} .welcome-copy {{ margin:.75rem 0; }} }}
        @media (max-width:600px) {{ .block-container {{ padding-top:.8rem; }} .hero {{ border-radius:16px; }} .hero-metrics {{ grid-template-columns:repeat(2,minmax(0,1fr)); }} .hero-context span {{ flex:1 1 42%; }} .st-key-welcome-experience {{ min-height:0; padding:1rem; border-radius:19px; background-position:center,center,18% center,center; }} .welcome-topbar {{ align-items:flex-start; flex-direction:column; }} .welcome-date {{ font-size:.66rem; }} .welcome-copy .welcome-heading {{ font-size:clamp(2rem,9vw,3.1rem); }} .welcome-player {{ gap:.55rem; padding:.55rem; }} .welcome-cover-art {{ width:44px; height:44px; }} .welcome-player-copy small {{ font-size:.55rem; }} .welcome-player-controls {{ gap:.4rem; }} .welcome-player-bars {{ display:none; }} .welcome-progress {{ flex-basis:22px; }} .st-key-welcome-onboarding-panel {{ padding:.85rem; }} }}
        @media (prefers-reduced-motion: reduce) {{ .waveform span, .equalizer i, .welcome-player-bars i {{ animation:none !important; transform:none !important; }} .track-tile {{ transition:none !important; }} }}
        </style>
        """,
        unsafe_allow_html=True,
    )


@st.cache_data(show_spinner="Loading Spotify chart observations…")
def load_data(path: str, modified_time: float) -> pd.DataFrame:
    """Load the cleaned chart file and normalize analysis fields."""
    data = pd.read_csv(path, dtype={"cc": "string", "track_id": "string"})
    data["week_end"] = pd.to_datetime(data["week_end"], errors="coerce")
    for column in ("rank", "streams", "appearances", "peak", "prev_rank"):
        data[column] = pd.to_numeric(data[column], errors="coerce")
    for column in ("cc", "track_id", "title", "artists"):
        data[column] = data[column].fillna("").astype(str).str.strip()
    data["market_name"] = data["cc"].str.lower().map(COUNTRY_NAMES).fillna("Unmapped chart")
    data["artist_list"] = data["artists"].apply(split_artists)
    data["year"] = data["week_end"].dt.year
    return data


def read_workbook_table(path, sheet_name, required_columns, scan_rows=12):
    """Read a workbook table by locating its actual header row, not assuming row 1/3."""
    sheet = pd.read_excel(path, sheet_name=sheet_name, header=None, engine="openpyxl")
    inspected_rows = []
    for row_index in range(min(scan_rows, len(sheet))):
        labels = [str(value).strip() if pd.notna(value) else "" for value in sheet.iloc[row_index].tolist()]
        actual_columns = {label for label in labels if label}
        inspected_rows.append((row_index + 1, sorted(actual_columns)))
        if required_columns.issubset(actual_columns):
            nonempty_labels = [label for label in labels if label]
            duplicates = sorted({label for label in nonempty_labels if nonempty_labels.count(label) > 1})
            if duplicates:
                raise ValueError(f"Workbook sheet '{sheet_name}' has duplicate header labels: {', '.join(duplicates)}")
            table = sheet.iloc[row_index + 1:].copy()
            table.columns = labels
            table = table.loc[:, [label for label in labels if label]]
            return table.dropna(how="all").reset_index(drop=True)
    raise ValueError(
        f"Could not find the required header in workbook sheet '{sheet_name}'. "
        f"Expected: {', '.join(sorted(required_columns))}. Inspected rows: {inspected_rows}"
    )


@st.cache_data(show_spinner="Loading validated Afrobeats research workbook…")
def load_validated_research(path: str, modified_time: float):
    """Load matched song credits and their balanced-date Spotify observations."""
    required_match_columns = {
        "normalized_title", "artists", "display_title", "spotify_id_count",
        "release_dates", "official_chart_match", "version_review_required", "validation_status",
    }
    required_observation_columns = {
        "normalized_title", "shortlist_artists", "cc", "week_end", "best_rank", "spotify_ids", "streams_sum",
    }
    required_early_columns = {
        "early_12_snapshot_songs", "latest_12_snapshot_songs", "change_in_song_breadth", "market_code",
    }
    required_shortlist_columns = {"Priority", "Market", "Matched songs", "Chart appearances", "Weeks present"}
    matches = read_workbook_table(path, "4. Matched Songs", required_match_columns)
    observations = read_workbook_table(path, "Raw - Balanced Date Observ", required_observation_columns)
    early_latest = read_workbook_table(path, "Raw - Early vs Latest", required_early_columns)
    shortlist = read_workbook_table(path, "6. Opportunity Shortlist", required_shortlist_columns)

    for label, frame, required in (
        ("4. Matched Songs", matches, required_match_columns),
        ("Raw - Balanced Date Observ", observations, required_observation_columns),
        ("Raw - Early vs Latest", early_latest, required_early_columns),
        ("6. Opportunity Shortlist", shortlist, required_shortlist_columns),
    ):
        missing = required.difference(frame.columns)
        if missing:
            raise ValueError(f"Workbook sheet '{label}' is missing columns: {', '.join(sorted(missing))}")

    for column in ("normalized_title", "artists", "display_title", "release_dates", "validation_status"):
        matches[column] = matches[column].fillna("").astype(str).str.strip()
    matches["official_chart_match"] = pd.to_numeric(matches["official_chart_match"], errors="coerce")
    matches["spotify_id_count"] = pd.to_numeric(matches["spotify_id_count"], errors="coerce").fillna(0).astype(int)
    matches = matches.loc[matches["official_chart_match"].eq(1)].copy()
    matches["song_artist_key"] = matches["normalized_title"] + "\x1f" + matches["artists"]
    matches = matches.drop_duplicates("song_artist_key")
    if matches.empty:
        raise ValueError("The workbook contains no rows with a confirmed Official Afrobeats Chart (United Kingdom) match.")

    for column in ("normalized_title", "shortlist_artists", "cc"):
        observations[column] = observations[column].fillna("").astype(str).str.strip()
    observations["week_end"] = pd.to_datetime(observations["week_end"], errors="coerce")
    for column in ("best_rank", "spotify_ids", "streams_sum"):
        observations[column] = pd.to_numeric(observations[column], errors="coerce")
    observations["song_artist_key"] = observations["normalized_title"] + "\x1f" + observations["shortlist_artists"]
    catalog = matches[["song_artist_key", "display_title", "artists", "spotify_id_count", "version_review_required"]]
    if "version_review_required" not in matches:
        matches["version_review_required"] = ""
        catalog = matches[["song_artist_key", "display_title", "artists", "spotify_id_count", "version_review_required"]]
    observations = observations.merge(catalog, on="song_artist_key", how="left", validate="many_to_one", indicator=True)
    unmatched = int(observations["_merge"].eq("left_only").sum())
    if unmatched:
        raise ValueError(f"{unmatched:,} workbook observations do not match a validated song–artist combination.")
    observations = observations.drop(columns="_merge")
    observations["market_name"] = observations["cc"].str.lower().map(COUNTRY_NAMES).fillna("Unmapped chart")
    observations["artist_list"] = observations["artists"].apply(split_artists)

    for column in ("market_code",):
        early_latest[column] = early_latest[column].fillna("").astype(str).str.strip()
    for column in ("early_12_snapshot_songs", "latest_12_snapshot_songs", "change_in_song_breadth"):
        early_latest[column] = pd.to_numeric(early_latest[column], errors="coerce")
    early_latest["market_name"] = early_latest["market_code"].str.lower().map(COUNTRY_NAMES).fillna("Unmapped chart")
    for column in ("Priority", "Matched songs", "Chart appearances", "Weeks present", "Median best rank"):
        shortlist[column] = pd.to_numeric(shortlist[column], errors="coerce")
    shortlist = shortlist.loc[shortlist["Priority"].notna()].copy()
    return matches, observations, early_latest, shortlist


def split_artists(value):
    return [name.strip() for name in re.split(r"\s*[|;/&,]\s*", str(value)) if name.strip()]


def chart_layout(height=350, **kwargs):
    layout = dict(
        template="plotly_dark",
        height=height,
        margin=dict(l=50, r=34, t=64, b=42),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        colorway=PALETTE,
        font=dict(family="Inter, Aptos, Segoe UI, sans-serif", color=TEXT, size=11),
        title_font=dict(size=14, color="#F7F4FF"),
        title_x=0.02,
        title_xanchor="left",
        title_y=0.98,
        title_yanchor="top",
        legend=dict(bgcolor="rgba(17,16,26,.75)", font=dict(color=TEXT), bordercolor="rgba(160,145,210,.14)", borderwidth=1),
        hoverlabel=dict(bgcolor="#171522", bordercolor="#6F5AA5", font=dict(color="#FFFFFF", family="Inter, Aptos, sans-serif", size=11)),
        xaxis=dict(gridcolor="rgba(150,143,179,.12)", zerolinecolor="rgba(175,162,207,.3)", title_font_color=MUTED),
        yaxis=dict(gridcolor="rgba(150,143,179,.10)", zerolinecolor="rgba(175,162,207,.3)", title_font_color=MUTED),
    )
    layout.update(kwargs)
    return layout


def section_heading(kicker, title, description=None):
    description_html = f'<p>{escape(str(description))}</p>' if description else ""
    st.markdown(
        f'<div class="section-heading"><div class="eyebrow">{escape(str(kicker))}</div>'
        f'<h2>{escape(str(title))}</h2>{description_html}</div>',
        unsafe_allow_html=True,
    )


def panel_heading(title, detail=None):
    detail_html = f"<span>{escape(str(detail))}</span>" if detail else ""
    st.markdown(
        f'<div class="panel-heading"><strong>{escape(str(title))}</strong>{detail_html}</div>',
        unsafe_allow_html=True,
    )


def render_kpi_grid(items, columns=None):
    columns = columns or len(items)
    cols = st.columns(columns, gap="small")
    for index, (label, value, detail, icon) in enumerate(items):
        with cols[index % columns]:
            st.markdown(
                f'<div class="kpi-card" style="--card-accent:{PALETTE[index % len(PALETTE)]}"><div class="kpi-top"><span class="kpi-icon">{escape(str(icon))}</span>'
                f'<span class="kpi-label">{escape(str(label))}</span></div>'
                f'<div class="kpi-value">{escape(str(value))}</div>'
                f'<div class="kpi-detail">{escape(str(detail))}</div></div>',
                unsafe_allow_html=True,
            )


def render_market_rank_cards(summary, limit=5):
    if summary.empty:
        st.info("No matched-song country observations match the active filters.")
        return
    ranked = summary.sort_values(
        ["matched_song_artist_pairs", "song_market_snapshot_observations", "market_name"],
        ascending=[False, False, True],
    ).head(limit)
    max_value = max(1, int(ranked["matched_song_artist_pairs"].max()))
    for index, row in enumerate(ranked.itertuples(index=False), start=1):
        ratio = max(4, int(100 * row.matched_song_artist_pairs / max_value))
        st.markdown(
            f'<div class="rank-card"><div class="rank-head"><span class="rank-no">{index:02d}</span>'
            f'<span class="rank-name">{escape(str(row.market_name))}</span>'
            f'<span class="rank-value">{int(row.matched_song_artist_pairs):,}</span></div>'
            f'<div class="rank-sub">matched combinations · {int(row.song_market_snapshot_observations):,} chart observations · {int(row.weeks_with_presence):,} dates</div>'
            f'<div class="rank-track"><span style="width:{ratio}%"></span></div></div>',
            unsafe_allow_html=True,
        )


def render_opportunity_card(row, label=None):
    title = label or str(row["Market"])
    priority = "Domestic benchmark" if str(row["Market"]).casefold() == "nigeria" else f"Priority {int(row['Priority'])}"
    detail = escape(str(row.get("Reason for inclusion", "")))
    st.markdown(
        f'<div class="rank-card"><div class="rank-head"><span class="rank-no">{priority}</span>'
        f'<span class="rank-name">{escape(title)}</span><span class="rank-value">{int(row["Chart appearances"]):,}</span></div>'
        f'<div class="rank-sub">{int(row["Matched songs"]):,} matched songs · {int(row["Weeks present"]):,} weeks present · median best rank {float(row["Median best rank"]):.1f}</div>'
        f'<div class="panel-copy">{detail}</div></div>',
        unsafe_allow_html=True,
    )


@st.cache_data(ttl=86400, show_spinner=False)
def normalize_artwork_match(value):
    folded = unicodedata.normalize("NFKD", str(value or "")).encode("ascii", "ignore").decode("ascii")
    return " ".join(re.findall(r"[a-z0-9]+", folded.lower()))


@st.cache_data(ttl=86400, max_entries=512, show_spinner=False)
def itunes_track_artwork(track_title, credited_artists):
    """Return cover art only when iTunes matches the exact title and full artist credit."""
    expected_title = normalize_artwork_match(track_title)
    artist_credits = [normalize_artwork_match(name) for name in split_artists(credited_artists)]
    expected_artists = tuple(sorted(name for name in artist_credits if name))
    unavailable = {
        "artwork_url": "", "store_url": "", "source": "Apple iTunes Search API",
        "collection_name": "", "matched_title": "", "matched_artist": "",
        "match_confidence": "None", "verification_status": "Placeholder — no exact match",
    }
    if not expected_title or not expected_artists:
        return unavailable
    try:
        query = urlencode({
            "term": f"{track_title} {artist_credits[0]}",
            "entity": "song",
            "limit": 20,
            "country": "us",
        })
        request = Request(
            f"https://itunes.apple.com/search?{query}",
            headers={"User-Agent": "GlobalAfrobeatsMarketIntelligence/1.0"},
        )
        with urlopen(request, timeout=4.0) as response:
            payload = json.loads(response.read(1_000_000).decode("utf-8"))
        for result in payload.get("results", []):
            # Ignore non-song entities and require the full credited artist set;
            # matching only a lead artist can attach the wrong collaboration art.
            if result.get("wrapperType") != "track" or result.get("kind") != "song":
                continue
            if normalize_artwork_match(result.get("trackName")) != expected_title:
                continue
            matched_artists = tuple(sorted(
                name for name in (
                    normalize_artwork_match(part)
                    for part in split_artists(result.get("artistName", ""))
                ) if name
            ))
            if matched_artists != expected_artists:
                continue
            artwork_url = str(result.get("artworkUrl100", "")).strip()
            parsed = urlparse(artwork_url)
            store_url = str(result.get("trackViewUrl", "")).strip()
            store_parsed = urlparse(store_url)
            if (parsed.scheme == "https" and parsed.hostname and parsed.hostname.endswith("mzstatic.com")
                    and store_parsed.scheme == "https" and store_parsed.hostname
                    and store_parsed.hostname.endswith("apple.com")):
                return {
                    "artwork_url": artwork_url,
                    "store_url": store_url,
                    "source": "Apple iTunes Search API",
                    "collection_name": str(result.get("collectionName", "")),
                    "matched_title": str(result.get("trackName", "")),
                    "matched_artist": str(result.get("artistName", "")),
                    "match_confidence": "High — exact normalized title + full artist credit",
                    "verification_status": "Verified — exact track result",
                }
    except Exception:
        return {
            **unavailable,
            "match_confidence": "Not assessed",
            "verification_status": "Placeholder — lookup unavailable",
        }
    return unavailable


def resolve_itunes_artwork(track_records):
    unique_keys = list(dict.fromkeys(
        (str(title or "").strip(), str(artists or "").strip())
        for title, artists in track_records
    ))
    if not unique_keys:
        return {}
    artworks = {}
    with ThreadPoolExecutor(max_workers=min(4, len(unique_keys))) as pool:
        futures = {pool.submit(itunes_track_artwork, *key): key for key in unique_keys}
        for future in as_completed(futures):
            key = futures[future]
            try:
                artworks[key] = future.result()
            except Exception:
                artworks[key] = {
                    "artwork_url": "", "store_url": "", "source": "Apple iTunes Search API",
                    "collection_name": "", "matched_title": "", "matched_artist": "",
                    "match_confidence": "Not assessed",
                    "verification_status": "Placeholder — lookup unavailable",
                }
    return artworks


def render_artwork_audit():
    """Show a compact audit of image matches used by the visible track shelves."""
    audit = st.session_state.get("gami_artwork_audit", {})
    if not audit:
        return
    rows = []
    for (track_title, credited_artists), match in sorted(audit.items()):
        rows.append({
            "Track title": track_title,
            "Credited artist": credited_artists,
            "Artwork source": (
                f"{match.get('source', 'Apple iTunes Search API')} · {match.get('collection_name')}"
                if match.get("artwork_url") and match.get("collection_name")
                else match.get("source", "Apple iTunes Search API")
            ),
            "Artwork URL": match.get("artwork_url", ""),
            "Match confidence": match.get("match_confidence", "Not assessed"),
            "Verification status": match.get("verification_status", "Placeholder — no exact match"),
        })
    with st.expander(f"Artwork accuracy audit · {len(rows)} visible catalogue matches", expanded=False):
        st.caption("Images appear only for exact normalized title and full credited-artist matches to an iTunes song result. All other entries retain designed placeholders.")
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch", key="gami_artwork_audit_table")


def build_music_catalogue(matches, observations):
    """Prepare display-ready track cards from the validated workbook rows and active observations."""
    catalogue_columns = [
        "song_artist_key", "display_title", "artists", "spotify_id_count", "spotify_track_ids",
        "chart_observations", "country_markets", "snapshot_dates", "global_observations", "last_seen",
    ]
    catalogue = matches[[
        "song_artist_key", "display_title", "artists", "spotify_id_count", "spotify_track_ids",
    ]].drop_duplicates("song_artist_key").copy()
    country_observations, global_observations = split_global_markets(observations)
    if country_observations.empty:
        country_summary = pd.DataFrame(columns=["song_artist_key", "chart_observations", "country_markets", "snapshot_dates", "last_seen"])
    else:
        country_summary = country_observations.groupby("song_artist_key", as_index=False).agg(
            chart_observations=("song_artist_key", "size"),
            country_markets=("market_name", "nunique"),
            snapshot_dates=("week_end", "nunique"),
            last_seen=("week_end", "max"),
        )
    if global_observations.empty:
        global_summary = pd.DataFrame(columns=["song_artist_key", "global_observations"])
    else:
        global_summary = global_observations.groupby("song_artist_key", as_index=False).size().rename(columns={"size": "global_observations"})
    catalogue = catalogue.merge(country_summary, on="song_artist_key", how="left", validate="one_to_one")
    catalogue = catalogue.merge(global_summary, on="song_artist_key", how="left", validate="one_to_one")
    for column in ("chart_observations", "country_markets", "snapshot_dates", "global_observations"):
        catalogue[column] = pd.to_numeric(catalogue[column], errors="coerce").fillna(0).astype(int)
    catalogue["last_seen"] = pd.to_datetime(catalogue["last_seen"], errors="coerce")
    return catalogue if not catalogue.empty else pd.DataFrame(columns=catalogue_columns)


def render_track_collection(title, subtitle, tracks, metric="chart_observations", metric_label="country observations", limit=4):
    st.markdown(
        f'<div class="playlist-heading"><strong>{escape(str(title))}</strong><span>{escape(str(subtitle))}</span></div>',
        unsafe_allow_html=True,
    )
    if tracks.empty:
        st.info("No validated track matches appear in this collection under the current filters.")
        return
    rows = tracks.head(limit).copy()
    lookup_keys = list(zip(rows["display_title"].fillna("").astype(str), rows["artists"].fillna("").astype(str)))
    artwork = resolve_itunes_artwork(lookup_keys)
    audit = st.session_state.setdefault("gami_artwork_audit", {})
    audit.update(artwork)
    columns = st.columns(min(4, len(rows)), gap="small")
    for index, row in enumerate(rows.itertuples(index=False), start=1):
        lookup = artwork.get((str(row.display_title), str(row.artists)), {})
        image_url = lookup.get("artwork_url", "")
        store_url = lookup.get("store_url", "")
        if image_url and store_url:
            cover = (
                f'<a href="{escape(store_url, quote=True)}" target="_blank" rel="noopener noreferrer" '
                f'aria-label="View {escape(str(row.display_title), quote=True)} in the iTunes Store">'
                f'<img src="{escape(image_url, quote=True)}" alt="Album artwork for {escape(str(row.display_title), quote=True)}"></a>'
            )
            artwork_credit = (
                f'<div class="artwork-credit"><a href="{escape(store_url, quote=True)}" target="_blank" '
                'rel="noopener noreferrer">View in iTunes · Artwork provided courtesy of iTunes</a></div>'
            )
        else:
            monogram = escape(str(row.display_title)[:1].upper() or "♫")
            cover = f'<div class="cover-placeholder"><b>{monogram}</b><small>ARTWORK UNAVAILABLE</small></div>'
            artwork_credit = ""
        observation_chips = (
            f'<span>{int(row.country_markets):,} country markets</span>'
            f'<span>{int(getattr(row, metric)):,} {escape(metric_label)}</span>'
        )
        if metric != "global_observations" and int(row.global_observations) > 0:
            observation_chips += f'<span>{int(row.global_observations):,} Global Chart</span>'
        with columns[(index - 1) % len(columns)]:
            st.markdown(
                f'<div class="track-tile"><div class="track-cover">{cover}</div>'
                f'<div class="track-chip">Validated United Kingdom chart match</div>'
                f'<div class="track-tile-title">{escape(str(row.display_title))}</div>'
                f'<div class="track-tile-artist">{escape(str(row.artists))}</div>'
                f'<div class="track-tile-stats">{observation_chips}</div>{artwork_credit}</div>',
                unsafe_allow_html=True,
            )


def render_artist_discovery_cards(artists, limit=6):
    if artists.empty:
        st.info("No credited artists have matched country-chart observations under the current filters.")
        return
    ranked = artists.head(limit)
    columns = st.columns(3, gap="small")
    for index, row in enumerate(ranked.itertuples(index=False), start=1):
        artist = str(row.artist)
        initials = escape("".join(part[0] for part in artist.split()[:2]).upper() or "♪")
        with columns[(index - 1) % len(columns)]:
            st.markdown(
                f'<div class="artist-tile"><div class="artist-top"><div class="artist-avatar">{initials}</div>'
                f'<div><div class="artist-tile-rank">#{index:02d} · matched visibility</div>'
                f'<div class="artist-tile-name">{escape(artist)}</div></div></div>'
                f'<div class="artist-metrics"><b>{int(row.matched_song_artist_pairs):,}</b> matched pairs · '
                f'<b>{int(row.country_markets):,}</b> country markets<br>'
                f'<b>{int(row.credited_song_market_snapshots):,}</b> credited country observations</div></div>',
                unsafe_allow_html=True,
            )


def show_header(section, date_range=None, selected_markets=None, market_options=None, match_count=0,
                matched_ids=0, country_markets=0, observation_count=0, snapshot_count=0, display_name=""):
    if section != "Overview":
        section_heading("Afrobeats Beyond Borders · Global Market Intelligence", section)
        return
    if isinstance(date_range, (tuple, list)):
        start = date_range[0] if len(date_range) > 0 else None
        end = date_range[1] if len(date_range) > 1 else None
        if start is not None and end is not None:
            period = f"{start:%b %d, %Y} – {end:%b %d, %Y}"
        elif start is not None:
            period = f"From {start:%b %d, %Y} · choose an end date"
        elif end is not None:
            period = f"Through {end:%b %d, %Y} · choose a start date"
        else:
            period = "Select a reporting period"
    elif date_range is not None:
        period = f"Through {date_range:%b %d, %Y}"
    else:
        period = "Dataset coverage"
    if selected_markets is None:
        market_context = "Awaiting data"
    elif market_options and len(selected_markets) == len(market_options):
        market_context = f"All {len(selected_markets):,} markets"
    else:
        market_context = f"{len(selected_markets):,} market(s) selected"
    validated = match_count > 0
    status = "Workbook validated" if validated else "Research data unavailable"
    today = datetime.now().astimezone().strftime("%A, %B %d, %Y")
    display_name = " ".join(str(display_name or "").split()).title()
    name_initials = "".join(part[0] for part in display_name.split()[:2]).upper() or "♫"
    is_overview = section == "Overview"
    hero_metrics = [
        ("Validated pairs", f"{match_count:,}"),
        ("Spotify IDs", f"{matched_ids:,}"),
        ("Country markets", f"{country_markets:,}"),
        ("Observations", f"{observation_count:,}"),
        ("Selected chart dates", f"{snapshot_count:,}"),
    ]
    metrics_html = "".join(
        f'<div class="hero-metric"><div class="hero-metric-label">{escape(label)}</div>'
        f'<span class="hero-metric-value">{escape(value)}</span></div>'
        for label, value in hero_metrics
    )
    if is_overview:
        if display_name:
            welcome_title = f'<h1 class="welcome-heading">Welcome,<br><span>{escape(display_name)}</span></h1>'
        else:
            welcome_title = '<h1 class="welcome-heading">Your music<br><span>intelligence workspace</span></h1>'
        hero_copy = (
            '<div class="eyebrow">AFROBEATS BEYOND BORDERS · GLOBAL MARKET INTELLIGENCE</div>'
            f'{welcome_title}'
            '<p>Explore the validated chart footprint of Afrobeats across international markets. '
            'This research workspace maps visibility in Spotify charts using confirmed United Kingdom chart matches.</p>'
        )
        metrics_section = f'<div class="hero-metrics">{metrics_html}</div>'
        metrics_note = '<span>Workbook KPIs are full-sample totals; filter-dependent measures are shown below.</span>'
    else:
        hero_copy = (
            '<div class="eyebrow">Spotify chart intelligence · Portfolio research</div>'
            '<h1 class="hero-compact-title">AFROBEATS BEYOND BORDERS<span class="hero-title-sub">GLOBAL MARKET INTELLIGENCE</span></h1>'
        )
        metrics_section = ""
        metrics_note = ""
    profile_name = escape(display_name) if display_name else "NAME NOT SET"
    hero_class = "hero hero-overview" if is_overview else "hero"
    waveform_bars = [21, 43, 29, 62, 40, 76, 52, 35, 68, 44, 82, 51, 31, 61, 39, 72, 46, 27, 55, 36, 66, 43, 24]
    waveform = "".join(f'<span style="height:{height}px"></span>' for height in waveform_bars)
    st.markdown(
        f'<div class="{hero_class}"><div class="hero-grid"><div><div class="hero-status"><i class="hero-status-dot"></i>{status}</div>'
        f'{hero_copy}</div><div class="hero-side"><div class="waveform" aria-hidden="true">{waveform}</div>'
        f'<div class="profile-panel"><div class="profile-avatar">{escape(name_initials)}</div><div><div class="profile-name">{profile_name}</div><div class="profile-date">{escape(today)}</div></div></div></div></div>'
        f'{metrics_section}'
        f'<div class="hero-context"><span>Sidebar chart dates · {escape(period)}</span>'
        f'<span>Sidebar markets · {escape(market_context)}</span><span>Current view · {escape(section)}</span>'
        f'{metrics_note}</div></div>',
        unsafe_allow_html=True,
    )
    st.write("")
    if section not in {"Overview", "Top Five International Artists", "Popularity vs Streaming",
                       "Revenue & Commercial Opportunities", "Strategic Recommendations"}:
        st.subheader(section)


def split_global_markets(data):
    is_global = data["cc"].astype("string").str.casefold().eq("global")
    return data.loc[~is_global].copy(), data.loc[is_global].copy()


def metric_row(matches, observations):
    country_observations, global_observations = split_global_markets(observations)
    markets = country_observations["market_name"].nunique()
    snapshots = observations["week_end"].nunique()
    spotify_ids = matches["spotify_id_count"].sum(min_count=1)
    values = [
        ("Matched song–artist pairs", f"{len(matches):,}", "Confirmed matches to the Official Afrobeats Chart (United Kingdom); not a universal genre label"),
        ("Matched Spotify IDs", format_total(spotify_ids), "IDs grouped under the validated song–artist combinations"),
        ("Country markets with presence", f"{markets:,}", "Observed in workbook rows under the current date and market filters"),
        ("Selected chart dates", f"{snapshots:,}", "Dates with at least one matched observation under the current filters"),
    ]
    columns = st.columns(4)
    for col, (label, value, help_text) in zip(columns, values):
        col.metric(label, value, help=help_text)
    return len(country_observations), len(global_observations)


def format_total(value):
    return "—" if pd.isna(value) else f"{value:,.0f}"


def filter_research_observations(observations, date_range, selected_markets):
    filtered = observations
    if isinstance(date_range, tuple) and len(date_range) == 2:
        start_date, end_date = map(pd.Timestamp, date_range)
        filtered = filtered.loc[filtered["week_end"].between(start_date, end_date)]
    return filtered.loc[filtered["market_name"].isin(selected_markets)].copy()


def build_research_market_summary(observations):
    columns = [
        "cc", "market_name", "matched_song_artist_pairs", "song_market_snapshot_observations",
        "weeks_with_presence", "median_best_rank", "mean_best_rank", "total_streams",
    ]
    if observations.empty:
        return pd.DataFrame(columns=columns)
    summary = observations.groupby(["cc", "market_name"], as_index=False).agg(
        matched_song_artist_pairs=("song_artist_key", "nunique"),
        song_market_snapshot_observations=("song_artist_key", "size"),
        weeks_with_presence=("week_end", "nunique"),
        median_best_rank=("best_rank", "median"),
        mean_best_rank=("best_rank", "mean"),
        total_streams=("streams_sum", lambda values: values.sum(min_count=1)),
    )
    return summary.sort_values(
        ["matched_song_artist_pairs", "song_market_snapshot_observations", "market_name"],
        ascending=[False, False, True],
    )


def render_research_market_chart(summary, metric, title, chart_key, limit=12):
    if summary.empty:
        st.info("No matched-song country-market observations match the current filters.")
        return
    ranked = summary.sort_values([metric, "market_name"], ascending=[False, True]).head(limit)
    if len(ranked) == 1:
        st.metric(title, format_total(ranked[metric].iloc[0]))
        st.caption("A country comparison chart is omitted because only one market has observations.")
        return
    labels = {
        "matched_song_artist_pairs": "Matched song–artist combinations",
        "song_market_snapshot_observations": "Song appearances by market and date",
        "weeks_with_presence": "Selected chart dates with matched songs",
    }
    label = labels[metric]
    ranked = ranked.sort_values([metric, "market_name"], ascending=[True, False])
    fig = px.bar(
        ranked, x=metric, y="market_name", orientation="h", text=metric,
        color_discrete_sequence=[ACCENT_GOLD], labels={metric: label, "market_name": "Country market"},
        hover_data={metric: ":,.0f", "matched_song_artist_pairs": True,
                    "song_market_snapshot_observations": True, "weeks_with_presence": True},
    )
    fig.update_traces(texttemplate="%{x:,.0f}", textposition="outside", cliponaxis=False)
    fig.update_layout(
        **chart_layout(max(300, min(430, 26 * len(ranked) + 112)), margin=dict(l=30, r=28, t=46, b=38)),
        showlegend=False,
    )
    fig.update_xaxes(tickformat=",d", automargin=True)
    fig.update_yaxes(title=None, automargin=True)
    plot_chart(fig, width="stretch", config=CHART_CONFIG, key=chart_key)


def render_matched_presence_trend(observations):
    country_observations, global_observations = split_global_markets(observations)
    st.markdown("#### Matched-song visibility across selected chart dates")
    global_col, context_col = st.columns([1, 2])
    with global_col:
        st.metric("Global Chart observations", f"{len(global_observations):,}")
    with context_col:
        st.caption("Global Chart is counted separately. Country trend values describe appearances in the matched Spotify sample, not listener totals or market size.")
    if country_observations.empty:
        st.info("No country-market observations match the current date and market filters.")
        return
    trend = country_observations.groupby("week_end", as_index=False).agg(
        matched_song_artist_pairs=("song_artist_key", "nunique"),
        song_market_snapshot_observations=("song_artist_key", "size"),
    ).sort_values("week_end")
    if len(trend) == 1:
        st.metric("Matched song–artist combinations observed", f"{int(trend['matched_song_artist_pairs'].iloc[0]):,}")
        st.caption("A trend chart is omitted because only one selected chart date remains under the filters.")
        return
    fig = px.line(
        trend, x="week_end", y="matched_song_artist_pairs", markers=True,
        labels={"week_end": "Selected chart date", "matched_song_artist_pairs": "Distinct matched song–artist combinations"},
        hover_data={"song_market_snapshot_observations": True},
        title="Distinct matched song–artist combinations visible in country charts",
    )
    fig.update_traces(line_color=ACCENT_TURQUOISE, marker_color=ACCENT_GOLD, line_width=2.5)
    fig.update_layout(**chart_layout(350, margin=dict(l=55, r=24, t=60, b=38)))
    fig.update_yaxes(tickformat=",d", dtick=1, rangemode="tozero", automargin=True)
    plot_chart(fig, width="stretch", config=CHART_CONFIG, key="validated-weekly-presence")
    peak = trend.loc[trend["matched_song_artist_pairs"].idxmax()]
    st.caption(f"The date with the most matches in this selection was {peak.week_end:%d %b %Y}, "
               f"with {peak.matched_song_artist_pairs:,} distinct matched combinations. "
               "The full panel covers 37 dates and 38 Spotify chart categories, including Global Chart.")


def render_market_map(data):
    market_counts = data.groupby(["cc", "market_name"], as_index=False).size().rename(columns={"size": "Observations"})
    market_counts["map_name"] = market_counts["cc"].str.lower().map(COUNTRY_NAMES)
    mapped = market_counts.dropna(subset=["map_name"])
    if mapped.empty:
        st.info("No market codes could be mapped for the geographic view.")
        return
    if mapped["map_name"].nunique() < 2:
        market = mapped["market_name"].iloc[0]
        count = int(mapped["Observations"].iloc[0])
        st.metric(f"Mapped market · {market}", f"{count:,} chart observations")
        st.caption("A world map is omitted when the active filters contain only one mappable country.")
        return
    fig = px.choropleth(
        mapped, locations="map_name", locationmode="country names", color="Observations",
        hover_name="market_name", hover_data={"cc": False, "map_name": False, "Observations": ":,"},
        color_continuous_scale=MAP_SCALE,
        labels={"Observations": "Chart observations"},
        title="Matched-song visibility by country market",
    )
    fig.update_geos(
        scope="world", projection_type="natural earth", bgcolor=PANEL,
        showframe=False, showcoastlines=False, landcolor="#18283B", lakecolor=PANEL,
    )
    fig.update_layout(
        **chart_layout(445, margin=dict(l=8, r=8, t=52, b=8),
                       coloraxis_colorbar=dict(title="Observations", tickfont_color=TEXT)),
        autosize=True,
    )
    plot_chart(fig, width="stretch", config=CHART_CONFIG, key="market-map-coverage")
    st.caption("Country shading counts matched song appearances by market and date. Global Chart is excluded; chart presence does not measure total listening or market size.")


def render_market_bars(data, metric="streams", title="Reported streams by market", limit=12, chart_key=None):
    if metric == "streams":
        values = data.groupby("market_name", as_index=False)["streams"].sum(min_count=1)
        label = "Reported streams (sum)"
    elif metric == "observations":
        values = data.groupby("market_name", as_index=False).size().rename(columns={"size": "observations"})
        metric, label = "observations", "Chart observations"
    else:
        values = data.groupby("market_name", as_index=False)["appearances"].sum(min_count=1)
        label = "Reported appearances (sum)"
    values = values.dropna(subset=[metric])
    if values.empty:
        st.info("No market values are available under the current filters.")
        return
    values = values.sort_values([metric, "market_name"], ascending=[False, True])
    if limit is not None:
        values = values.head(limit)
    if len(values) == 1:
        market = values["market_name"].iloc[0]
        value = values[metric].iloc[0]
        st.metric(f"{market} · {label}", format_total(value))
        st.caption("A ranked chart is omitted when the current selection contains only one market.")
        return
    values = values.sort_values([metric, "market_name"], ascending=[True, False])
    fig = px.bar(values, x=metric, y="market_name", orientation="h", color_discrete_sequence=[ACCENT_BLUE],
                 labels={metric: label, "market_name": "Market"}, title=title,
                 hover_data={metric: ":,.0f"})
    value_format = "%{x:.3s}" if metric == "streams" else "%{x:,.0f}"
    axis_format = ".3s" if metric == "streams" else ",.0f"
    fig.update_traces(texttemplate=value_format, textposition="outside", cliponaxis=False)
    fig.update_layout(
        **chart_layout(max(300, min(410, 25 * len(values) + 110)), margin=dict(l=135, r=78, t=56, b=34)),
        showlegend=False,
    )
    fig.update_xaxes(tickformat=axis_format, automargin=True)
    fig.update_yaxes(title=None, automargin=True)
    plot_chart(
        fig, width="stretch", config=CHART_CONFIG,
        key=chart_key or f"market-bars-{metric}",
    )


def render_time_series(data):
    trend = data.dropna(subset=["week_end"]).groupby("week_end", as_index=False).agg(
        streams=("streams", "sum"), observations=("track_id", "size")
    )
    if trend.empty:
        st.info("No weekly stream totals are available under the current filters.")
        return
    if len(trend) == 1:
        st.metric("Reported streams · selected chart week", format_total(trend["streams"].iloc[0]))
        st.caption("A trend line is omitted when the active date filter contains one chart week. The streams counting window is unconfirmed.")
        return
    fig = px.line(trend, x="week_end", y="streams", markers=False,
                  labels={"week_end": "Chart week", "streams": "Reported streams (sum)"},
                  hover_data={"streams": ":,.0f", "observations": True},
                  title="Reported streaming performance over time")
    fig.update_traces(line_color=ACCENT_TURQUOISE, line_width=2.5)
    fig.update_layout(**chart_layout(350))
    fig.update_yaxes(tickformat=".3s")
    plot_chart(fig, width="stretch", config=CHART_CONFIG, key="market-stream-trend")
    st.caption("Each point sums the supplied streams values for all selected track × market rows sharing that chart week. The source streams counting window has not been confirmed.")


def render_track_rankings(data):
    tracks = data[data["title"].ne("")].groupby(["track_id", "title", "artists"], as_index=False).agg(
        streams=("streams", "sum"), chart_weeks=("week_end", "nunique"), best_rank=("rank", "min")
    )
    top = tracks.nlargest(15, "streams").sort_values("streams", ascending=False)
    if top.empty:
        st.info("No track totals are available under the current filters.")
        return
    st.markdown("#### Ranked tracks")
    display = top.rename(columns={
        "title": "Track", "artists": "Credited artists", "streams": "Reported streams",
        "chart_weeks": "Distinct chart dates", "best_rank": "Best rank",
    })[["Track", "Credited artists", "Reported streams", "Distinct chart dates", "Best rank"]]
    if len(top) < 2:
        st.caption("A ranking chart is omitted because only one track is present in this selection.")
    else:
        chart_data = top.sort_values("streams")
        fig = px.bar(chart_data, x="streams", y="title", orientation="h", color_discrete_sequence=[ACCENT_PURPLE],
                     hover_data={"artists": True, "chart_weeks": True, "best_rank": True, "streams": ":,.0f"},
                     labels={"streams": "Reported streams (sum)", "title": "Track", "artists": "Credited artists",
                             "chart_weeks": "Distinct chart dates", "best_rank": "Best observed rank"},
                     title="Reported streams by track · Top 15")
        fig.update_layout(**chart_layout(420, margin=dict(l=30, r=22, t=50, b=38)), showlegend=False)
        fig.update_traces(marker_color=bar_colors(chart_data["title"]))
        stream_axis(fig, chart_data["streams"].max())
        fig.update_yaxes(automargin=True, tickvals=chart_data["title"],
                         ticktext=chart_data["title"].map(lambda label: label if len(label) <= 20 else label[:19] + "…"))
        plot_chart(fig, width="stretch", config=CHART_CONFIG, key="track-stream-rankings")
    with st.expander("Exact track totals, chart dates and best ranks"):
        st.dataframe(display, width="stretch", height="content", hide_index=True, key="track-performance-table", column_config={
            "Reported streams": st.column_config.NumberColumn(format="%,.0f"),
            "Distinct chart dates": st.column_config.NumberColumn(format="%,.0f"),
            "Best rank": st.column_config.NumberColumn(format="%d"),
        })


def render_artist_performance(data):
    records = data[["artist_list", "streams", "week_end", "track_id"]].explode("artist_list").rename(columns={"artist_list": "artist"})
    records = records[records["artist"].notna() & records["artist"].ne("")]
    artists = records.groupby("artist", as_index=False).agg(
        streams=("streams", "sum"), observed_tracks=("track_id", "nunique"), chart_weeks=("week_end", "nunique")
    )
    top = artists.nlargest(15, "streams").sort_values("streams", ascending=False)
    if top.empty:
        st.info("No artist totals are available under the current filters.")
        return
    st.markdown("#### Ranked artists")
    display = top.rename(columns={
        "artist": "Credited artist", "streams": "Reported streams",
        "observed_tracks": "Distinct tracks", "chart_weeks": "Distinct chart dates",
    })[["Credited artist", "Reported streams", "Distinct tracks", "Distinct chart dates"]]
    if len(top) < 2:
        st.caption("A ranking chart is omitted because only one artist is present in this selection.")
    else:
        chart_data = top.sort_values("streams")
        fig = px.bar(chart_data, x="streams", y="artist", orientation="h", color_discrete_sequence=[ACCENT_BLUE],
                     hover_data={"observed_tracks": True, "chart_weeks": True, "streams": ":,.0f"},
                     labels={"streams": "Reported streams (sum)", "artist": "Credited artist",
                             "observed_tracks": "Distinct chart track IDs", "chart_weeks": "Distinct chart dates"},
                     title="Reported streams by artist · Top 15")
        fig.update_traces(marker_color=bar_colors(chart_data["artist"], {**phase3.ARTIST_COLORS, **phase6.COLORS}))
        fig.update_layout(**chart_layout(420, margin=dict(l=30, r=22, t=50, b=38)), showlegend=False)
        stream_axis(fig, chart_data["streams"].max())
        fig.update_yaxes(automargin=True, tickvals=chart_data["artist"],
                         ticktext=chart_data["artist"].map(lambda label: label if len(label) <= 20 else label[:19] + "…"))
        plot_chart(fig, width="stretch", config=CHART_CONFIG, key="artist-stream-rankings")
    with st.expander("Exact artist totals, tracks and chart dates"):
        st.dataframe(display, width="stretch", height="content", hide_index=True, key="artist-performance-table", column_config={
            "Reported streams": st.column_config.NumberColumn(format="%,.0f"),
            "Distinct tracks": st.column_config.NumberColumn(format="%,.0f"),
            "Distinct chart dates": st.column_config.NumberColumn(format="%,.0f"),
        })
    st.caption("Artist credit strings are split on common separators; collaboration credits can contribute to each listed artist.")


def render_overview(matches, observations, full_observations=None):
    st.session_state["gami_artwork_audit"] = {}
    country_observations, global_observations = split_global_markets(observations)
    section_heading(
        "LIVE FILTER / CHART VISIBILITY",
        "Your current research view",
        "These counts respond to the date and market filters. The five full-workbook totals remain in the welcome panel above.",
    )
    render_kpi_grid([
        ("Country markets", f"{country_observations['market_name'].nunique():,}", "With matched observations in this view", "◎"),
        ("Country observations", f"{len(country_observations):,}", "One appearance per song, market and date", "▦"),
        ("Global Chart observations", f"{len(global_observations):,}", "Kept separate from countries", "◉"),
        ("Dates represented", f"{observations['week_end'].nunique():,}", "Selected chart dates in this view", "◷"),
    ], columns=3)
    catalogue = build_music_catalogue(matches, observations)
    in_view = catalogue.loc[catalogue["chart_observations"].gt(0)]
    featured = in_view.sort_values(["country_markets", "chart_observations", "display_title"], ascending=[False, False, True]).head(4)
    section_heading(
        "FEATURED / VALIDATED MATCHES",
        "Afrobeats tracks in focus",
        "Cards are selected by observed country-chart presence under the current filters. Cover art is shown only after an exact title and full credited-artist match to an iTunes song result; otherwise the card uses a designed placeholder.",
    )
    render_track_collection(
        "Featured Afrobeats",
        "Widest country-chart presence in this view",
        featured,
        metric="chart_observations",
        metric_label="country observations",
        limit=4,
    )
    st.caption("Visit Afrobeats Artists & Tracks for the separate Global Chart shelf and the full matched catalogue.")
    render_artwork_audit()
    st.caption("Spotify chart appearances are visibility in the validated sample; they are not total listeners, revenue, profitability, or market size.")
    section_heading("MARKET VIEW / COUNTRY PRESENCE", "Where the matched tracks appear", "The map and ranked markets below show country-chart presence. Global Chart remains outside the country rankings.")
    summary = build_research_market_summary(country_observations)
    map_column, ranking_column = st.columns([1.35, 1], gap="medium")
    with map_column:
        with st.container(border=True):
            panel_heading("Country visibility map", "Matched chart observations")
            st.markdown('<div class="panel-copy">Geographic distribution of validated song–artist presence. Global Chart is reported in its own card.</div>', unsafe_allow_html=True)
            render_market_map(country_observations)
    with ranking_column:
        with st.container(border=True):
            panel_heading("Leading markets", "Ranked by matched-song breadth")
            st.markdown('<div class="panel-copy">Distinct validated song–artist combinations present under the current filters.</div>', unsafe_allow_html=True)
            render_market_rank_cards(summary, limit=6)
    if not summary.empty:
        leader = summary.sort_values(["matched_song_artist_pairs", "song_market_snapshot_observations"], ascending=False).iloc[0]
        st.markdown(
            f'<div class="insight-card"><span class="eyebrow">RESEARCH READOUT</span><br>'
            f'<strong>{escape(str(leader["market_name"]))}</strong> has the broadest observed matched-song footprint in the current selection '
            f'({int(leader["matched_song_artist_pairs"]):,} combinations across {int(leader["weeks_with_presence"]):,} selected chart dates). '
            'This is chart visibility within the workbook sample, not a measure of listening demand or market size.</div>',
            unsafe_allow_html=True,
        )


def render_global(observations):
    country_observations, global_observations = split_global_markets(observations)
    section_heading(
        "MARKET INTELLIGENCE / TIMELINE",
        "How matched-song visibility changes over selected chart dates",
        "Country-market presence is shown as a date-based trend. The Global Chart remains an independent reporting line.",
    )
    render_kpi_grid([
        ("Country observations", f"{len(country_observations):,}", "Current filters", "▦"),
        ("Global Chart observations", f"{len(global_observations):,}", "Kept separate from countries", "◉"),
        ("Selected chart dates", f"{observations['week_end'].nunique():,}", "Dates represented in selection", "◷"),
    ], columns=3)
    render_matched_presence_trend(observations)


def render_country(observations):
    country_observations, global_observations = split_global_markets(observations)
    summary = build_research_market_summary(country_observations)
    section_heading(
        "MARKET INTELLIGENCE / COUNTRY VIEW",
        "Compare chart presence by country",
        "Ranked chart observations and song breadth describe visibility in this matched sample; they do not estimate market size.",
    )
    render_kpi_grid([
        ("Countries with presence", f"{summary['market_name'].nunique():,}", "Current filters", "◎"),
        ("Country observations", f"{len(country_observations):,}", "Matched song × country × date", "▤"),
        ("Global Chart observations", f"{len(global_observations):,}", "Separate chart entry", "◉"),
    ], columns=3)
    if summary.empty:
        st.info("No matched-song country-market observations match the current filters.")
    else:
        chart_column, rank_column = st.columns([1.35, .9], gap="medium")
        with chart_column:
            with st.container(border=True):
                panel_heading("Country comparison", "Top 12 markets")
                st.markdown('<div class="panel-copy">Number of distinct matched song–artist combinations observed in each country.</div>', unsafe_allow_html=True)
                render_research_market_chart(
                    summary, "matched_song_artist_pairs", "Distinct matched combinations by country",
                    chart_key="country-matched-combinations", limit=12,
                )
        with rank_column:
            with st.container(border=True):
                panel_heading("Leading market cards", "Pairs · observations · dates")
                render_market_rank_cards(summary, limit=5)
        display = summary.rename(columns={
            "market_name": "Country market",
            "matched_song_artist_pairs": "Matched song–artist combinations",
            "song_market_snapshot_observations": "Song appearances by market and date",
            "weeks_with_presence": "Selected chart dates with appearances",
            "median_best_rank": "Median best rank",
            "mean_best_rank": "Mean best rank",
            "total_streams": "Supplied streams sum",
        })[["Country market", "Matched song–artist combinations", "Song appearances by market and date",
           "Selected chart dates with appearances", "Median best rank", "Mean best rank", "Supplied streams sum"]]
        with st.container(border=True):
            panel_heading("Country comparison table", "All countries in current selection")
            st.dataframe(display, width="stretch", height="content", hide_index=True, key="country-research-table", column_config={
                "Matched song–artist combinations": st.column_config.NumberColumn(format="%,.0f"),
                "Song appearances by market and date": st.column_config.NumberColumn(format="%,.0f"),
                "Selected chart dates with appearances": st.column_config.NumberColumn(format="%,.0f"),
                "Median best rank": st.column_config.NumberColumn(format="%.1f"),
                "Mean best rank": st.column_config.NumberColumn(format="%.1f"),
                "Supplied streams sum": st.column_config.NumberColumn(format="%,.0f"),
            })
    global_summary = build_research_market_summary(global_observations)
    st.markdown('<div class="eyebrow" style="margin:1rem 0 .3rem">SEPARATE REPORTING LINE</div>', unsafe_allow_html=True)
    if global_summary.empty:
        with st.container(border=True):
            panel_heading("Global Chart entry", "Not in country rankings")
            st.info("No Global Chart observations match the current filters.")
    else:
        row = global_summary.iloc[0]
        with st.container(border=True):
            panel_heading("Global Chart entry", "Shown independently of countries")
            render_kpi_grid([
                ("Matched pairs", f"{int(row['matched_song_artist_pairs']):,}", "Global Chart", "♫"),
                ("Chart observations", f"{int(row['song_market_snapshot_observations']):,}", "Global Chart entry", "▤"),
                ("Selected chart dates with appearances", f"{int(row['weeks_with_presence']):,}", "Global Chart dates", "◷"),
            ], columns=3)
    st.caption("Appearances measure chart visibility. Supplied stream sums are not listener counts, revenue, or market size; the period covered by each reported stream count is unconfirmed.")


def render_tracks(data):
    countries, global_chart = split_global_markets(data)
    scopes = {}
    if not countries.empty:
        scopes["Selected country charts"] = countries
    if not global_chart.empty:
        scopes["Global Chart"] = global_chart
    scope = st.radio("Data coverage", list(scopes), key="catalogue-chart-scope") if len(scopes) > 1 else next(iter(scopes))
    data = scopes[scope]
    start, end = data["week_end"].min(), data["week_end"].max()
    st.caption(f"Chart dates shown: {start:%d %b %Y} to {end:%d %b %Y}. "
               "Use the sidebar to change the period and countries. Global Chart has its own ranking.")
    section_heading(
        "CATALOGUE / SPOTIFY TOP 200",
        "Which tracks and artists led?",
        f"{scope} · All music in the selected Spotify Top 200 charts. The Afrobeats-only research appears in the benchmark and matched catalogue.",
    )
    st.caption("Distinct chart dates counts the dates on which a track or credited artist appeared under the current filters. "
               "This view uses the full Spotify archive, so the count can exceed 37. The 37-date limit applies "
               "to comparisons that require every geographic chart to be present on the same dates.")
    track_count = data.loc[data["track_id"].ne("") , "track_id"].nunique()
    artist_count = len({artist for credits in data["artist_list"] for artist in credits})
    render_kpi_grid([
        ("Chart observations", f"{len(data):,}", "Under active filters", "▤"),
        ("Distinct Spotify tracks", f"{track_count:,}", "Track IDs in selection", "♫"),
        ("Credited artists", f"{artist_count:,}", "Split from chart credits", "◈"),
    ], columns=3)
    with st.container():
        with st.container(border=True):
            panel_heading("Track performance", "Ranked by supplied streams")
            chart_coverage = "the Global Chart" if scope == "Global Chart" else "the countries you selected"
            st.markdown(f'<div class="panel-copy">Track totals add the reported streams on your selected dates in {chart_coverage}.</div>', unsafe_allow_html=True)
            render_track_rankings(data)
    with st.container():
        with st.container(border=True):
            panel_heading("Artist performance", "Collaborative credits included")
            st.markdown('<div class="panel-copy">Each credited artist gets the full reported streams for a shared song here. Adding the artist totals would count shared songs more than once.</div>', unsafe_allow_html=True)
            render_artist_performance(data)
    st.markdown('<div class="insight-card">These are Spotify Top 200 dataset-wide rankings. The separate workbook-based Afrobeats section uses the 57 validated song–artist combinations matched to the Official Afrobeats Chart (United Kingdom).</div>', unsafe_allow_html=True)


def build_matched_artist_summary(observations):
    columns = ["artist", "matched_song_artist_pairs", "credited_song_market_snapshots", "country_markets"]
    if observations.empty:
        return pd.DataFrame(columns=columns)
    records = observations[["artist_list", "song_artist_key", "cc", "week_end"]].explode("artist_list")
    records = records.rename(columns={"artist_list": "artist"})
    records = records.loc[records["artist"].notna() & records["artist"].ne("")]
    records = records.drop_duplicates(["artist", "song_artist_key", "cc", "week_end"])
    records["market_name"] = records["cc"].astype(str).str.lower().map(COUNTRY_NAMES).fillna("Unmapped chart")
    country_records, _ = split_global_markets(records)
    summary = country_records.groupby("artist", as_index=False).agg(
        matched_song_artist_pairs=("song_artist_key", "nunique"),
        credited_song_market_snapshots=("song_artist_key", "size"),
        country_markets=("cc", "nunique"),
    )
    return summary.sort_values(
        ["matched_song_artist_pairs", "credited_song_market_snapshots", "artist"],
        ascending=[False, False, True],
    )


def render_afrobeats(matches, observations):
    st.session_state["gami_artwork_audit"] = {}
    country_observations, global_observations = split_global_markets(observations)
    section_heading(
        "DISCOVERY / VALIDATED UNITED KINGDOM CHART MATCHES",
        "Artists and tracks in the Afrobeats catalogue",
        "Browse confirmed song–artist matches, their country-chart presence, and credited artist activity. No biographies or audience measures are inferred.",
    )
    artist_names = {artist for values in matches["artists"].apply(split_artists) for artist in values}
    render_kpi_grid([
        ("Validated song–artist pairs", f"{len(matches):,}", "Full workbook · confirmed chart matches", "♫"),
        ("Spotify IDs grouped", format_total(matches["spotify_id_count"].sum(min_count=1)), "Full workbook · version grouping retained", "◉"),
        ("Credited artist names", f"{len(artist_names):,}", "Distinct credited names in catalogue", "◈"),
        ("Country markets", f"{country_observations['market_name'].nunique():,}", "Current date and market filters", "▦"),
        ("Country observations", f"{len(country_observations):,}", "Current date and market filters", "◎"),
        ("Global Chart observations", f"{len(global_observations):,}", "Separate chart entry · active filters", "◎"),
    ], columns=3)
    st.caption("This page follows songs matched to the Official Afrobeats Chart in the United Kingdom and checks where they appeared on Spotify charts. "
               "Global Chart has its own shelf. Shared songs appear under each credited artist.")

    catalogue = build_music_catalogue(matches, observations)
    country_tracks = catalogue.loc[catalogue["chart_observations"].gt(0)]
    section_heading("PLAYLIST SHELVES / FILTERED SAMPLE", "Browse the matched catalogue", "Each shelf uses the validated workbook matches. Collection labels are browsing groupings, not commercial rankings or claims of audience growth.")
    render_track_collection(
        "Global Afrobeats Radar",
        "Global Chart visibility · current filters",
        catalogue.loc[catalogue["global_observations"].gt(0)].sort_values(["global_observations", "display_title"], ascending=[False, True]),
        metric="global_observations", metric_label="Global Chart observations",
    )
    render_track_collection(
        "Emerging Afrobeats",
        "Discovery shelf · validated matches, not a breakout ranking",
        country_tracks.sort_values(["last_seen", "display_title"], ascending=[False, True]),
        metric="chart_observations", metric_label="country observations",
    )
    render_track_collection(
        "International Chart Presence",
        "Sorted by distinct country markets observed",
        country_tracks.sort_values(["country_markets", "chart_observations", "display_title"], ascending=[False, False, True]),
        metric="chart_observations", metric_label="country observations",
    )
    render_track_collection(
        "Top Matched Tracks",
        "Sorted by country song appearances by market and date",
        country_tracks.sort_values(["chart_observations", "display_title"], ascending=[False, True]),
        metric="chart_observations", metric_label="country observations",
    )
    render_artwork_audit()

    artists = build_matched_artist_summary(country_observations)
    section_heading("ARTIST DISCOVERY / CREDITED PERFORMANCE", "Artists across the matched catalogue", "Cards show credited workbook artists and supported chart-presence metrics. Initials are design markers, not artist portraits.")
    render_artist_discovery_cards(artists, limit=6)

    chart_tracks, chart_artists = st.columns(2, gap="medium")
    with chart_tracks:
        with st.container(border=True):
            panel_heading("Track performance", "Country chart observations")
            if len(country_tracks) < 2:
                if country_tracks.empty:
                    st.info("No matched country-chart observations for tracks under the current filters.")
                else:
                    row = country_tracks.iloc[0]
                    st.metric(str(row["display_title"]), f"{int(row['chart_observations']):,} country observations")
                    st.caption("A ranking chart is omitted because only one matched combination remains.")
            else:
                top_tracks = country_tracks.nlargest(12, "chart_observations").sort_values("chart_observations", ascending=True).copy()
                top_tracks["track_label"] = top_tracks["display_title"] + " · " + top_tracks["artists"]
                fig = px.bar(
                    top_tracks, x="chart_observations", y="track_label", orientation="h", text="chart_observations",
                    color_discrete_sequence=[ACCENT_TURQUOISE],
                    labels={"chart_observations": "Country chart observations", "track_label": "Song · credited artist"},
                    hover_data={"country_markets": True, "snapshot_dates": True, "chart_observations": ":,.0f"},
                )
                fig.update_traces(texttemplate="%{x:,.0f}", textposition="outside", cliponaxis=False,
                                  marker_color=bar_colors(top_tracks["song_artist_key"]))
                fig.update_layout(**chart_layout(390, margin=dict(l=36, r=28, t=40, b=38)), showlegend=False)
                fig.update_xaxes(tickformat=",d", automargin=True)
                fig.update_yaxes(title=None, automargin=True, tickvals=top_tracks["track_label"],
                                 ticktext=top_tracks["track_label"].map(lambda label: label if len(label) <= 20 else label[:19] + "…"))
                plot_chart(fig, width="stretch", config=CHART_CONFIG, key="validated-track-performance")
    with chart_artists:
        with st.container(border=True):
            panel_heading("Artist performance", "Credited country observations")
            if len(artists) < 2:
                if artists.empty:
                    st.info("No matched country-chart observations for artists under the current filters.")
                else:
                    st.metric(str(artists.iloc[0]["artist"]), f"{int(artists.iloc[0]['credited_song_market_snapshots']):,} observations")
                    st.caption("A ranking chart is omitted because only one credited artist has observations.")
            else:
                top_artists = artists.head(12).sort_values("credited_song_market_snapshots", ascending=True)
                fig = px.bar(
                    top_artists, x="credited_song_market_snapshots", y="artist", orientation="h",
                    text="credited_song_market_snapshots", color_discrete_sequence=[ACCENT_PURPLE],
                    labels={"credited_song_market_snapshots": "Credited country observations", "artist": "Credited artist"},
                    hover_data={"matched_song_artist_pairs": True, "country_markets": True},
                )
                fig.update_traces(texttemplate="%{x:,.0f}", textposition="outside", cliponaxis=False)
                fig.update_traces(marker_color=top_artists["artist"].map({**phase3.ARTIST_COLORS, **phase6.COLORS}).fillna(ACCENT_PURPLE))
                fig.update_layout(**chart_layout(390, margin=dict(l=36, r=28, t=40, b=38)), showlegend=False)
                fig.update_xaxes(tickformat=",d", automargin=True)
                fig.update_yaxes(title=None, automargin=True)
                plot_chart(fig, width="stretch", config=CHART_CONFIG, key="validated-artist-performance")

    with st.expander(f"Full validated match catalogue · {len(matches):,} song–artist pairs"):
        catalog = matches.sort_values(["display_title", "artists"]).rename(columns={
            "display_title": "Song",
            "artists": "Credited artists",
            "spotify_id_count": "Spotify IDs grouped",
            "release_dates": "Release dates in shortlist",
            "version_review_required": "Version review required",
        })[["Song", "Credited artists", "Spotify IDs grouped", "Release dates in shortlist", "Version review required"]]
        st.dataframe(catalog, width="stretch", height="content", row_height=38, hide_index=True, key="validated-match-catalog", column_config={
            "Song": st.column_config.TextColumn(width="medium"),
            "Credited artists": st.column_config.TextColumn(width="large"),
            "Spotify IDs grouped": st.column_config.NumberColumn(width="small", format="%d"),
            "Release dates in shortlist": st.column_config.TextColumn(width="medium"),
            "Version review required": st.column_config.TextColumn(width="small"),
        })
        st.caption("Ten combinations contain multiple Spotify IDs. They are grouped for market counting; exact recording/version equivalence was not independently confirmed.")


def render_track_market_charts(observations, matches):
    st.markdown("#### Country visibility for one matched song–artist combination")
    if matches.empty:
        st.info("No validated song–artist combinations are available in the workbook.")
        return

    matches = matches.sort_values(["display_title", "artists"])
    labels = dict(zip(matches["song_artist_key"], matches["display_title"] + " · " + matches["artists"]))
    song_artist_key = st.selectbox(
        "Select a matched song–artist combination",
        matches["song_artist_key"].tolist(),
        format_func=lambda value: labels[value],
        key="growth-validated-song-selector",
    )
    selected = matches.loc[matches["song_artist_key"].eq(song_artist_key)].iloc[0]
    selected_observations = observations.loc[observations["song_artist_key"].eq(song_artist_key)]
    country_observations, global_observations = split_global_markets(selected_observations)
    st.markdown(f"**{selected['display_title']}**")
    st.caption(selected["artists"])
    total_col, global_col = st.columns(2)
    total_col.metric("Selected song appearances by market and date", f"{len(country_observations):,}")
    global_col.metric("Global Chart observations", f"{len(global_observations):,}")
    if selected_observations.empty:
        st.info("No matching chart observations for this song under the current date and market filters.")
        return
    if country_observations.empty:
        st.info("No country-market observations for this song under the current filters. Global Chart remains separate.")
        return

    country_counts = country_observations.groupby("market_name", as_index=False).size().rename(
        columns={"size": "Song appearances by market and date"}
    ).sort_values("Song appearances by market and date", ascending=False)
    if len(country_counts) == 1:
        market = country_counts["market_name"].iloc[0]
        count = int(country_counts["Song appearances by market and date"].iloc[0])
        st.metric(f"Country market · {market}", f"{count:,} observations")
        st.caption("A country chart is omitted because this combination appears in only one country market under the current filters.")
        return

    st.markdown("##### Song appearances by market and date by country")
    chart_data = country_counts.sort_values("Song appearances by market and date")
    fig = px.bar(
        chart_data, x="Song appearances by market and date", y="market_name", orientation="h",
        text="Song appearances by market and date", color_discrete_sequence=[ACCENT_GOLD],
        labels={"Song appearances by market and date": "Song appearances by market and date", "market_name": "Country market"},
    )
    colors = bar_colors(chart_data["market_name"])
    if len(set(colors)) == 1:
        colors[-1] = PALETTE[(PALETTE.index(colors[-1]) + 1) % len(PALETTE)]
    fig.update_traces(texttemplate="%{x:,.0f}", textposition="outside", cliponaxis=False,
                      marker_color=colors)
    fig.update_layout(
        **chart_layout(max(300, min(490, 25 * len(country_counts) + 100)), margin=dict(l=30, r=28, t=44, b=38)),
        showlegend=False,
    )
    fig.update_xaxes(tickformat=",d", automargin=True)
    fig.update_yaxes(automargin=True)
    plot_chart(fig, width="stretch", config=CHART_CONFIG, key="growth-validated-song-market-chart")


def render_opportunities(observations, early_latest, shortlist, matches, selected_markets):
    section_heading(
        "PRELIMINARY SCREEN / WORKBOOK PRIORITIES",
        "Growth opportunities",
        "Workbook-ranked international markets are presented alongside a separate Nigeria domestic benchmark and a separate Global Chart line.",
    )

    selected_shortlist = shortlist.loc[shortlist["Market"].isin(selected_markets)].sort_values("Priority").copy()
    international = selected_shortlist.loc[~selected_shortlist["Market"].astype(str).str.casefold().eq("nigeria")].copy()
    nigeria_shortlist = selected_shortlist.loc[selected_shortlist["Market"].astype(str).str.casefold().eq("nigeria")]
    section_heading("INTERNATIONAL / WORKBOOK SHORTLIST", "Prioritized international markets", "Priority order and metrics below are copied from the validated workbook; this is a screening list, not a market-size estimate.")
    if international.empty:
        st.info("No international workbook-shortlist markets match the current sidebar market filter.")
    else:
        opportunity_columns = st.columns(3, gap="small")
        for index, (_, row) in enumerate(international.head(6).iterrows()):
            with opportunity_columns[index % 3]:
                render_opportunity_card(row)
        with st.container(border=True):
            panel_heading("International shortlist register", "Workbook values · full 37-date comparison")
            display_international = international.rename(columns={"Market": "International market"})
            st.dataframe(display_international, width="stretch", height="content", hide_index=True, key="validated-opportunity-shortlist", column_config={
                "Priority": st.column_config.NumberColumn(format="%d"),
                "Matched songs": st.column_config.NumberColumn(format="%,.0f"),
                "Chart appearances": st.column_config.NumberColumn(format="%,.0f"),
                "Weeks present": st.column_config.NumberColumn(format="%,.0f"),
                "Median best rank": st.column_config.NumberColumn(format="%.1f"),
            })

    section_heading("DOMESTIC BENCHMARK", "Nigeria", "Shown separately from international shortlist entries. Values describe chart visibility in the workbook sample.")
    if not nigeria_shortlist.empty:
        with st.container(border=True):
            panel_heading("Nigeria · domestic benchmark", "Workbook shortlist values")
            render_opportunity_card(nigeria_shortlist.iloc[0], label="Nigeria")
    else:
        nigeria_observations = observations.loc[observations["market_name"].astype(str).str.casefold().eq("nigeria")]
        nigeria_summary = build_research_market_summary(nigeria_observations)
        if nigeria_summary.empty:
            st.info("Nigeria is outside the current market selection or has no observations under the current date filter.")
        else:
            row = nigeria_summary.iloc[0]
            with st.container(border=True):
                panel_heading("Nigeria · domestic benchmark", "Current observation filter")
                render_kpi_grid([
                    ("Matched songs", f"{int(row['matched_song_artist_pairs']):,}", "Nigeria country chart", "♫"),
                    ("Chart observations", f"{int(row['song_market_snapshot_observations']):,}", "Selected dates", "▤"),
                    ("Dates present", f"{int(row['weeks_with_presence']):,}", "Selected dates", "◷"),
                ], columns=3)
                st.caption("A current-filter comparison only; workbook shortlist priority metrics are not inferred for this market.")

    st.caption("The workbook opportunity shortlist and early/latest comparisons use the full 37-date period. Sidebar dates affect the observation-based selected-track chart; market selection limits which country rows are displayed.")

    section_heading("BREADTH CHANGE / DESCRIPTIVE", "Earlier Period versus Recent Period", "Compare distinct matched song–artist combinations. Earlier Period: 4 January to 7 November 2024. Recent Period: 4 December 2025 to 8 October 2026. Each period uses 12 selected chart dates.")
    all_country_changes = early_latest.loc[
        ~early_latest["market_code"].astype(str).str.casefold().eq("global")
        & early_latest["market_name"].isin(selected_markets)
    ].copy()
    nigeria_change = all_country_changes.loc[all_country_changes["market_name"].astype(str).str.casefold().eq("nigeria")]
    international_changes = all_country_changes.loc[~all_country_changes["market_name"].astype(str).str.casefold().eq("nigeria")].copy()
    if international_changes.empty:
        st.info("No international country comparison matches the current market filter.")
    else:
        international_changes["absolute_change"] = international_changes["change_in_song_breadth"].abs()
        international_changes = international_changes.nlargest(12, "absolute_change").drop(columns="absolute_change")
        international_changes = international_changes.sort_values(["change_in_song_breadth", "market_name"])
        with st.container(border=True):
            panel_heading("International breadth comparison", "Up to 12 largest absolute changes")
            chart_col, table_col = st.columns([1.1, .9], gap="medium")
            if len(international_changes) == 1:
                row = international_changes.iloc[0]
                with chart_col:
                    st.metric(f"{row['market_name']} · breadth change", f"{int(row['change_in_song_breadth']):+d}")
                    st.caption("A comparison chart is omitted when one international country remains.")
            else:
                with chart_col:
                    fig = px.bar(
                        international_changes, x="change_in_song_breadth", y="market_name", orientation="h",
                        color="change_in_song_breadth", color_continuous_scale=[ACCENT_PURPLE, PANEL, ACCENT_TURQUOISE],
                        text="change_in_song_breadth",
                        labels={"change_in_song_breadth": "Change in distinct matched combinations", "market_name": "International market"},
                    )
                    fig.update_traces(texttemplate="%{x:+,.0f}", textposition="outside", cliponaxis=False)
                    fig.update_layout(**chart_layout(350, margin=dict(l=125, r=45, t=36, b=36)), showlegend=False, coloraxis_showscale=False)
                    fig.update_xaxes(zeroline=True, zerolinecolor="#7C8797", automargin=True)
                    fig.update_yaxes(title=None, automargin=True)
                    plot_chart(fig, width="stretch", config=CHART_CONFIG, key="growth-early-latest-change")
            with table_col:
                display_change = international_changes.rename(columns={
                    "market_name": "International market",
                    "early_12_snapshot_songs": "Earlier Period",
                    "latest_12_snapshot_songs": "Recent Period",
                    "change_in_song_breadth": "Change",
                })[["International market", "Earlier Period", "Recent Period", "Change"]]
                st.dataframe(display_change, width="stretch", height="content", hide_index=True, key="validated-early-latest-table", column_config={
                    "Earlier Period": st.column_config.NumberColumn(format="%d"),
                    "Recent Period": st.column_config.NumberColumn(format="%d"),
                    "Change": st.column_config.NumberColumn(format="%+d"),
                })
    if not nigeria_change.empty:
        row = nigeria_change.iloc[0]
        with st.container(border=True):
            panel_heading("Nigeria domestic benchmark · breadth change", "Same workbook comparison period")
            render_kpi_grid([
                ("Earlier Period", f"{int(row['early_12_snapshot_songs']):,}", "Nigeria", "◷"),
                ("Recent Period", f"{int(row['latest_12_snapshot_songs']):,}", "Nigeria", "◷"),
                ("Breadth change", f"{int(row['change_in_song_breadth']):+d}", "Latest less first", "↗"),
            ], columns=3)
    st.caption("International and domestic comparisons describe workbook chart presence only. They do not establish audience size, commercial growth, or causal change.")

    global_changes = early_latest.loc[
        early_latest["market_code"].astype(str).str.casefold().eq("global")
        & early_latest["market_name"].isin(selected_markets)
    ]
    if not global_changes.empty:
        row = global_changes.iloc[0]
        with st.container(border=True):
            panel_heading("Global Chart · separate chart benchmark", "Never included in country rankings")
            render_kpi_grid([
                ("Earlier Period", f"{int(row['early_12_snapshot_songs']):,}", "Global Chart", "◷"),
                ("Recent Period", f"{int(row['latest_12_snapshot_songs']):,}", "Global Chart", "◷"),
                ("Breadth change", f"{int(row['change_in_song_breadth']):+d}", "Latest less first", "↗"),
            ], columns=3)

    section_heading("TRACK EXPLORER / FILTERED OBSERVATIONS", "Country visibility for a selected matched track", "Select one validated song–artist combination to inspect country chart observations. Global Chart stays separate.")
    with st.container(border=True):
        render_track_market_charts(observations, matches)
    st.caption("Spotify chart appearances measure visibility in this matched sample; they do not measure total listeners, revenue, profitability, audience size, or future growth.")


def render_methodology(data, matches, research_observations):
    first = data["week_end"].min()
    last = data["week_end"].max()
    country_observations, global_observations = split_global_markets(research_observations)
    section_heading(
        "METHOD / PROVENANCE",
        "How to read this research",
        "Separate the full Spotify chart dataset from the matched workbook sample. The figures below describe coverage and visibility, not the whole Afrobeats market.",
    )
    render_kpi_grid([
        ("Spotify chart rows", f"{len(data):,}", "Full cleaned Top 200 dataset", "▤"),
        ("Spotify market codes", f"{data['cc'].nunique():,}", f"{first:%b %Y} – {last:%b %Y}", "◎"),
        ("Validated pairs", f"{len(matches):,}", "Official Afrobeats Chart (United Kingdom) matches", "♫"),
        ("Matched Spotify IDs", format_total(matches["spotify_id_count"].sum(min_count=1)), "IDs grouped in workbook", "◉"),
        ("Matched observations", f"{len(research_observations):,}", f"{research_observations['week_end'].nunique():,} balanced dates", "◷"),
    ], columns=5)
    st.markdown(
        '<div class="insight-card"><strong>Interpretation boundary.</strong> Spotify chart appearances are evidence of chart visibility in these supplied datasets. '
        'They are not total listeners, revenue, profitability, audience size, or total market size.</div>',
        unsafe_allow_html=True,
    )

    with st.expander("Data Sources, Licences & Attribution", expanded=True):
        st.markdown(
            "**Project author**  \n"
            "Christiana Thomas Elumelu developed the application, designed the dashboard, "
            "conducted the research and matching, calculated the portfolio findings and wrote the recommendations.\n\n"
            "**Chart archive and catalogue**  \n"
            "Spotify Charts supplied the historical observations compiled by Güncel Gürsel Artıktay. "
            "The deposit is CC BY 4.0 and preserves platform terms for redistribution of chart listings. "
            "Official Charts supplied the UK Afrobeats Chart reference used to validate the catalogue. "
            "Public display of the full interactive chart and workbook evidence remains pending. "
            "[Zenodo deposit](https://zenodo.org/records/23645386) · "
            "[Official Charts licensing](https://www.officialcharts.com/our-business-services/chart-licensing/)\n\n"
            "**Analytical findings**  \n"
            "The geographic rankings, Chart Market Share, cohort stream totals and Spearman correlations are "
            "project calculations. The charts use the original archived observations and research workbook. "
            "The popularity comparison also uses dated artist-profile snapshots. Public display of the original "
            "calculations alongside their filterable evidence depends on the relevant source permissions.\n\n"
            "**Commercial and industry evidence**  \n"
            "Nneka Obi and the Afrobeats Wire data desk licence their study compilation and analysis under CC BY 4.0 "
            "and retain upstream source rights. The commercial evidence links to original announcements, venue listings, "
            "platform disclosures and Pollstar box-office reporting. Reported grosses cover the cited events and periods. "
            "IFPI provides recorded-music industry context. The commercial and benchmark source registers below "
            "identify the individual publishers and reporting periods. "
            "[Afrobeats Wire study](https://afrobeatswire.com/eight-african-artists-are-in-spotifys-all-time-top-1000-and-their-catalogues-grow-1-5-times-faster-than-the-board/) · "
            "[IFPI Global Music Report](https://www.ifpi.org/our-industry/global-music-report/)\n\n"
            "**Photographs and catalogue artwork**  \n"
            "The welcome and Overview photograph is by Papa Yaw. The dashboard crops it to fit the hero and applies "
            "the dark overlay. [Photograph](https://www.pexels.com/photo/photo-of-woman-singing-in-music-studio-2531728/) · "
            "[Pexels licence](https://www.pexels.com/license/)\n\n"
            "Artist pages credit photographers and link to their file licences. Portraits may be cropped in the "
            "dashboard frames. The original DopeNation photograph remains in the local preview pending permission. "
            "Catalogue artwork is retrieved from iTunes for exact matches. "
            "Public use in the analytical catalogue requires confirmation of the applicable promotional terms. "
            "[Apple Search API terms](https://performance-partners.apple.com/search-api)"
        )
        with st.expander("Photographer and image licence credits"):
            legend_credits = [
                f"- **{artist['name']}** · [{artist['photo_author']}]({artist['photo_source']}) · "
                f"[{artist['photo_license']}]({artist['license_url']})"
                for artist in AFROBEATS_LEGENDS
            ]
            replacement_credits = [
                f"- **{name}** · {replacement_portrait(stem)[1]}"
                for name, stem in [
                    ("Asake", "asake"), ("Ayra Starr", "ayra-starr"), ("Rema", "rema"),
                    ("Aya Nakamura", "aya-nakamura"), ("Gims", "gims"), ("Tyla", "tyla"),
                ]
                if stem in PORTRAITS
            ]
            st.markdown("\n".join(legend_credits + replacement_credits))

    with st.expander("01 · Data sources and coverage"):
        st.markdown("### DATA PREPARATION")
        st.markdown(
            f"The Spotify Top 200 file `{DATA_FILE.relative_to(PROJECT_DIR)}` contains **{len(data):,} track–market–snapshot rows** "
            f"across **{data['cc'].nunique():,} market codes**, covering **{first:%Y-%m-%d} to {last:%Y-%m-%d}**. "
            "Each source row is one track in one market on one chart date. The existing cleaning and inspection scripts validate the prepared file; "
            "the dashboard retains those rows for the Spotify-wide views.\n\n"
            f"The validated workbook contributes **{len(research_observations):,} matched song appearances by market and date** on "
            f"**{research_observations['week_end'].nunique():,} dates**. The workbook uses dates with complete coverage across 38 Spotify markets. "
            f"Matched-song presence occurs in **{country_observations['market_name'].nunique():,} country markets**, plus a separate Global Chart entry "
            f"({len(global_observations):,} observations in the current selection)."
        )

    with st.expander("02 · Matching and validated research sample"):
        st.markdown("### MATCHING AND RESEARCH SAMPLE")
        st.markdown(
            f"The workbook records **{len(matches):,} distinct normalized song–credited-artist combinations** matched to the Official Afrobeats Chart (United Kingdom), "
            f"representing **{int(matches['spotify_id_count'].sum()):,} Spotify track IDs**. The matching process compared normalized title and credited artist "
            "between a 250-track Spotify shortlist and extracted weekly Official United Kingdom chart records (145 United Kingdom chart weeks and 2,900 records). "
            "Ten combinations contain multiple Spotify IDs; the workbook groups them to reduce duplicate-version inflation, but exact recording equivalence "
            "has not been independently confirmed.\n\n"
            "The Official Afrobeats Chart (United Kingdom) provides a United Kingdom chart-assigned genre signal. It is not an independent reclassification of each recording "
            "and is not a universal definition of Afrobeats. This dashboard uses the workbook’s final validated matches; the older first-20 review CSV "
            "is retained in the project but is not used for these analyses."
        )

    with st.expander("03 · Market metrics and definitions"):
        st.markdown("### MARKET ANALYSIS METRICS")
        st.markdown(
            "- **Matched song–artist combinations:** distinct normalized title and credited-artist pairs observed in a market.\n"
            "- **Song appearances by market and date:** matched combinations recorded in a country chart on a workbook snapshot date.\n"
            "- **Weeks with presence:** distinct snapshot dates in which at least one matched combination appeared; not all weeks between endpoints.\n"
            "- **Best rank:** the lowest numeric Spotify chart rank recorded; a lower number indicates a stronger chart position.\n"
            "- **Early/latest change:** latest 12 available workbook snapshots minus the first 12 available snapshots, measured as distinct matched combinations.\n"
            "- **Supplied stream sums:** sums of the workbook’s `streams_sum` field across matched Spotify IDs. Its counting scope is not established here."
        )

    with st.expander("04 · Limitations and interpretation"):
        st.markdown("### RESEARCH LIMITATIONS")
        st.markdown(
            "- The 57 combinations were matched from a shortlist using a United Kingdom chart reference; they are not a random or complete sample of Afrobeats releases.\n"
            "- Ten combinations include multiple Spotify IDs, and exact recording/version equivalence is not independently confirmed.\n"
            "- Spotify chart appearances measure visibility in the supplied charts, not total listeners, revenue, audience size, or total market size.\n"
            "- Supplied stream totals do not establish unique listeners or revenue, and their counting window is not confirmed.\n"
            "- Chart presence and early/latest change are descriptive. They do not prove causal growth or commercial opportunity.\n"
            "- The workbook’s opportunity shortlist is a preliminary screening judgement based on presence, persistence, rank, and early/latest change."
        )

    with st.expander("05 · Reproducibility and project files"):
        st.markdown("### RESEARCH REPRODUCIBILITY")
        st.markdown(
            "**Data and research files**\n\n"
            "- `data/spotify_top200_cleaned.csv` — full Spotify Top 200 chart observations for the Spotify-wide views.\n"
            "- Validated research workbook — final matched research; `4. Matched Songs` holds the 57 groups, `Raw - Balanced Date Observ` holds the 939 matched observations, `Raw - Market Comparison` and `Raw - Early vs Latest` provide comparison summaries, and `6. Opportunity Shortlist` contains the workbook’s prioritization and rationale.\n"
            "- `data/spotify_data_dictionary.txt`, `data/data_inspection.txt`, and `data/spotify_data_summary.txt` — chart-field definitions and prepared-data coverage checks.\n"
            "- `data/afrobeats_first20_review.csv` and `data/afrobeats_classification_codebook.txt` — earlier pilot materials; they are not used to select this dashboard’s validated match sample.\n\n"
            "**Scripts and dashboard**\n\n"
            "- `src/clean_spotify_data.py` and `src/inspect_spotify_data.py` — clean and inspect the Spotify chart data.\n"
            "- `src/match_afrobeats_candidates.py` — candidate title and artist-credit matching workflow.\n"
            "- `app.py` — loads the prepared Spotify file and the validated research workbook and applies the dashboard filters."
        )
    st.caption("Source references for the Official Afrobeats Chart (United Kingdom) and IFPI industry context are listed on the workbook’s Sources & Method sheet. IFPI figures describe the recorded-music industry overall, not Afrobeats-only revenue.")


AFROBEATS_LEGENDS = [{'name': 'Fela Kuti', 'role': 'Foundational influence · Afrobeat', 'image': 'fela-kuti.jpg', 'photo_author': 'MOI MEME', 'photo_alt': 'Fela Kuti seated with a companion, circa 1970', 'photo_license': 'CC BY-SA 3.0', 'photo_source': 'https://commons.wikimedia.org/wiki/File:WA%C3%8FPA_FELA_KUTI.JPG', 'license_url': 'https://creativecommons.org/licenses/by-sa/3.0/', 'bio': 'Nigerian composer, bandleader and activist Fela Anikulapo-Kuti developed Afrobeat through a fusion of highlife, jazz, soul and West African rhythms, with politically engaged lyrics.', 'milestones': ['Formed Koola Lobitos while studying music in London in 1961.', 'Pioneered Afrobeat in the early 1970s and built a lasting musical and political legacy.'], 'music': 'Zombie · Expensive Shit · Gentleman', 'recognition': 'Received the Recording Academy’s posthumous Lifetime Achievement Award in 2026.', 'editorial': 'Fela’s Afrobeat (singular) is a foundational influence on modern Afrobeats (plural). He is not categorized as a modern Afrobeats recording artist here or in the portfolio’s track sample.', 'sources': [['Fela Kuti official biography', 'https://felakuti.com/gb/about'], ['Rock & Roll Hall of Fame profile', 'https://rockhall.com/inductees/fela-kuti/'], ['AP: Afrobeat distinction and 2026 award', 'https://apnews.com/article/8f55a53a7538b7006ec9752d0f969750'], ['Recording Academy album guide', 'https://www.grammy.com/news/fela-kuti-musical-family-femi-seun-yeni-made-guide/']]}, {'name': 'D’banj', 'role': 'Early international crossover', 'image': 'dbanj.jpg', 'photo_author': 'Tobennandu', 'photo_license': 'CC BY-SA 3.0', 'photo_source': 'https://commons.wikimedia.org/wiki/File:D%27banjawards.jpg', 'license_url': 'https://creativecommons.org/licenses/by-sa/3.0/', 'bio': 'Nigerian singer and entertainer D’banj began recording with producer Don Jazzy and emerged with the 2005 debut album No Long Thing.', 'milestones': ['“Oliver Twist” peaked at No. 9 on the United Kingdom Official Singles Chart in 2012.', 'Won the MOBO Award for Best African Act in 2012.'], 'music': 'No Long Thing · The Entertainer · “Oliver Twist”', 'recognition': 'United Kingdom chart success and the MOBO award document an early crossover moment for a Nigerian pop release.', 'editorial': 'His United Kingdom chart entry helped make Nigerian pop more visible to British chart audiences during an early period of Afrobeats’ international expansion.', 'sources': [['Apple Music artist biography', 'https://music.apple.com/us/artist/dbanj/119240106'], ['Official Charts: Oliver Twist', 'https://www.officialcharts.com/songs/dbanj-oliver-twist/'], ['MOBO Awards 2012', 'https://www.mobo.com/history/2012']]}, {'name': 'Fuse ODG', 'role': 'United Kingdom and Ghanaian influence', 'image': 'fuse-odg.jpg', 'photo_author': 'Ameyaw Debrah', 'photo_license': 'CC BY-SA 3.0', 'photo_source': 'https://commons.wikimedia.org/wiki/File:Fuse_ODG.jpg', 'license_url': 'https://creativecommons.org/licenses/by-sa/3.0/', 'bio': 'British-Ghanaian artist Nana Richard Abiona, known as Fuse ODG, connected his South London and Ghanaian experiences through contemporary Afrobeats and Azonto-influenced pop.', 'milestones': ['“Antenna” peaked at No. 7 and “Million Pound Girl (Badder Than Bad)” at No. 5 on the United Kingdom Official Singles Chart.', 'Won MOBO Best African Act in 2013.'], 'music': '“Azonto” · “Antenna” · T.I.N.A.', 'recognition': 'United Kingdom chart success, a MOBO award and coverage of his Azonto work document his role in bringing Ghanaian dance and sound into United Kingdom pop conversation.', 'editorial': 'His United Kingdom–Ghanaian positioning illustrates how diaspora artists helped make Afrobeats more familiar to audiences in Britain.', 'sources': [['The Guardian profile', 'https://www.theguardian.com/music/2014/jan/31/fuse-odg-afrobeats-ghana-azonto'], ['Official Charts: Fuse ODG', 'https://www.officialcharts.com/artist/26103/fuse-odg/'], ['MOBO Awards 2013', 'https://www.mobo.com/history/2013']]}, {'name': 'Wizkid', 'role': 'Global Afrobeats breakthrough', 'image': 'wizkid.jpg', 'photo_author': 'Muhammed Amine Benloulou', 'photo_license': 'CC BY-SA 4.0', 'photo_source': 'https://commons.wikimedia.org/wiki/File:Wizkid_in_Canex_-_Algiers_2025_(cropped).jpg', 'license_url': 'https://creativecommons.org/licenses/by-sa/4.0/', 'bio': 'Nigerian singer and songwriter Wizkid broke through with “Holla at Your Boy” and Superstar, later expanding his international profile with Made in Lagos.', 'milestones': ['“Essence,” featuring Tems, received a 2022 Grammy nomination for Best Global Music Performance.', 'Wizkid shared the 2021 Grammy win for Best Music Video for “Brown Skin Girl,” alongside Beyoncé and Blue Ivy Carter.'], 'music': 'Superstar · Made in Lagos · “Essence”', 'recognition': 'The Recording Academy records one win and nominations including “Essence” and Made in Lagos: Deluxe Edition.', 'editorial': '“Essence” brought a Nigerian Afrobeats collaboration into sustained United States mainstream radio and wider international conversation.', 'sources': [['Recording Academy artist profile', 'https://www.grammy.com/artists/wizkid/20080/'], ['Recording Academy: Essence', 'https://www.grammy.com/songs/essence-3/'], ['Recording Academy feature on Made in Lagos', 'https://www.grammy.com/news/wizkid-made-in-lagos-essence-for-the-record-justin-bieber-remix-her-video-afrobeats-nigeria/']]}, {'name': 'Burna Boy', 'role': 'International recognition', 'image': 'burna-boy.jpg', 'photo_author': 'Ameyaw Debrah', 'photo_license': 'CC BY-SA 3.0', 'photo_source': 'https://commons.wikimedia.org/wiki/File:Burna_Boy.jpg', 'license_url': 'https://creativecommons.org/licenses/by-sa/3.0/', 'bio': 'Nigerian singer and songwriter Burna Boy combines Afrobeats with dancehall, reggae, hip-hop and R&B influences. His albums include African Giant, Twice as Tall and I Told Them….', 'milestones': ['Twice as Tall won the 2021 Grammy for Best Global Music Album.', 'His recordings have received repeated Recording Academy recognition across global and African music categories.'], 'music': 'African Giant · Twice as Tall · “Ye”', 'recognition': 'The 2021 Grammy win for Twice as Tall marked a documented moment of international recognition for contemporary African popular music.', 'editorial': 'His genre-spanning catalogue and award recognition have helped bring modern Afrobeats into global music-industry discussion.', 'sources': [['Recording Academy artist profile', 'https://www.grammy.com/artists/burna-boy/251682/'], ['Recording Academy: Twice as Tall wins', 'https://www.grammy.com/news/burna-boy-wins-best-global-music-album-twice-tall-2021-grammy-awards-show']]}, {'name': 'Tiwa Savage', 'role': 'Women’s influence and international growth', 'image': 'tiwa-savage.jpg', 'photo_author': 'TCD Photography', 'photo_license': 'CC BY-SA 3.0', 'photo_source': 'https://commons.wikimedia.org/wiki/File:Tiwa_Savage%27s_studio_portrait.jpg', 'license_url': 'https://creativecommons.org/licenses/by-sa/3.0/', 'bio': 'Lagos-born singer-songwriter Tiwa Savage studied professional music at Berklee College of Music before building a career as a performer and songwriter.', 'milestones': ['Became the first woman to win MTV Europe’s Best African Act in 2018.', 'Signed a global recording agreement with Universal Music Group in 2019 for international release through UMG operations in more than 60 countries.'], 'music': '“Mr Lova Lova” · “Tiwa’s Vibe” · Celia', 'recognition': 'UMG documented her 2018 MTV EMA award and international recording agreement; she also performed at Global Citizen Festival in Johannesburg.', 'editorial': 'Her songwriting and international partnerships offer a visible example of women shaping Afrobeats’ cross-border presence.', 'sources': [['Universal Music Group announcement', 'https://www.universalmusic.com/tiwa-savage-signs-exclusive-international-agreement-with-universal-music-group/'], ['Kent honorary graduate biography', 'https://static.kent.ac.uk/media/news/2022/07/Biographies-for-Kent-Honorary-Graduands-July-2022-FINAL.pdf'], ['Apple Music: Celia', 'https://music.apple.com/us/album/celia/1527579384']]}, {'name': 'Davido', 'role': 'Global commercial reach', 'image': 'davido.jpg', 'photo_author': 'OLAMIPOSI DANIEL', 'photo_license': 'CC BY-SA 4.0', 'photo_source': 'https://commons.wikimedia.org/wiki/File:Davido_2024_(cropped).jpg', 'license_url': 'https://creativecommons.org/licenses/by-sa/4.0/', 'bio': 'Nigerian-American singer, songwriter and producer Davido released his debut album Omo Baba Olowo in 2012 and built an international career through recordings and collaborations.', 'milestones': ['Timeless received a 2024 Grammy nomination for Best Global Music Album.', '“FEEL” and “UNAVAILABLE” were also nominated in Grammy performance categories in 2024.'], 'music': 'Omo Baba Olowo · Timeless · “UNAVAILABLE”', 'recognition': 'The 2024 nominations marked Davido’s first Grammy nominations and included the Academy’s inaugural Best African Music Performance category.', 'editorial': 'His cross-border collaborations and category recognition reflect growing international visibility for Nigerian popular music.', 'sources': [['Recording Academy interview', 'https://www.grammy.com/news/davido-timeless-interview-2024-grammys-meet-first-time-nominee/'], ['Recording Academy: Timeless', 'https://www.grammy.com/albums/timeless/']]}, {'name': 'Tems', 'role': 'New-generation global recognition', 'image': 'tems.jpg', 'photo_author': 'Patrick Cristiano', 'photo_license': 'CC BY-SA 4.0', 'photo_source': 'https://commons.wikimedia.org/wiki/File:Tems_in_2025.jpg', 'license_url': 'https://creativecommons.org/licenses/by-sa/4.0/', 'bio': 'Nigerian singer-songwriter Tems has reached international audiences through solo releases and collaborations, including “Essence” with Wizkid and “Wait For U” with Future and Drake.', 'milestones': ['Won the 2025 Grammy for Best African Music Performance with “Love Me JeJe.”', 'Born in the Wild received a 2025 Grammy nomination for Best Global Music Album.'], 'music': 'Born in the Wild · “Love Me JeJe” · “Essence”', 'recognition': 'The Recording Academy lists the 2025 Best African Music Performance win for “Love Me JeJe” and additional nominations.', 'editorial': 'Tems’ solo work and high-profile collaborations represent a newer generation of Nigerian artists participating in international music conversations.', 'sources': [['Recording Academy artist profile', 'https://www.grammy.com/artists/tems/38505/'], ['Recording Academy: Love Me JeJe', 'https://www.grammy.com/songs/love-me-jeje/'], ['2025 Best African Music Performance', 'https://www.grammy.com/awards/categories/best-african-music-performance/2025/']]}]

def render_afrobeats_legends():
    section_heading(
        "MUSIC CATALOGUE / EDITORIAL",
        "Artists who helped shape Afrobeats",
        "Explore the career milestones, notable music and international recognition of eight artists.",
    )
    st.caption(
        "Curated profiles, not a statistical ranking. Career milestones and awards are documented in linked sources; contribution notes are editorial context. This section provides historical context for the listening and catalogue analysis."
    )
    st.info(
        "Genre distinction: Fela Kuti pioneered Afrobeat (singular), a foundational influence on modern Afrobeats (plural). His legacy is historical context, not a modern Afrobeats track classification."
    )

    for row in range(0, len(AFROBEATS_LEGENDS), 2):
        left, right = st.columns(2, gap="medium")
        for column, artist in zip((left, right), AFROBEATS_LEGENDS[row:row + 2]):
            with column:
                with st.container(border=True):
                    image_column, details = st.columns([0.82, 1.7], gap="medium", vertical_alignment="top")
                    with image_column:
                        photo_path = PROJECT_DIR / "assets" / "afrobeats_legends" / artist["image"]
                        if photo_path.is_file():
                           st.image(str(photo_path), alt=artist.get("photo_alt", f"{artist['name']} portrait"), width="stretch")
                        else:
                            st.info("Portrait unavailable")
                        st.markdown(
                            f"Photo: [{artist['photo_author']}]({artist['photo_source']}) · "
                            f"[{artist['photo_license']}]({artist['license_url']})"
                        )
                    with details:
                        st.markdown(f"### {artist['name']}")
                        st.caption(artist["role"])
                        st.write(artist["bio"])
                        st.markdown("**Documented milestones**")
                        for milestone in artist["milestones"]:
                            st.markdown(f"- {milestone}")
                        st.markdown(f"**Notable music** · {artist['music']}")
                        st.markdown(f"**Verified recognition** · {artist['recognition']}")
                        st.markdown(f"**Editorial context** · {artist['editorial']}")
                        linked_sources = " · ".join(
                            f"[{label}]({url})" for label, url in artist["sources"]
                        )
                        st.markdown(f"**Research sources:** {linked_sources}")



def activate_navigation(section):
    if st.session_state.get("active_section") != section:
        revision = st.session_state.get("navigation_revision", 0) + 1
        st.session_state["navigation_revision"] = revision
        st.session_state["reset_section_scroll"] = revision
    st.session_state["active_section"] = section


def render_sidebar_navigation():
    st.sidebar.markdown(
        '<div class="sidebar-brand"><em>AFROBEATS</em><br>BEYOND BORDERS</div>'
        '<div class="equalizer" aria-hidden="true"><i style="height:8px"></i><i style="height:15px"></i>'
        '<i style="height:10px"></i><i style="height:19px"></i><i style="height:12px"></i>'
        '<i style="height:16px"></i><i style="height:7px"></i><i style="height:13px"></i></div>'
        '<div class="sidebar-tagline">Global Market Intelligence</div>',
        unsafe_allow_html=True,
    )
    filters = st.sidebar.expander("Refine View", key="refine-view-panel", on_change="rerun")
    st.sidebar.markdown('<div class="nav-note">Workspace</div>', unsafe_allow_html=True)
    if "active_section" not in st.session_state:
        st.session_state["active_section"] = "Overview"
    groups = [
        ("Overview", [("Overview", "◈")]),
        ("Markets", [("Global Market Performance", "◉"), ("Country Comparison", "▦")]),
        ("International artists", [("Top Five International Artists", "◎"), ("Popularity vs Streaming", "◷")]),
        ("Commercial research", [("Revenue & Commercial Opportunities", "◇"), ("Growth Opportunities", "✦"),
                                 ("Strategic Recommendations", "✓")]),
        ("Catalogue & context", [("Track & Artist Performance", "♫"), ("Afrobeats Artists & Tracks", "♪"), ("Afrobeats Legends", "♛")]),
        ("Research sources", [("Data & Methodology", "ⓘ")]),
    ]
    for group, destinations in groups:
        if group != "Overview":
            st.sidebar.markdown(f'<div class="nav-note">{escape(group)}</div>', unsafe_allow_html=True)
        for label, icon in destinations:
            st.sidebar.button(
                f"{icon}  {label}",
                key=f"navigation-{label.lower().replace(' ', '-').replace('&', 'and')}",
                type="primary" if st.session_state["active_section"] == label else "secondary",
                width="stretch",
                on_click=activate_navigation,
                args=(label,),
            )
    current_name = str(st.session_state.get("display_name", "")).strip()
    if current_name:
        st.session_state.setdefault("display_name_editor", current_name)
        with st.sidebar.expander("Personalize this session", expanded=False):
            st.caption("Display name only — this is not an account or authentication system.")
            with st.form("display-name-editor"):
                new_name = st.text_input("Display name", max_chars=48, key="display_name_editor")
                submitted = st.form_submit_button("Save display name", width="stretch")
            if submitted:
                cleaned_name = " ".join(str(new_name or "").split()).title()
                if cleaned_name:
                    st.session_state["display_name"] = cleaned_name
                    st.rerun()
                else:
                    st.sidebar.warning("Enter a name to save this display name.")
    return st.session_state["active_section"], filters


def main():
    apply_theme()
    st.session_state.setdefault("display_name", "")
    if not str(st.session_state.get("display_name", "")).strip():
        welcome_today = datetime.now(ZoneInfo("Africa/Nairobi")).strftime("%A, %B %d, %Y")
        with st.container(key="welcome-experience"):
            st.markdown(
                '<div class="welcome-topbar"><span class="welcome-badge"><i class="welcome-live-dot"></i> AFROBEATS BEYOND BORDERS · GLOBAL MARKET INTELLIGENCE</span>'
                f'<span class="welcome-date">{escape(welcome_today)}</span></div>'
                '<div class="welcome-copy"><div class="welcome-kicker">YOUR MUSIC INTELLIGENCE WORKSPACE</div>'
                '<h1 class="welcome-heading">Welcome to your<br><span>Afrobeats world.</span></h1>'
                '<p class="welcome-copy-text">Step into a focused view of Afrobeats listening activity, recordings, international performances and commercial evidence from open and publicly documented sources.</p></div>',
                unsafe_allow_html=True,
            )
            with st.container(key="welcome-onboarding-panel"):
                st.markdown('<div class="welcome-form-kicker">PERSONALISE YOUR SESSION</div><div class="welcome-form-title">What should we call you?</div>', unsafe_allow_html=True)
                st.caption("Display name only · session-scoped · no account or authentication.")
                with st.form("display-name-onboarding", border=False):
                    display_name_input = st.text_input("Display name", placeholder="Enter your name", max_chars=48)
                    submitted = st.form_submit_button("Continue to the dashboard", type="primary", width="stretch")
                if submitted:
                    cleaned_name = " ".join(str(display_name_input or "").split()).title()
                    if cleaned_name:
                        st.session_state["display_name"] = cleaned_name
                        st.session_state["display_name_editor"] = cleaned_name
                        st.rerun()
                    else:
                        st.warning("Enter a display name to continue.")
                st.markdown('<div class="welcome-note">ListenBrainz captures submitted listening activity. Market indicators, performance locations and commercial evidence are reported in their own units.</div>', unsafe_allow_html=True)
            st.markdown(
                '<div class="welcome-player" aria-label="Decorative music player visual; no audio playback">'
                '<div class="welcome-cover-art" aria-hidden="true">GAMI</div>'
                '<div class="welcome-player-copy"><span>RESEARCH MIX · VISUAL ONLY</span><strong>Global Afrobeats Radar</strong><small>Music intelligence research · no audio playback</small></div>'
                '<div class="welcome-player-controls" aria-hidden="true"><span class="welcome-play-mark">▶</span><span class="welcome-player-bars"><i style="height:8px"></i><i style="height:16px"></i><i style="height:11px"></i><i style="height:20px"></i><i style="height:13px"></i></span><span class="welcome-progress"><span></span></span></div>'
                '</div>',
                unsafe_allow_html=True,
            )
        st.stop()

    section, filters = render_sidebar_navigation()
    scroll_revision = st.session_state.pop("reset_section_scroll", None)
    if scroll_revision is not None:
        st.html(
            f"""<script>
            // Navigation {scroll_revision}
            setTimeout(() => {{
                document.querySelector("main[data-testid='stMain']")?.scrollTo({{top: 0, behavior: "instant"}});
            }}, 120);
            </script>""",
            unsafe_allow_javascript=True,
        )

    from open_v2 import render

    render(section, filters, section_heading, render_afrobeats_legends, render_kpi_grid, chart_layout)


if __name__ == "__main__":
    main()

