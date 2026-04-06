"""
TETR — Professional Analytics Dashboard
Run: streamlit run app.py
"""

import io, os
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
import streamlit as st

# ─────────────────────────────────────────────────────────────────────────────
# THEME
# ─────────────────────────────────────────────────────────────────────────────
C = {
    "primary":   "#6C63FF",
    "success":   "#00C9A7",
    "warning":   "#FFB347",
    "danger":    "#FF6B6B",
    "info":      "#48CAE4",
    "purple2":   "#9B59B6",
    "bg":        "#0F1117",
    "card":      "#1A1D2E",
    "border":    "#2A2D3E",
    "text":      "#E0E0E0",
    "muted":     "#8B8FA8",
}
PALETTE = [C["primary"], C["success"], C["warning"], C["danger"], C["info"], C["purple2"],
           "#F7DC6F", "#85C1E9", "#82E0AA", "#F1948A"]

PLOTLY_LAYOUT = dict(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font=dict(color=C["text"], family="Inter, sans-serif", size=12),
    margin=dict(l=16, r=16, t=36, b=16),
    legend=dict(bgcolor="rgba(0,0,0,0)", font_color=C["text"]),
)

AXIS_STYLE = dict(gridcolor=C["border"], zerolinecolor=C["border"])

def apply_theme(fig, **layout_kwargs):
    """Apply PLOTLY_LAYOUT and default axis styling, with optional overrides."""
    fig.update_layout(**PLOTLY_LAYOUT, **layout_kwargs)
    fig.update_xaxes(**AXIS_STYLE)
    fig.update_yaxes(**AXIS_STYLE)
    return fig

# ─────────────────────────────────────────────────────────────────────────────
# PAGE CONFIG & GLOBAL CSS
# ─────────────────────────────────────────────────────────────────────────────
st.set_page_config(page_title="TETR Analytics", page_icon="📊", layout="wide")

st.markdown(f"""
<style>
  @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
  html, body, [class*="css"] {{ font-family: 'Inter', sans-serif; }}

  /* sidebar */
  section[data-testid="stSidebar"] {{ background:{C["card"]}; border-right:1px solid {C["border"]}; }}

  /* main background */
  .stApp {{ background:{C["bg"]}; }}

  /* remove default padding on main block */
  .block-container {{ padding-top:1.5rem; padding-bottom:2rem; }}

  /* section headers */
  .section-header {{
    display:flex; align-items:center; gap:10px;
    font-size:1.05rem; font-weight:600; color:{C["text"]};
    border-left:3px solid {C["primary"]}; padding-left:10px;
    margin: 1.6rem 0 0.8rem;
  }}

  /* KPI cards */
  .kpi-card {{
    background:{C["card"]}; border:1px solid {C["border"]}; border-radius:12px;
    padding:1.1rem 1rem; text-align:center; height:120px;
    display:flex; flex-direction:column; align-items:center; justify-content:center;
  }}
  .kpi-value  {{ font-size:2rem;  font-weight:700; line-height:1; margin-bottom:4px; }}
  .kpi-label  {{ font-size:0.75rem; color:{C["muted"]}; font-weight:500; letter-spacing:.04em; text-transform:uppercase; }}
  .kpi-delta  {{ font-size:0.78rem; margin-top:4px; }}
  .delta-pos  {{ color:{C["success"]}; }}
  .delta-neg  {{ color:{C["danger"]}; }}
  .delta-neu  {{ color:{C["muted"]}; }}

  /* tab strip */
  div[data-testid="stTabs"] button {{
    color:{C["muted"]}; font-weight:500;
  }}
  div[data-testid="stTabs"] button[aria-selected="true"] {{
    color:{C["primary"]}; border-bottom-color:{C["primary"]};
  }}

  /* divider */
  hr {{ border-color:{C["border"]} !important; margin:0.4rem 0 !important; }}
</style>
""", unsafe_allow_html=True)

# ─────────────────────────────────────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────────────────────────────────────
SENTINELS = {"", "undefined", "null", "none", "(not set)", "false", "0", "nan"}

def is_true(v):
    return str(v).strip().lower() in ("true", "1")

def pct(n, d):
    return f"{100*n/d:.1f}%" if d else "0%"

def pct_f(n, d):
    return round(100*n/d, 1) if d else 0.0

