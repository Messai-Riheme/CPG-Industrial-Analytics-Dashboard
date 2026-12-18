"""Reference page (linked from Data Quality): technical status of the processed dataset (kept out of the business pages)."""
import json
import platform
from datetime import datetime

import pandas as pd
import streamlit as st

from dashboard import data
from dashboard.components import back_to_quality, card, fmt, kpi_row, section
from src import config, pipeline

back_to_quality()
b = data.load_bundle()
meta_path = config.PROCESSED_DIR / "run_metadata.json"
meta = json.loads(meta_path.read_text()) if meta_path.exists() else {}
inv = b.inventory
dups = int(inv["duplicate_of"].notna().sum()) if "duplicate_of" in inv else 0
generated = pd.Timestamp(meta["generated_at"]).strftime("%d %b %Y, %H:%M") if meta.get("generated_at") else "–"

kpi_row([
    {"label": "Last processing run", "value": generated, "note": f"pipeline duration {fmt(meta.get('seconds'), 1)} s"},
    {"label": "Records processed", "value": fmt(len(b.df)), "note": f"{fmt(int(b.df['use_for_kpi'].sum()))} used for KPIs"},
    {"label": "Source files", "value": fmt(len(inv)), "note": f"{fmt(len(inv) - dups)} distinct · {dups} byte-identical duplicate(s)"},
    {"label": "Operating episodes", "value": fmt(len(b.episodes)), "note": f"{fmt(len(b.daily))} system-days"},
])

section("Processed outputs", "Files written by the pipeline to data/processed")
rows = []
for key, name in pipeline.OUTPUTS.items():
    p = config.PROCESSED_DIR / name
    rows.append({"dataset": key, "file": name, "exists": p.exists(),
                 "size_kb": round(p.stat().st_size / 1024, 1) if p.exists() else None,
                 "modified": datetime.fromtimestamp(p.stat().st_mtime) if p.exists() else None})
st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True,
             column_config={"dataset": "Dataset", "file": "File", "exists": "Present",
                            "size_kb": st.column_config.NumberColumn("Size (KB)", format="%.1f"),
                            "modified": st.column_config.DatetimeColumn("Modified", format="DD MMM YYYY HH:mm")})

section("Unit profile per source file", "Chosen from the per-file mass balance ΔPC ÷ ∫DB·dt")
st.dataframe(b.profiles, hide_index=True, use_container_width=True)

c1, c2 = st.columns(2, gap="medium")
with c1:
    with card("Cache", "aggregates are cached per filter combination"):
        st.markdown('<div class="note">Clear the cache after replacing files in data/processed outside the app.</div>',
                    unsafe_allow_html=True)
        if st.button("Clear cached data", icon=":material/cached:"):
            st.cache_data.clear()
            st.cache_resource.clear()
            st.success("Cache cleared. Data will be reloaded on the next interaction.")
with c2:
    with card("Processing pipeline", "rebuilds data/processed from the raw exports in data/raw"):
        st.markdown('<div class="note">Raw files are only read, never modified. A run takes about '
                    f'{fmt(meta.get("seconds", 10), 0)} s.</div>', unsafe_allow_html=True)
        if st.button("Re-run pipeline", icon=":material/refresh:"):
            with st.spinner("Processing raw exports..."):
                pipeline.run()
            st.cache_data.clear()
            st.cache_resource.clear()
            st.success("Pipeline completed. Refresh any page to load the new outputs.")

section("Environment")
st.markdown(f'<div class="note">Python {platform.python_version()} · Streamlit {st.__version__} · pandas {pd.__version__} · '
            f'raw data folder <code>data/raw</code> · processed folder <code>data/processed</code></div>', unsafe_allow_html=True)
