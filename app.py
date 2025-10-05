
import streamlit as st
import pandas as pd
import plotly.express as px
import random
import subprocess, sys
from PIL import Image
import os, time, re
import networkx as nx
from pyvis.network import Network
import streamlit.components.v1 as components
from pathlib import Path

st.set_page_config(page_title="LunaBioLens Dashboard", page_icon="🌙", layout="wide")

# ---- Paths (fixed, consistent)
BASE_DIR = Path(__file__).parent.resolve()
DATA_CSV = BASE_DIR / "data.csv"
LOGO_PNG = BASE_DIR / "nasa_logo.png"

# ---- NASA Logo (optional)
if LOGO_PNG.exists():
    try:
        logo = Image.open(LOGO_PNG)
        st.image(logo, width=120)
    except Exception:
        pass

st.title("🌙 LunaBioLens Dashboard")

# Show last update/size for data.csv (reassurance)
if DATA_CSV.exists():
    info = os.stat(DATA_CSV)
    st.caption(f"Last updated: {time.ctime(info.st_mtime)} • Size: {info.st_size} bytes")
st.caption("Explore NASA’s space biology experiments")

# ---- Data loader (single source of truth)
def load_df():
    return pd.read_csv(DATA_CSV)

# ---- Update button (runs update_data.py in the same folder, then reloads)
if st.button("🔄 Update data from OpenAlex"):
    with st.spinner("Fetching latest papers..."):
        res = subprocess.run(
            [sys.executable, str(BASE_DIR / "update_data.py")],
            capture_output=True, text=True, cwd=str(BASE_DIR)
        )
    st.code(res.stdout or res.stderr)
    st.success("Done. Reloading data…")
    try:
        st.cache_data.clear()
    except Exception:
        pass
    st.rerun()

# ---- Load data (stop early if missing)
if not DATA_CSV.exists():
    st.error("⚠️ data.csv not found next to app.py.")
    st.stop()

df = load_df()

# ---- Cleanup
for col in ["paper", "organism", "condition", "result", "summary"]:
    if col in df.columns:
        df[col] = df[col].astype(str)
if "year" in df.columns:
    df["year"] = pd.to_numeric(df["year"], errors="coerce")

# =========================
# Advanced Filters
# =========================
left, right = st.columns([2, 1])

with left:
    kw_raw = st.text_input("🔎 Keywords (space-separated, AND logic):", "")
    keywords = [k.strip().lower() for k in kw_raw.split() if k.strip()]

with right:
    if "year" in df.columns and df["year"].notna().any():
        y_min, y_max = int(df["year"].min()), int(df["year"].max())
        year_range = st.slider("🗓️ Year range", min_value=y_min, max_value=y_max, value=(y_min, y_max))
    else:
        year_range = None

o1, o2, o3 = st.columns(3)
with o1:
    organisms = sorted(df["organism"].dropna().unique().tolist()) if "organism" in df.columns else []
    organism_sel = st.multiselect("🧫 Organism", organisms)
with o2:
    conditions = sorted(df["condition"].dropna().unique().tolist()) if "condition" in df.columns else []
    condition_sel = st.multiselect("🧪 Condition", conditions)
with o3:
    results_opts = sorted(df["result"].dropna().unique().tolist()) if "result" in df.columns else []
    result_sel = st.multiselect("📈 Result", results_opts)

filtered = df.copy()

# apply year filter
if year_range and "year" in filtered.columns:
    filtered = filtered[(filtered["year"] >= year_range[0]) & (filtered["year"] <= year_range[1])]

# entity filters
if organism_sel and "organism" in filtered.columns:
    filtered = filtered[filtered["organism"].isin(organism_sel)]
if condition_sel and "condition" in filtered.columns:
    filtered = filtered[filtered["condition"].isin(condition_sel)]
if result_sel and "result" in filtered.columns:
    filtered = filtered[filtered["result"].isin(result_sel)]

# keyword AND match across main text fields
if keywords:
    def row_match(r):
        blob = " ".join([str(r.get(c, "")) for c in ["paper", "organism", "condition", "result", "summary"]]).lower()
        return all(k in blob for k in keywords)
    filtered = filtered[filtered.apply(row_match, axis=1)]

st.success(f"✅ Loaded {len(df)} records • Showing {len(filtered)}")
st.dataframe(filtered, use_container_width=True)

# Download current filtered table
st.download_button(
    "⬇️ Download current table (CSV)",
    filtered.to_csv(index=False).encode("utf-8"),
    file_name="filtered.csv",
    mime="text/csv"
)

# Upload preview (does not overwrite data.csv)
st.markdown("### Upload CSV (preview)")
uploaded = st.file_uploader("Upload a CSV to preview (won’t overwrite data.csv).", type=["csv"])
if uploaded:
    up_df = pd.read_csv(uploaded)
    st.dataframe(up_df, use_container_width=True)

st.divider()

# =========================
# AI Summary (templated, offline)
# =========================
st.subheader("🤖 AI Summary")
if len(filtered) == 0:
    st.info("No records match the current filters.")