def segment(row):
    gclid  = str(row.get("gclid","")).strip().lower()
    fbclid = str(row.get("fbclid","")).strip().lower()
    src    = str(row.get("utm_source","")).strip().lower()
    fsrc   = str(row.get("first_utm_source","")).strip().lower()
    if gclid not in SENTINELS or src == "google" or fsrc == "google":
        return "Google Ads"
    if fbclid not in SENTINELS or src in ("apps.facebook.com","facebook","apps.instagram.com","ig","instagram","meta","fb"):
        return "Facebook / Instagram"
    if src == "google-play" or fsrc == "google-play":
        return "Organic (Play Store)"
    if src == "direct_install" or fsrc == "direct_install":
        return "Direct Install"
    return "Unknown"

def section(icon, title):
    st.markdown(f'<div class="section-header">{icon}&nbsp; {title}</div>', unsafe_allow_html=True)

def kpi(col, label, value, pct_val=None, color=None):
    color = color or C["primary"]
    delta_html = f'<div class="kpi-delta delta-neu">{pct_val}</div>' if pct_val else ""
    col.markdown(
        f'<div class="kpi-card">'
        f'<div class="kpi-value" style="color:{color}">{value}</div>'
        f'<div class="kpi-label">{label}</div>'
        f'{delta_html}'
        f'</div>',
        unsafe_allow_html=True,
    )

def fig_defaults(fig):
    apply_theme(fig)
    return fig

# ─────────────────────────────────────────────────────────────────────────────
# DATA LOADING
# ─────────────────────────────────────────────────────────────────────────────
DEFAULT_CSV = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mixpannelreal2data.csv")

@st.cache_data(show_spinner="Processing data…")
def load_data(raw: bytes) -> pd.DataFrame:
    df = pd.read_csv(io.BytesIO(raw), dtype=str, low_memory=False,
                     na_values=["undefined","null","(not set)",""])
    df.columns = df.columns.str.strip().str.lstrip("$")
    df = df[df["mode"].str.strip().str.lower() == "production"].copy()
    df["source"] = df.apply(segment, axis=1)
    df["install_dt"] = pd.to_datetime(df["install_date"], errors="coerce")
    df["install_month"] = df["install_dt"].dt.to_period("M")
    df["install_week"]  = df["install_dt"].dt.to_period("W")
    return df

# ─────────────────────────────────────────────────────────────────────────────
# SIDEBAR
# ─────────────────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown(
        f'<div style="background:linear-gradient(135deg,{C["primary"]},{C["purple2"]});'
        f'padding:1.1rem 1.2rem;border-radius:10px;margin-bottom:1.2rem">'
        f'<div style="color:white;font-size:1.3rem;font-weight:700;letter-spacing:.03em">📊 TETR</div>'
        f'<div style="color:rgba(255,255,255,0.7);font-size:0.78rem;margin-top:2px">Analytics Dashboard</div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    st.markdown("**Data Source**")
    uploaded = st.file_uploader("Upload Mixpanel CSV", type=["csv"],
                                label_visibility="collapsed")
    if uploaded:
        st.success(f"✓ {uploaded.name}")
    else:
        st.caption("Using default dataset")

    st.markdown("---")
    st.markdown("**Navigation**")
    st.markdown("""
- [Overview](#overview)
- [Acquisition](#acquisition)
- [Application Funnel](#funnel)
- [Retention](#retention)
- [Trials & Interviews](#trials)
- [Geography](#geography)
- [Devices](#devices)
""")

# ─────────────────────────────────────────────────────────────────────────────
# LOAD DATA
# ─────────────────────────────────────────────────────────────────────────────
if uploaded:
    raw = uploaded.getvalue()
else:
    with open(DEFAULT_CSV, "rb") as f:
        raw = f.read()

try:
    df = load_data(raw)
except Exception as e:
    st.error(f"Failed to parse CSV: {e}")
    st.stop()

total = len(df)
data_label = uploaded.name if uploaded else "Default dataset"

# pre-compute bool columns
BOOL_COLS = [
    "application_step_1_completed", "application_step_2_completed",
    "application_step_3_completed", "application_step_4_completed",
    "application_submitted", "tetr_trial_started",
    "interview_booked", "interview_joined", "interview_link_opened",
    "retention_day1", "retention_day3", "retention_day7", "retention_day30",
    "signed_up_via_referral", "is_existing_web_user",
]
for c in BOOL_COLS:
    if c in df.columns:
        df[f"_{c}"] = df[c].apply(is_true)

n = {c: int(df[f"_{c}"].sum()) for c in BOOL_COLS if f"_{c}" in df.columns}

