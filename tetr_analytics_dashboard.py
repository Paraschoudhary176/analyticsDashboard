"""
TETR App — Mixpanel Analytics Dashboard
========================================
Reads mixpannelreal2data.csv and produces a multi-page PDF report + individual PNGs.

Requirements:
    pip install pandas matplotlib seaborn

Usage:
    python tetr_analytics_dashboard.py
    # Outputs: tetr_analytics_report.pdf  (all charts in one file)
    #          tetr_analytics_report/      (individual PNG per chart)
"""

import os
import re
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.backends.backend_pdf import PdfPages
import seaborn as sns
from datetime import datetime

# ── Config ────────────────────────────────────────────────────────────────────
CSV_PATH    = "mixpannelreal2data.csv"     # relative to this script
OUT_PDF     = "tetr_analytics_report.pdf"
OUT_DIR     = "tetr_analytics_report"
BRAND_COLOR = "#5B4CF5"                    # TETR purple
PALETTE     = ["#5B4CF5", "#FF6B6B", "#48CAE4", "#F4A261", "#2EC4B6"]

os.makedirs(OUT_DIR, exist_ok=True)

# ── Helpers ───────────────────────────────────────────────────────────────────
SENTINELS = {"", "undefined", "null", "none", "(not set)", "false", "0", "nan"}

def is_valid(v):
    return str(v).strip().lower() not in SENTINELS

def is_true(v):
    return str(v).strip().lower() in ("true", "1")

def pct(n, total):
    return f"{100 * n / total:.1f}%" if total else "0%"