else:
    chosen = st.selectbox("Select a paper to summarize:", filtered["paper"].unique())
    if st.button("✨ Generate Summary"):
        row = filtered[filtered["paper"] == chosen].iloc[0]
        templates = [
            f"Study **'{row['paper']}'** examined **{row.get('organism','')}** under **{row.get('condition','')}** and observed **{row.get('result','')}**. "
            f"This suggests {random.choice(['altered adaptation in space', 'gravity-sensitive pathways', 'implications for long-duration missions'])}.",
            f"In **'{row['paper']}'**, results indicate **{row.get('result','')}** in **{row.get('organism','')}** exposed to **{row.get('condition','')}**, "
            f"highlighting {random.choice(['distinct space-driven responses', 'changes in cellular behavior', 'the need for further experiments'])}.",
            f"'{row['paper']}' shows **{row.get('organism','')}** under **{row.get('condition','')}** experienced **{row.get('result','')}** — offering insight for lunar/Mars missions."
        ]
        st.info(random.choice(templates))

st.divider()

# =========================
# Visualizations
# =========================
st.subheader("📊 Trends & Visualizations")

c1, c2 = st.columns(2)

with c1:
    if "organism" in filtered.columns and len(filtered) > 0:
        org_counts = filtered["organism"].value_counts().reset_index()
        org_counts.columns = ["organism", "count"]
        fig_org = px.bar(org_counts, x="organism", y="count", title="Experiments by Organism")
        st.plotly_chart(fig_org, use_container_width=True)
    else:
        st.info("No organism column available.")

with c2:
    if "condition" in filtered.columns and len(filtered) > 0:
        cond_counts = filtered["condition"].value_counts().reset_index()
        cond_counts.columns = ["condition", "count"]
        fig_cond = px.bar(cond_counts, x="condition", y="count", title="Experiments by Condition")
        st.plotly_chart(fig_cond, use_container_width=True)
    else:
        st.info("No condition column available.")

st.markdown("### Organism × Condition")
if all(col in filtered.columns for col in ["organism", "condition"]) and len(filtered) > 0:
    cross = pd.crosstab(filtered["organism"], filtered["condition"])
    fig_heat = px.imshow(
        cross,
        labels=dict(x="Condition", y="Organism", color="Count"),
        title="Co-occurrence Heatmap",
        aspect="auto",
        text_auto=True
    )
    st.plotly_chart(fig_heat, use_container_width=True)
else:
    st.info("Need both organism and condition columns.")

st.markdown("### Timeline")
if "year" in filtered.columns and filtered["year"].notna().any():
    timeline = filtered.dropna(subset=["year"]).groupby("year").size().reset_index(name="papers")
    fig_time = px.line(timeline, x="year", y="papers", markers=True, title="Papers by Year")
    st.plotly_chart(fig_time, use_container_width=True)
else:
    st.caption("Add a 'year' column in data.csv to show a timeline.")

st.divider()

# =========================
# Knowledge Graph (Organism ↔ Condition ↔ Result)
# =========================
st.subheader("🕸️ Knowledge Graph (Organism ↔ Condition ↔ Result)")
if len(filtered) == 0 or not all(c in filtered.columns for c in ["organism", "condition", "result"]):
    st.info("Need non-empty data with columns: organism, condition, result.")
else:
    G = nx.Graph()
    for _, r in filtered.iterrows():
        org = str(r["organism"]).strip()
        con = str(r["condition"]).strip()
        res = str(r["result"]).strip()
        if org: G.add_node(("org", org), label=org, group="organism")
        if con: G.add_node(("con", con), label=con, group="condition")
        if res: G.add_node(("res", res), label=res, group="result")
        if org and con: G.add_edge(("org", org), ("con", con))
        if con and res: G.add_edge(("con", con), ("res", res))
        if org and res: G.add_edge(("org", org), ("res", res))

    net = Network(height="520px", width="100%", bgcolor="#ffffff", font_color="#222222", notebook=False, directed=False)
    for n, attrs in G.nodes(data=True):
        node_id = f"{n[0]}::{n[1]}"
        label = attrs.get("label", n[1])
        group = attrs.get("group", "node")
        color = {"organism": "#6baed6", "condition": "#74c476", "result": "#fd8d3c"}.get(group, "#9e9ac8")
        net.add_node(node_id, label=label, color=color)
    for u, v in G.edges():
        net.add_edge(f"{u[0]}::{u[1]}", f"{v[0]}::{v[1]}")

    net.set_options("""{
      "nodes": {"shape": "dot", "scaling": {"min": 5, "max": 25}},
      "physics": {"stabilization": true, "barnesHut": {"gravitationalConstant": -20000}}
    }""")

    net.save_graph(str(BASE_DIR / "kg.html"))
    with open(BASE_DIR / "kg.html", "r", encoding="utf-8") as f:
        components.html(f.read(), height=540, scrolling=True)