# ─────────────────────────────────────────────────────────────────────────────
# HEADER
# ─────────────────────────────────────────────────────────────────────────────
st.markdown(
    f'<div style="background:linear-gradient(135deg,{C["primary"]} 0%,{C["purple2"]} 100%);'
    f'padding:1.5rem 2rem;border-radius:14px;margin-bottom:0.5rem;'
    f'display:flex;justify-content:space-between;align-items:center">'
    f'<div>'
    f'<div style="color:white;font-size:1.8rem;font-weight:700;letter-spacing:-.01em">TETR App Analytics</div>'
    f'<div style="color:rgba(255,255,255,0.75);font-size:0.88rem;margin-top:4px">'
    f'Mixpanel · Production users only · {data_label}</div>'
    f'</div>'
    f'<div style="text-align:right">'
    f'<div style="color:white;font-size:2.2rem;font-weight:700">{total:,}</div>'
    f'<div style="color:rgba(255,255,255,0.7);font-size:0.78rem">Production Users</div>'
    f'</div>'
    f'</div>',
    unsafe_allow_html=True,
)

# ═════════════════════════════════════════════════════════════════════════════
# 1 · OVERVIEW KPIs
# ═════════════════════════════════════════════════════════════════════════════
st.markdown('<a name="overview"></a>', unsafe_allow_html=True)
section("📌", "Overview")

c1,c2,c3,c4,c5,c6,c7 = st.columns(7)
kpi(c1, "Production Users",   f"{total:,}",                         color=C["primary"])
kpi(c2, "Started Application",f"{n['application_step_1_completed']:,}", pct(n['application_step_1_completed'],total), C["info"])
kpi(c3, "Apps Submitted",     f"{n['application_submitted']:,}",    pct(n['application_submitted'],total),   C["success"])
kpi(c4, "Tetr Trial Started", f"{n['tetr_trial_started']:,}",       pct(n['tetr_trial_started'],total),      C["warning"])
kpi(c5, "Interviews Booked",  f"{n['interview_booked']:,}",         pct(n['interview_booked'],total),        C["danger"])
kpi(c6, "Day-1 Retention",    f"{n['retention_day1']:,}",           pct(n['retention_day1'],total),          C["purple2"])
kpi(c7, "Referral Signups",   f"{n['signed_up_via_referral']:,}",   pct(n['signed_up_via_referral'],total),  C["success"])

st.markdown("<br>", unsafe_allow_html=True)

# ═════════════════════════════════════════════════════════════════════════════
# 2 · ACQUISITION
# ═════════════════════════════════════════════════════════════════════════════
st.markdown('<a name="acquisition"></a>', unsafe_allow_html=True)
section("📡", "Acquisition")

acq1, acq2, acq3 = st.tabs(["Traffic Sources", "Install Trend", "Platform & Device"])

with acq1:
    src_counts = df["source"].value_counts().reset_index()
    src_counts.columns = ["Source","Users"]
    submitted_by_src = (
        df[df["_application_submitted"]]["source"].value_counts()
        .reindex(src_counts["Source"], fill_value=0).reset_index()
    )
    submitted_by_src.columns = ["Source","Submitted"]
    src_merged = src_counts.merge(submitted_by_src, on="Source")
    src_merged["Conv. Rate"] = src_merged.apply(
        lambda r: f"{100*r['Submitted']/r['Users']:.1f}%" if r['Users'] else "0%", axis=1)

    col_a, col_b = st.columns([1,1])
    with col_a:
        fig = go.Figure(go.Pie(
            labels=src_counts["Source"], values=src_counts["Users"],
            hole=0.55, marker_colors=PALETTE[:len(src_counts)],
            textinfo="percent+label", textfont_size=11,
            hovertemplate="<b>%{label}</b><br>Users: %{value}<br>Share: %{percent}<extra></extra>",
        ))
        fig.add_annotation(text=f"<b>{total}</b><br>users", x=0.5, y=0.5,
                           showarrow=False, font_size=14, font_color=C["text"])
        apply_theme(fig, title="Users by Traffic Source", height=340)
        st.plotly_chart(fig, width="stretch")

    with col_b:
        fig = go.Figure()
        fig.add_trace(go.Bar(name="Total Users", x=src_merged["Source"], y=src_merged["Users"],
                             marker_color=C["primary"], opacity=0.85))
        fig.add_trace(go.Bar(name="Submitted", x=src_merged["Source"], y=src_merged["Submitted"],
                             marker_color=C["success"]))
        apply_theme(fig, title="Users vs Submissions by Source",
                          barmode="overlay", height=340, xaxis_tickangle=-20)
        st.plotly_chart(fig, width="stretch")

    # conversion table
    st.markdown(f'<div style="font-size:.8rem;color:{C["muted"]};margin-top:.3rem">Conversion rates per source</div>',
                unsafe_allow_html=True)
    st.dataframe(
        src_merged.assign(**{"Submission Rate": src_merged["Conv. Rate"]})
                  [["Source","Users","Submitted","Submission Rate"]],
        width="stretch", hide_index=True,
    )