def save(fig, name, pdf):
    fig.tight_layout(rect=[0, 0, 1, 0.95])
    pdf.savefig(fig, bbox_inches="tight")
    fig.savefig(os.path.join(OUT_DIR, f"{name}.png"), dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  ✓ {name}")

# ── Load data ─────────────────────────────────────────────────────────────────
script_dir = os.path.dirname(os.path.abspath(__file__))
df_raw = pd.read_csv(
    os.path.join(script_dir, CSV_PATH),
    dtype=str,
    low_memory=False,
    na_values=["undefined", "null", "(not set)", ""],
)
df_raw.columns = df_raw.columns.str.strip().str.lstrip("$")

# Production-only slice
df = df_raw[df_raw["mode"].str.strip().str.lower() == "production"].copy()
total = len(df)
print(f"\n📊 Production profiles loaded: {total}")
print(f"   Total CSV rows: {len(df_raw)}\n")

# ── Source segmentation ───────────────────────────────────────────────────────
def segment(row):
    gclid  = str(row.get("gclid", "")).strip().lower()
    fbclid = str(row.get("fbclid", "")).strip().lower()
    src    = str(row.get("utm_source", "")).strip().lower()
    if gclid not in SENTINELS or src == "google":
        return "Google Ads"
    if fbclid not in SENTINELS or src in ("apps.facebook.com", "facebook", "apps.instagram.com", "ig", "instagram", "meta", "fb"):
        return "Facebook / Instagram"
    if src == "google-play":
        return "Organic (Play Store)"
    if src == "direct_install":
        return "Direct Install"
    return "Unknown"

df["source"] = df.apply(segment, axis=1)

# Funnel columns
FUNNEL_COLS = [
    ("Logged In",           None),
    ("Step 1 Started",      "application_step_1_completed"),
    ("Step 2 Completed",    "application_step_2_completed"),
    ("Step 3 Completed",    "application_step_3_completed"),
    ("Step 4 Completed",    "application_step_4_completed"),
    ("App Submitted",       "application_submitted"),
    ("Tetr Trial Started",  "tetr_trial_started"),
    ("Interview Booked",    "interview_booked"),
    ("Interview Joined",    "interview_joined"),
]

def funnel_counts(subset):
    counts = []
    n = len(subset)
    for label, col in FUNNEL_COLS:
        if col is None:
            counts.append((label, n))
        else:
            counts.append((label, subset[col].apply(is_true).sum()))
    return counts


# ═════════════════════════════════════════════════════════════════════════════
with PdfPages(os.path.join(script_dir, OUT_PDF)) as pdf:

    # ── Title page ────────────────────────────────────────────────────────────
    fig = plt.figure(figsize=(12, 6))
    fig.patch.set_facecolor(BRAND_COLOR)
    ax = fig.add_subplot(111)
    ax.set_facecolor(BRAND_COLOR)
    ax.axis("off")
    ax.text(0.5, 0.65, "TETR App", ha="center", va="center",
            fontsize=52, fontweight="bold", color="white", transform=ax.transAxes)
    ax.text(0.5, 0.45, "Analytics & Funnel Report", ha="center", va="center",
            fontsize=26, color="white", alpha=0.85, transform=ax.transAxes)
    ax.text(0.5, 0.28, f"Based on Mixpanel export  ·  {total} production users  ·  April 2026",
            ha="center", va="center", fontsize=13, color="white", alpha=0.65, transform=ax.transAxes)
    save(fig, "00_title", pdf)

    # ── 1. Overall funnel (bar chart) ─────────────────────────────────────────
    counts = funnel_counts(df)
    labels = [c[0] for c in counts]
    values = [c[1] for c in counts]

    fig, ax = plt.subplots(figsize=(14, 6))
    fig.suptitle("Overall Conversion Funnel — All Production Users", fontsize=15, fontweight="bold")
    bars = ax.bar(labels, values, color=BRAND_COLOR, edgecolor="white", linewidth=0.5)
    for bar, val in zip(bars, values):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 1,
                str(val), ha="center", va="bottom", fontsize=10, fontweight="bold")
    # Drop-off % annotations
    for i in range(1, len(values)):
        if values[i - 1] > 0:
            drop = 100 * (1 - values[i] / values[i - 1])
            ax.annotate(f"−{drop:.0f}%",
                        xy=(i, values[i] + values[0] * 0.02),
                        fontsize=8, color="#FF6B6B", ha="center")
    ax.set_ylabel("Users", fontsize=11)
    ax.set_ylim(0, max(values) * 1.2)
    ax.tick_params(axis="x", rotation=20)
    ax.spines[["top", "right"]].set_visible(False)
    save(fig, "01_overall_funnel", pdf)

    # ── 2. Funnel drop-off waterfall ──────────────────────────────────────────
    fig, ax = plt.subplots(figsize=(14, 7))
    fig.suptitle("Funnel Drop-off at Each Stage", fontsize=15, fontweight="bold")
    retained = [v for v in values]
    dropped  = [0] + [max(0, values[i-1] - values[i]) for i in range(1, len(values))]
    x = range(len(labels))
    ax.bar(x, retained, label="Retained", color=BRAND_COLOR, alpha=0.85)
    ax.bar(x, dropped, bottom=retained, label="Dropped", color="#FF6B6B", alpha=0.6)
    for i, (r, d) in enumerate(zip(retained, dropped)):
        if d > 0:
            ax.text(i, r + d + 1, f"-{d}", ha="center", va="bottom", fontsize=9,
                    color="#FF6B6B", fontweight="bold")
    ax.set_xticks(list(x))
    ax.set_xticklabels(labels, rotation=20, ha="right")
    ax.set_ylabel("Users")
    ax.legend()
    ax.spines[["top", "right"]].set_visible(False)
    save(fig, "02_funnel_waterfall", pdf)

    # ── 3. Funnel by source (grouped bar) ─────────────────────────────────────
    SOURCES = ["Google Ads", "Facebook / Instagram", "Organic (Play Store)", "Direct Install"]
    STAGES  = [
        ("Step 1", "application_step_1_completed"),
        ("Step 2", "application_step_2_completed"),
        ("Step 3", "application_step_3_completed"),
        ("Step 4", "application_step_4_completed"),
        ("Submitted", "application_submitted"),
        ("Trial", "tetr_trial_started"),
        ("Interview\nBooked", "interview_booked"),
    ]

    fig, axes = plt.subplots(1, len(SOURCES), figsize=(18, 6), sharey=False)
    fig.suptitle("Funnel Movement by Traffic Source", fontsize=15, fontweight="bold")

    for ax, src in zip(axes, SOURCES):
        subset = df[df["source"] == src]
        n      = len(subset)
        stage_vals = [n] + [subset[col].apply(is_true).sum() for _, col in STAGES]
        stage_lbls = ["Logged\nIn"] + [s[0] for s in STAGES]
        colors = [BRAND_COLOR if v == stage_vals[0] else
                  "#48CAE4" if v > 0 else "#E0E0E0" for v in stage_vals]
        bars = ax.bar(stage_lbls, stage_vals, color=colors, edgecolor="white")
        for bar, val in zip(bars, stage_vals):
            ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.3,
                    str(val), ha="center", va="bottom", fontsize=8, fontweight="bold")
        ax.set_title(f"{src}\n({n} users)", fontsize=10, fontweight="bold")
        ax.tick_params(axis="x", labelsize=7, rotation=15)
        ax.spines[["top", "right"]].set_visible(False)

    save(fig, "03_funnel_by_source", pdf)

    # ── 4. Source breakdown pie ───────────────────────────────────────────────
    source_counts = df["source"].value_counts()
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6))
    fig.suptitle("Traffic Source Distribution (Production Users)", fontsize=15, fontweight="bold")

    wedges, texts, autotexts = ax1.pie(
        source_counts.values,
        labels=source_counts.index,
        autopct="%1.1f%%",
        colors=PALETTE[:len(source_counts)],
        startangle=140,
        wedgeprops=dict(edgecolor="white", linewidth=1.5),
    )
    for t in autotexts:
        t.set_fontsize(9)
    ax1.set_title("By User Count", fontsize=12)

    # Submissions per source
    subs_by_source = df[df["application_submitted"].apply(is_true)]["source"].value_counts().reindex(source_counts.index, fill_value=0)
    ax2.bar(subs_by_source.index, subs_by_source.values,
            color=PALETTE[:len(subs_by_source)], edgecolor="white")
    for i, v in enumerate(subs_by_source.values):
        ax2.text(i, v + 0.2, str(v), ha="center", fontsize=11, fontweight="bold")
    ax2.set_title("Applications Submitted by Source", fontsize=12)
    ax2.set_ylabel("Submissions")
    ax2.tick_params(axis="x", rotation=15)
    ax2.spines[["top", "right"]].set_visible(False)
    save(fig, "04_source_distribution", pdf)

    # ── 5. Monthly installs trend ─────────────────────────────────────────────
    df["install_month"] = pd.to_datetime(df["install_date"], errors="coerce").dt.to_period("M")
    monthly = df["install_month"].value_counts().sort_index()
    monthly = monthly[monthly.index.notna()]

    fig, ax = plt.subplots(figsize=(10, 5))
    fig.suptitle("Monthly App Installs Tracked (Production)", fontsize=15, fontweight="bold")
    ax.plot([str(m) for m in monthly.index], monthly.values,
            marker="o", color=BRAND_COLOR, linewidth=2.5, markersize=8)
    ax.fill_between(range(len(monthly)), monthly.values, alpha=0.15, color=BRAND_COLOR)
    for i, (m, v) in enumerate(zip(monthly.index, monthly.values)):
        ax.text(i, v + 1, str(v), ha="center", fontsize=11, fontweight="bold", color=BRAND_COLOR)
    ax.set_xticks(range(len(monthly)))
    ax.set_xticklabels([str(m) for m in monthly.index])
    ax.set_ylabel("Installs")
    ax.set_ylim(0, monthly.max() * 1.3)
    ax.spines[["top", "right"]].set_visible(False)
    save(fig, "05_monthly_installs", pdf)

    # ── 6. Retention curve ────────────────────────────────────────────────────
    ret_days  = ["Day 1", "Day 3", "Day 7", "Day 30"]
    ret_cols  = ["retention_day1", "retention_day3", "retention_day7", "retention_day30"]
    ret_vals  = [df[c].apply(is_true).sum() for c in ret_cols]
    ret_pcts  = [100 * v / total for v in ret_vals]

    fig, ax = plt.subplots(figsize=(9, 5))
    fig.suptitle("User Retention After First Session", fontsize=15, fontweight="bold")
    ax.plot(ret_days, ret_pcts, marker="o", color="#F4A261", linewidth=2.5, markersize=9)
    ax.fill_between(range(len(ret_days)), ret_pcts, alpha=0.15, color="#F4A261")
    for i, (d, v, pv) in enumerate(zip(ret_days, ret_vals, ret_pcts)):
        ax.text(i, pv + 0.5, f"{v} users\n({pv:.1f}%)", ha="center", fontsize=9, fontweight="bold")
    ax.set_ylabel("% of Production Users")
    ax.set_ylim(0, max(ret_pcts) * 1.5)
    ax.spines[["top", "right"]].set_visible(False)
    save(fig, "06_retention", pdf)

    # ── 7. Top cities heatmap ─────────────────────────────────────────────────
    cities = df["city"].value_counts().head(12)
    cities = cities[cities.index.notna() & (cities.index.str.strip() != "")]

    fig, ax = plt.subplots(figsize=(10, 5))
    fig.suptitle("Top Cities by User Count", fontsize=15, fontweight="bold")
    bars = ax.barh(cities.index[::-1], cities.values[::-1], color=BRAND_COLOR, alpha=0.8)
    for bar, val in zip(bars, cities.values[::-1]):
        ax.text(val + 1, bar.get_y() + bar.get_height() / 2,
                str(val), va="center", fontsize=10)
    ax.set_xlabel("Users")
    ax.spines[["top", "right"]].set_visible(False)
    save(fig, "07_top_cities", pdf)

    # ── 8. Program type split ─────────────────────────────────────────────────
    prog = df[df["application_program_type"].notna()]["application_program_type"].str.strip().str.lower()
    prog = prog[prog.isin(["bachelors", "masters"])].value_counts()

    if len(prog):
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))
        fig.suptitle("Program Interest — Bachelors vs Masters", fontsize=15, fontweight="bold")

        ax1.pie(prog.values, labels=[p.title() for p in prog.index],
                autopct="%1.1f%%", colors=["#5B4CF5", "#48CAE4"],
                wedgeprops=dict(edgecolor="white", linewidth=2), startangle=90)
        ax1.set_title("All Applications Started")

        # Submitted only
        sub_prog = df[df["application_submitted"].apply(is_true) &
                      df["application_program_type"].notna()]["application_program_type"]\
                   .str.strip().str.lower().value_counts()
        ax2.bar([p.title() for p in sub_prog.index], sub_prog.values,
                color=["#5B4CF5", "#48CAE4"][:len(sub_prog)], edgecolor="white")
        for i, v in enumerate(sub_prog.values):
            ax2.text(i, v + 0.2, str(v), ha="center", fontsize=13, fontweight="bold")
        ax2.set_title("Submitted Applications")
        ax2.set_ylabel("Count")
        ax2.spines[["top", "right"]].set_visible(False)
        save(fig, "08_program_split", pdf)

    # ── 9. Conversion rate table (summary) ───────────────────────────────────
    table_data = []
    for src in SOURCES:
        subset = df[df["source"] == src]
        n      = len(subset)
        s1     = subset["application_step_1_completed"].apply(is_true).sum()
        sub    = subset["application_submitted"].apply(is_true).sum()
        tri    = subset["tetr_trial_started"].apply(is_true).sum()
        ib     = subset["interview_booked"].apply(is_true).sum()
        table_data.append([
            src, n,
            f"{s1} ({pct(s1,n)})",
            f"{sub} ({pct(sub,n)})",
            f"{tri} ({pct(tri,n)})",
            f"{ib} ({pct(ib,n)})",
        ])

    col_labels = ["Source", "Logged In", "Step 1 Started", "Submitted", "Trial", "Interview\nBooked"]
    fig, ax = plt.subplots(figsize=(14, 4))
    fig.suptitle("Conversion Summary by Traffic Source", fontsize=15, fontweight="bold")
    ax.axis("off")
    tbl = ax.table(
        cellText=table_data,
        colLabels=col_labels,
        cellLoc="center",
        loc="center",
        bbox=[0, 0, 1, 1],
    )
    tbl.auto_set_font_size(False)
    tbl.set_fontsize(10)
    for (row, col), cell in tbl.get_celld().items():
        if row == 0:
            cell.set_facecolor(BRAND_COLOR)
            cell.set_text_props(color="white", fontweight="bold")
        elif row % 2 == 0:
            cell.set_facecolor("#F5F5FF")
        cell.set_edgecolor("#DDDDDD")
    save(fig, "09_conversion_table", pdf)

    # ── 10. Key metrics scorecard ─────────────────────────────────────────────
    step1   = df["application_step_1_completed"].apply(is_true).sum()
    sub     = df["application_submitted"].apply(is_true).sum()
    trial   = df["tetr_trial_started"].apply(is_true).sum()
    ib      = df["interview_booked"].apply(is_true).sum()
    ij      = df["interview_joined"].apply(is_true).sum()
    d1      = df["retention_day1"].apply(is_true).sum()

    metrics = [
        ("Production\nUsers", str(total), BRAND_COLOR),
        ("Started\nStep 1", f"{step1}\n({pct(step1,total)})", "#48CAE4"),
        ("Applications\nSubmitted", f"{sub}\n({pct(sub,total)})", "#2EC4B6"),
        ("Tetr Trial\nStarted", f"{trial}\n({pct(trial,total)})", "#F4A261"),
        ("Interviews\nBooked", f"{ib}", "#FF6B6B"),
        ("Day 1\nRetention", f"{d1}\n({pct(d1,total)})", "#5B4CF5"),
    ]

    fig, axes = plt.subplots(1, len(metrics), figsize=(16, 4))
    fig.suptitle("Key Metrics Scorecard", fontsize=15, fontweight="bold")
    for ax, (label, value, color) in zip(axes, metrics):
        ax.set_facecolor(color)
        ax.axis("off")
        ax.text(0.5, 0.58, value, ha="center", va="center", fontsize=18,
                fontweight="bold", color="white", transform=ax.transAxes)
        ax.text(0.5, 0.22, label, ha="center", va="center", fontsize=10,
                color="white", alpha=0.85, transform=ax.transAxes)
        for spine in ax.spines.values():
            spine.set_visible(False)
    save(fig, "10_scorecard", pdf)

    # PDF metadata
    d = pdf.infodict()
    d["Title"]   = "TETR Analytics Report — April 2026"
    d["Author"]  = "TETR Analytics"
    d["Subject"] = "Mixpanel Funnel Analysis"

print(f"\n✅ Report saved:")
print(f"   PDF  → {OUT_PDF}")
print(f"   PNGs → {OUT_DIR}/")