with acq2:
    monthly = df.groupby(df["install_month"].astype(str)).size().reset_index()
    monthly.columns = ["Month","Installs"]
    monthly = monthly[monthly["Month"] != "NaT"]

    weekly = df.groupby(df["install_week"].astype(str)).size().reset_index()
    weekly.columns = ["Week","Installs"]
    weekly = weekly[weekly["Week"] != "NaT"]

    col_a, col_b = st.columns([1,1])
    with col_a:
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=monthly["Month"], y=monthly["Installs"],
            mode="lines+markers+text", line=dict(color=C["primary"], width=3),
            marker=dict(size=9, color=C["primary"]),
            text=monthly["Installs"], textposition="top center", textfont_size=10,
            fill="tozeroy", fillcolor=f"rgba(108,99,255,0.12)",
            hovertemplate="<b>%{x}</b><br>Installs: %{y}<extra></extra>",
        ))
        apply_theme(fig, title="Monthly App Installs", height=320,
                          xaxis_title="Month", yaxis_title="Installs")
        st.plotly_chart(fig, width="stretch")

    with col_b:
        fig = go.Figure()
        fig.add_trace(go.Bar(
            x=weekly["Week"], y=weekly["Installs"],
            marker_color=C["info"], opacity=0.85,
            hovertemplate="<b>%{x}</b><br>Installs: %{y}<extra></extra>",
        ))
        apply_theme(fig, title="Weekly App Installs", height=320,
                          xaxis_title="Week", yaxis_title="Installs", xaxis_tickangle=-35)
        st.plotly_chart(fig, width="stretch")

    # first utm source breakdown
    fsrc = df["first_utm_source"].value_counts().head(10).reset_index()
    fsrc.columns = ["First UTM Source","Count"]
    fsrc = fsrc[fsrc["First UTM Source"].notna()]
    fig = go.Figure(go.Bar(
        x=fsrc["Count"], y=fsrc["First UTM Source"], orientation="h",
        marker_color=C["primary"], text=fsrc["Count"], textposition="outside",
    ))
    apply_theme(fig, title="Top First UTM Sources", height=300)
    fig.update_yaxes(autorange="reversed")
    st.plotly_chart(fig, width="stretch")

with acq3:
    col_a, col_b, col_c = st.columns(3)

    # Platform
    plat = df["platform"].replace("undefined", None).dropna().value_counts().reset_index()
    plat.columns = ["Platform","Users"]
    with col_a:
        fig = go.Figure(go.Pie(
            labels=plat["Platform"], values=plat["Users"],
            hole=0.5, marker_colors=[C["primary"], C["success"], C["warning"]],
            textinfo="percent+label",
        ))
        apply_theme(fig, title="Platform Split", height=300)
        st.plotly_chart(fig, width="stretch")

    # Android brand
    brand = df["android_brand"].replace("undefined", None).dropna().value_counts().head(8).reset_index()
    brand.columns = ["Brand","Users"]
    with col_b:
        fig = go.Figure(go.Bar(
            x=brand["Users"], y=brand["Brand"], orientation="h",
            marker_color=C["info"], text=brand["Users"], textposition="outside",
        ))
        apply_theme(fig, title="Android Brands (Top 8)", height=300)
        fig.update_yaxes(autorange="reversed")
        st.plotly_chart(fig, width="stretch")

    # Android OS version
    os_v = df["android_os_version"].replace("undefined", None).dropna().value_counts().head(8).reset_index()
    os_v.columns = ["OS Version","Users"]
    with col_c:
        fig = go.Figure(go.Bar(
            x=os_v["Users"], y=os_v["OS Version"].astype(str), orientation="h",
            marker_color=C["success"], text=os_v["Users"], textposition="outside",
        ))
        apply_theme(fig, title="Android OS Versions (Top 8)", height=300)
        fig.update_yaxes(autorange="reversed")
        st.plotly_chart(fig, width="stretch")

# ═════════════════════════════════════════════════════════════════════════════
# 3 · APPLICATION FUNNEL
# ═════════════════════════════════════════════════════════════════════════════
st.markdown('<a name="funnel"></a>', unsafe_allow_html=True)
section("🔽", "Application Funnel")

FUNNEL_STEPS = [
    ("Logged In",          None),
    ("Step 1 Started",     "application_step_1_completed"),
    ("Step 2 Completed",   "application_step_2_completed"),
    ("Step 3 Completed",   "application_step_3_completed"),
    ("Step 4 Completed",   "application_step_4_completed"),
    ("App Submitted",      "application_submitted"),
    ("Trial Started",      "tetr_trial_started"),
    ("Interview Booked",   "interview_booked"),
    ("Interview Joined",   "interview_joined"),
]
funnel_vals = [total if col is None else int(df[f"_{col}"].sum()) for _, col in FUNNEL_STEPS]
funnel_lbls = [l for l, _ in FUNNEL_STEPS]
conv_from_prev = ["—"] + [
    f"{100*funnel_vals[i]/funnel_vals[i-1]:.1f}% of prev" if funnel_vals[i-1] else "—"
    for i in range(1, len(funnel_vals))
]
conv_from_top = ["100%"] + [
    f"{100*v/funnel_vals[0]:.1f}% of total" for v in funnel_vals[1:]
]

fa, fb = st.columns([5, 4])

with fa:
    fig = go.Figure(go.Funnel(
        y=funnel_lbls, x=funnel_vals,
        textposition="inside",
        textinfo="value+percent initial",
        marker=dict(color=[
            C["primary"], C["info"], "#5DA8FF", "#4FC3F7", "#29B6F6",
            C["success"], C["warning"], C["danger"], "#E91E63"
        ]),
        connector=dict(line=dict(color=C["border"], width=1)),
        hovertemplate="<b>%{y}</b><br>Users: %{x}<br>%{percentInitial} of total<extra></extra>",
    ))
    apply_theme(fig, title="Full Conversion Funnel", height=420, funnelmode="stack")
    st.plotly_chart(fig, width="stretch")

with fb:
    # waterfall
    deltas = [0] + [funnel_vals[i-1] - funnel_vals[i] for i in range(1, len(funnel_vals))]
    measure = ["absolute"] + ["relative"] * (len(funnel_vals) - 1)
    fig = go.Figure(go.Waterfall(
        orientation="v",
        measure=measure,
        x=funnel_lbls,
        y=[funnel_vals[0]] + [-d for d in deltas[1:]],
        connector=dict(line=dict(color=C["border"])),
        decreasing=dict(marker_color=C["danger"]),
        increasing=dict(marker_color=C["success"]),
        totals=dict(marker_color=C["primary"]),
        text=[str(v) for v in funnel_vals],
        textposition="outside",
        hovertemplate="<b>%{x}</b><br>Users remaining: %{y}<extra></extra>",
    ))
    apply_theme(fig, title="Drop-off at Each Stage", height=420,
                      xaxis_tickangle=-30)
    st.plotly_chart(fig, width="stretch")

# Funnel summary table
funnel_df = pd.DataFrame({
    "Stage": funnel_lbls,
    "Users": funnel_vals,
    "vs Previous": conv_from_prev,
    "vs Total": conv_from_top,
    "Dropped": [0] + [funnel_vals[i-1] - funnel_vals[i] for i in range(1, len(funnel_vals))],
})
st.dataframe(funnel_df, width="stretch", hide_index=True)

# Funnel by source
section("", "Funnel by Traffic Source")
SOURCES = ["Google Ads", "Facebook / Instagram", "Organic (Play Store)", "Direct Install", "Unknown"]
STAGE_COLS = [
    ("Step 1",    "_application_step_1_completed"),
    ("Step 2",    "_application_step_2_completed"),
    ("Step 3",    "_application_step_3_completed"),
    ("Step 4",    "_application_step_4_completed"),
    ("Submitted", "_application_submitted"),
    ("Trial",     "_tetr_trial_started"),
    ("Booked",    "_interview_booked"),
]

fig = go.Figure()
for i, src in enumerate(SOURCES):
    sub = df[df["source"] == src]
    ns = len(sub)
    vals = [ns] + [int(sub[col].sum()) for _, col in STAGE_COLS]
    lbls = ["Logged In"] + [l for l, _ in STAGE_COLS]
    fig.add_trace(go.Bar(
        name=src, x=lbls, y=vals,
        marker_color=PALETTE[i % len(PALETTE)],
        text=vals, textposition="outside",
        hovertemplate=f"<b>{src}</b><br>%{{x}}: %{{y}}<extra></extra>",
    ))
apply_theme(fig, title="Funnel Steps by Traffic Source",
                  barmode="group", height=380, xaxis_tickangle=-15)
st.plotly_chart(fig, width="stretch")

# ═════════════════════════════════════════════════════════════════════════════
# 4 · RETENTION
# ═════════════════════════════════════════════════════════════════════════════
st.markdown('<a name="retention"></a>', unsafe_allow_html=True)
section("🔁", "Retention")

ret_days  = ["Day 1", "Day 3", "Day 7", "Day 30"]
ret_keys  = ["retention_day1", "retention_day3", "retention_day7", "retention_day30"]
ret_vals  = [n[k] for k in ret_keys]
ret_pcts  = [pct_f(v, total) for v in ret_vals]

r1, r2, r3, r4 = st.columns(4)
ret_colors = [C["primary"], C["info"], C["success"], C["warning"]]
for col, day, val, pc, color in zip([r1,r2,r3,r4], ret_days, ret_vals, ret_pcts, ret_colors):
    col.markdown(
        f'<div class="kpi-card" style="border-color:{color}40">'
        f'<div class="kpi-value" style="color:{color}">{pc}%</div>'
        f'<div class="kpi-label">{day} Retention</div>'
        f'<div class="kpi-delta delta-neu">{val:,} users</div>'
        f'</div>',
        unsafe_allow_html=True,
    )

st.markdown("<br>", unsafe_allow_html=True)
col_a, col_b = st.columns([1,1])

with col_a:
    # Retention curve
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=ret_days, y=ret_pcts,
        mode="lines+markers+text",
        line=dict(color=C["primary"], width=3),
        marker=dict(size=12, color=ret_colors, line=dict(width=2, color="white")),
        fill="tozeroy", fillcolor="rgba(108,99,255,0.1)",
        text=[f"{v} users ({p}%)" for v,p in zip(ret_vals,ret_pcts)],
        textposition="top center",
        hovertemplate="<b>%{x}</b><br>%{text}<extra></extra>",
    ))
    apply_theme(fig, title="Retention Curve (% of Production Users)",
                      height=340, yaxis_title="Retention %",
                      yaxis_range=[0, max(ret_pcts)*1.6 if ret_pcts else 30])
    st.plotly_chart(fig, width="stretch")

with col_b:
    # Retention by source
    src_ret = []
    for src in SOURCES:
        sub = df[df["source"] == src]
        ns  = len(sub)
        if ns == 0:
            continue
        src_ret.append({
            "Source": src,
            "Users":  ns,
            "Day 1":  f"{pct_f(sub['_retention_day1'].sum(), ns)}%",
            "Day 3":  f"{pct_f(sub['_retention_day3'].sum(), ns)}%",
            "Day 7":  f"{pct_f(sub['_retention_day7'].sum(), ns)}%",
            "Day 30": f"{pct_f(sub['_retention_day30'].sum(), ns)}%",
        })
    st.markdown(f'<div class="section-header" style="margin-top:.4rem">Retention by Traffic Source</div>',
                unsafe_allow_html=True)
    st.dataframe(pd.DataFrame(src_ret), width="stretch", hide_index=True)

    # Existing web vs new
    existing = int(df["_is_existing_web_user"].sum()) if "_is_existing_web_user" in df.columns else 0
    new_users = total - existing
    fig2 = go.Figure(go.Pie(
        labels=["Existing Web Users", "New Users"],
        values=[existing, new_users],
        hole=0.55,
        marker_colors=[C["info"], C["primary"]],
        textinfo="percent+label",
    ))
    fig2.add_annotation(text=f"<b>{total}</b><br>total", x=0.5, y=0.5,
                        showarrow=False, font_size=13, font_color=C["text"])
    apply_theme(fig2, title="Existing Web vs New Users", height=280)
    st.plotly_chart(fig2, width="stretch")

# Retention events bar
fig = go.Figure()
for day, val, color in zip(ret_days, ret_vals, ret_colors):
    fig.add_trace(go.Bar(
        name=day, x=[day], y=[val],
        marker_color=color,
        text=[f"{val} ({pct_f(val,total)}%)"],
        textposition="outside",
        width=0.4,
    ))
apply_theme(fig, title="Retained Users at Each Milestone",
                  height=280, showlegend=False, yaxis_title="Users",
                  yaxis_range=[0, max(ret_vals)*1.4 if ret_vals else 100])
st.plotly_chart(fig, width="stretch")

# ═════════════════════════════════════════════════════════════════════════════
# 5 · TRIALS & INTERVIEWS
# ═════════════════════════════════════════════════════════════════════════════
st.markdown('<a name="trials"></a>', unsafe_allow_html=True)
section("🎓", "Trials & Interviews")

t1, t2 = st.columns([1,1])

with t1:
    section("", "Tetr Trial")

    # Trial by program type
    tp = df[df["_tetr_trial_started"]]["tetr_trial_program_type"].replace("undefined", None).dropna()
    tp_counts = tp.value_counts().reset_index()
    tp_counts.columns = ["Program","Trials"]

    if len(tp_counts):
        fig = go.Figure(go.Pie(
            labels=tp_counts["Program"].str.title(),
            values=tp_counts["Trials"],
            hole=0.5,
            marker_colors=[C["primary"], C["success"], C["warning"]],
            textinfo="percent+label+value",
        ))
        apply_theme(fig, title="Trial by Program Type", height=280)
        st.plotly_chart(fig, width="stretch")
    else:
        st.info("No trial program type data.")

    # Trial by source
    trial_src = df[df["_tetr_trial_started"]]["source"].value_counts().reset_index()
    trial_src.columns = ["Source","Trials"]
    fig = go.Figure(go.Bar(
        x=trial_src["Source"], y=trial_src["Trials"],
        marker_color=C["warning"], text=trial_src["Trials"], textposition="outside",
    ))
    apply_theme(fig, title="Trials by Traffic Source", height=260,
                      xaxis_tickangle=-15, yaxis_range=[0, trial_src["Trials"].max()*1.4 if len(trial_src) else 10])
    st.plotly_chart(fig, width="stretch")

with t2:
    section("", "Interview Pipeline")

    # Interview funnel
    int_steps = [
        ("Link Opened",      n.get("interview_link_opened", 0)),
        ("Interview Booked", n.get("interview_booked", 0)),
        ("Interview Joined", n.get("interview_joined", 0)),
    ]
    int_colors = [C["info"], C["warning"], C["success"]]

    i_col1, i_col2, i_col3 = st.columns(3)
    for col, (label, val), color in zip([i_col1,i_col2,i_col3], int_steps, int_colors):
        col.markdown(
            f'<div class="kpi-card" style="border-color:{color}40">'
            f'<div class="kpi-value" style="color:{color}">{val}</div>'
            f'<div class="kpi-label">{label}</div>'
            f'<div class="kpi-delta delta-neu">{pct(val,total)} of users</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

    st.markdown("<br>", unsafe_allow_html=True)

    fig = go.Figure(go.Funnel(
        y=[l for l,_ in int_steps],
        x=[v for _,v in int_steps],
        textinfo="value+percent initial",
        marker=dict(color=int_colors),
        hovertemplate="<b>%{y}</b><br>Count: %{x}<extra></extra>",
    ))
    apply_theme(fig, title="Interview Conversion Funnel", height=260)
    st.plotly_chart(fig, width="stretch")

    # Interview link type
    link_type = df["interview_link_type"].replace("undefined", None).dropna().value_counts().reset_index()
    link_type.columns = ["Link Type","Count"]
    if len(link_type):
        fig = go.Figure(go.Bar(
            x=link_type["Link Type"], y=link_type["Count"],
            marker_color=C["info"], text=link_type["Count"], textposition="outside",
        ))
        apply_theme(fig, title="Interview Link Types", height=240,
                          yaxis_range=[0, link_type["Count"].max()*1.5])
        st.plotly_chart(fig, width="stretch")

# Application program type
section("", "Application Program Interest")
ap1, ap2 = st.columns(2)

app_prog = df[df["application_program_type"].notna()]["application_program_type"].replace("undefined",None).dropna()
app_prog = app_prog[app_prog.str.lower().isin(["bachelors","masters"])]
app_prog_c = app_prog.str.title().value_counts().reset_index()
app_prog_c.columns = ["Program","Users"]

sub_prog = df[df["_application_submitted"] & df["application_program_type"].notna()]
sub_prog_s = sub_prog["application_program_type"].replace("undefined",None).dropna()
sub_prog_s = sub_prog_s[sub_prog_s.str.lower().isin(["bachelors","masters"])].str.title().value_counts().reset_index()
sub_prog_s.columns = ["Program","Submitted"]

with ap1:
    if len(app_prog_c):
        fig = go.Figure(go.Pie(
            labels=app_prog_c["Program"], values=app_prog_c["Users"],
            hole=0.5, marker_colors=[C["primary"], C["success"]],
            textinfo="percent+label+value",
        ))
        apply_theme(fig, title="Applications Started by Program", height=280)
        st.plotly_chart(fig, width="stretch")

with ap2:
    if len(sub_prog_s):
        fig = go.Figure(go.Bar(
            x=sub_prog_s["Program"], y=sub_prog_s["Submitted"],
            marker_color=[C["primary"], C["success"]],
            text=sub_prog_s["Submitted"], textposition="outside",
        ))
        apply_theme(fig, title="Submitted Applications by Program",
                          height=280, yaxis_range=[0, sub_prog_s["Submitted"].max()*1.5])
        st.plotly_chart(fig, width="stretch")

# ═════════════════════════════════════════════════════════════════════════════
# 6 · GEOGRAPHY
# ═════════════════════════════════════════════════════════════════════════════
st.markdown('<a name="geography"></a>', unsafe_allow_html=True)
section("🌍", "Geography")

geo1, geo2, geo3 = st.columns(3)

with geo1:
    countries = df["country_code"].value_counts().head(12).reset_index()
    countries.columns = ["Country","Users"]
    fig = go.Figure(go.Bar(
        x=countries["Users"], y=countries["Country"], orientation="h",
        marker=dict(color=countries["Users"], colorscale=[[0,C["border"]],[1,C["primary"]]],
                    showscale=False),
        text=countries["Users"], textposition="outside",
        hovertemplate="<b>%{y}</b><br>Users: %{x}<extra></extra>",
    ))
    apply_theme(fig, title="Top Countries", height=380)
    fig.update_yaxes(autorange="reversed")
    st.plotly_chart(fig, width="stretch")

with geo2:
    cities = df["city"].replace("", None).dropna()
    cities = cities[cities.str.strip() != ""].value_counts().head(12).reset_index()
    cities.columns = ["City","Users"]
    fig = go.Figure(go.Bar(
        x=cities["Users"], y=cities["City"], orientation="h",
        marker=dict(color=cities["Users"], colorscale=[[0,C["border"]],[1,C["success"]]],
                    showscale=False),
        text=cities["Users"], textposition="outside",
        hovertemplate="<b>%{y}</b><br>Users: %{x}<extra></extra>",
    ))
    apply_theme(fig, title="Top Cities", height=380)
    fig.update_yaxes(autorange="reversed")
    st.plotly_chart(fig, width="stretch")

with geo3:
    regions = df["region"].replace("", None).dropna()
    regions = regions[regions.str.strip() != ""].value_counts().head(12).reset_index()
    regions.columns = ["Region","Users"]
    fig = go.Figure(go.Bar(
        x=regions["Users"], y=regions["Region"], orientation="h",
        marker=dict(color=regions["Users"], colorscale=[[0,C["border"]],[1,C["warning"]]],
                    showscale=False),
        text=regions["Users"], textposition="outside",
        hovertemplate="<b>%{y}</b><br>Users: %{x}<extra></extra>",
    ))
    apply_theme(fig, title="Top Regions", height=380)
    fig.update_yaxes(autorange="reversed")
    st.plotly_chart(fig, width="stretch")

# ═════════════════════════════════════════════════════════════════════════════
# 7 · DEVICES
# ═════════════════════════════════════════════════════════════════════════════
st.markdown('<a name="devices"></a>', unsafe_allow_html=True)
section("📱", "Devices & Platform")

d1c, d2c = st.columns([1,2])

with d1c:
    plat2 = df["install_platform"].replace("undefined",None).dropna().value_counts().reset_index()
    plat2.columns = ["Platform","Users"]
    fig = go.Figure(go.Pie(
        labels=plat2["Platform"], values=plat2["Users"],
        hole=0.55, marker_colors=[C["primary"], C["success"], C["warning"]],
        textinfo="percent+label+value",
    ))
    apply_theme(fig, title="Install Platform", height=300)
    st.plotly_chart(fig, width="stretch")

with d2c:
    top_models = df["android_model"].replace("undefined",None).dropna().value_counts().head(10).reset_index()
    top_models.columns = ["Model","Users"]
    fig = go.Figure(go.Bar(
        x=top_models["Users"], y=top_models["Model"], orientation="h",
        marker=dict(color=top_models["Users"], colorscale=[[0,C["border"]],[1,C["info"]]], showscale=False),
        text=top_models["Users"], textposition="outside",
    ))
    apply_theme(fig, title="Top Android Models", height=300)
    fig.update_yaxes(autorange="reversed")
    st.plotly_chart(fig, width="stretch")

# ─────────────────────────────────────────────────────────────────────────────
# FOOTER
# ─────────────────────────────────────────────────────────────────────────────
st.markdown("---")
st.markdown(
    f'<div style="text-align:center;color:{C["muted"]};font-size:0.78rem;padding:0.5rem 0">'
    f'TETR Analytics · Production data only · {data_label}'
    f'</div>',
    unsafe_allow_html=True,
)
