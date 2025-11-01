
import os
import io
import pandas as pd
import numpy as np
import streamlit as st
import plotly.express as px

st.set_page_config(page_title="Indonesia Tourism — Interactive Explorer", page_icon="", layout="wide")

# ======= THEME TOGGLE =======
with st.sidebar:
    st.title("Tourism Explorer")
    theme = st.radio("Theme", ["Light", "Dark"], index=0)
    st.caption("Toggle theme for the charts")

# Plotly template by theme
PLOTLY_TEMPLATE = "plotly_white" if theme == "Light" else "plotly_dark"

def style_fig(fig):
    return fig.update_layout(
        template=PLOTLY_TEMPLATE,
        margin=dict(l=20, r=20, t=50, b=20),
        legend_title_text="",
        hoverlabel=dict(namelength=-1)
    )

# ======= DATA LOADING =======
@st.cache_data
def load_data(file):
    df = pd.read_csv(file)
    # drop empty unnamed columns commonly present
    df = df.loc[:, ~df.columns.str.contains("^Unnamed")]
    # standardize column names we will use
    rename_map = {
        "place_id": "Place_Id",
        "place_name": "Place_Name",
        "category": "Category",
        "city": "City",
        "price": "Price",
        "rating": "Rating",
        "time_minutes": "Time_Minutes",
        "lat": "Lat",
        "long": "Long",
        "longitude": "Long",
        "latitude": "Lat",
        "coordinate": "Coordinate",
        "description": "Description",
    }
    df = df.rename(columns={k:v for k,v in rename_map.items() if k in df.columns})
    # ensure minimal required columns exist
    required = ["Place_Id", "Place_Name", "Category", "City", "Price", "Rating", "Time_Minutes", "Lat", "Long"]
    for col in required:
        if col not in df.columns:
            df[col] = np.nan
    # coerce dtypes
    num_cols = ["Price", "Rating", "Time_Minutes", "Lat", "Long"]
    for c in num_cols:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    # basic cleaning
    df["Category"] = df["Category"].astype(str).str.strip()
    df["City"] = df["City"].astype(str).str.strip()
    df["Place_Name"] = df["Place_Name"].astype(str).str.strip()
    # drop rows without coordinates
    df = df.dropna(subset=["Lat", "Long"])
    return df

st.sidebar.subheader(" Data Source")
default_path = "tourism_with_id.csv"
uploaded = st.sidebar.file_uploader("Upload CSV (optional)", type=["csv"], help="If empty, the app will try to load 'tourism_with_id.csv' in the app folder.")
data_path = uploaded if uploaded is not None else (default_path if os.path.exists(default_path) else None)

if data_path is None:
    st.warning("Please upload a CSV file or place **tourism_with_id.csv** in the app folder.")
    st.stop()

df = load_data(data_path)

# ======= SIDEBAR FILTERS =======
st.sidebar.subheader(" Filters")
city_options = ["All"] + sorted(df["City"].dropna().unique().tolist())
cat_options  = ["All"] + sorted(df["Category"].dropna().unique().tolist())

sel_cities = st.sidebar.multiselect("City", options=city_options, default=["All"])
sel_cats   = st.sidebar.multiselect("Category", options=cat_options, default=["All"])

min_rating, max_rating = float(np.nanmin(df["Rating"])), float(np.nanmax(df["Rating"]))
rating_range = st.sidebar.slider("Rating range", min_value=0.0, max_value=5.0, value=(max(0.0, round(min_rating,1)), min(5.0, round(max_rating,1))), step=0.1)

# apply filters
dff = df.copy()
if sel_cities and "All" not in sel_cities:
    dff = dff[dff["City"].isin(sel_cities)]
if sel_cats and "All" not in sel_cats:
    dff = dff[dff["Category"].isin(sel_cats)]
dff = dff[(dff["Rating"] >= rating_range[0]) & (dff["Rating"] <= rating_range[1])]

# ======= HEADER =======
st.markdown(f"""
# Indonesia Tourism — Interactive Explorer
Explore attractions by **city**, **category**, **price**, and **rating**. Use the filters in the sidebar.
""")

# ======= KPI CARDS =======
total_places = int(dff["Place_Id"].nunique())
avg_rating   = float(np.nanmean(dff["Rating"])) if len(dff) else np.nan
median_price = float(np.nanmedian(dff["Price"])) if len(dff) else np.nan
col1, col2, col3 = st.columns(3)
col1.metric("Total Places", f"{total_places:,}")
col2.metric("Avg. Rating", f"{avg_rating:.2f}" if not np.isnan(avg_rating) else "—")
col3.metric("Median Price", f"{int(median_price):,}" if not np.isnan(median_price) else "—")

# ======= LAYOUT: 2 ROWS =======

# --- ROW 1: Map + Bar ---
c1, c2 = st.columns([1.2, 1.0])

with c1:
    st.subheader("Map of Attractions")
    st.caption("Peta menunjukkan lokasi destinasi. Arahkan mouse untuk melihat nama, kategori, dan rating.")
    # Plotly scatter mapbox (no token needed for 'open-street-map')
    fig_map = px.scatter_mapbox(
        dff.dropna(subset=["Lat", "Long"]),
        lat="Lat", lon="Long",
        hover_name="Place_Name",
        hover_data={"City": True, "Category": True, "Rating": True, "Lat": False, "Long": False},
        color="Rating",
        color_continuous_scale="Turbo",
        size=np.clip((dff["Rating"] - dff["Rating"].min()).fillna(0) + 0.5, 0.5, 2.0),
        zoom=4, height=500
    )
    fig_map.update_layout(mapbox_style="open-street-map")
    style_fig(fig_map)
    st.plotly_chart(fig_map, use_container_width=True)

with c2:
    st.subheader("📊 Top Categories by Count")
    st.caption("Grafik batang menghitung jumlah destinasi per kategori (sesuai filter).")
    cat_counts = dff.groupby("Category", dropna=False)["Place_Id"].nunique().reset_index(name="Count").sort_values("Count", ascending=False).head(12)
    fig_bar = px.bar(cat_counts, x="Category", y="Count", text="Count")
    fig_bar.update_traces(textposition="outside")
    style_fig(fig_bar)
    st.plotly_chart(fig_bar, use_container_width=True)

# --- ROW 2: Histogram + Scatter ---
c3, c4 = st.columns([1.0, 1.0])

with c3:
    st.subheader("Price Distribution (Histogram)")
    st.caption("Distribusi harga tiket/biaya masuk destinasi. Gunakan filter di kiri untuk mempersempit rentang.")
    fig_hist = px.histogram(dff, x="Price", nbins=30)
    style_fig(fig_hist)
    st.plotly_chart(fig_hist, use_container_width=True)

with c4:
    st.subheader("Price vs Rating (Scatter)")
    st.caption("Diagram sebar untuk melihat hubungan antara harga dan rating, diwarnai berdasarkan kategori.")
    fig_scatter = px.scatter(
        dff,
        x="Price", y="Rating",
        color="Category",
        hover_name="Place_Name",
        hover_data={"City": True, "Time_Minutes": True},
        trendline="ols"
    )
    style_fig(fig_scatter)
    st.plotly_chart(fig_scatter, use_container_width=True)

# ======= INSIGHTS SECTION =======
st.markdown("##Insights")
st.write("""
- **Map** membantu menemukan kluster destinasi dengan rating tinggi di kota tertentu.
- **Top Categories** menunjukkan kategori yang paling banyak ditawarkan; ini memberi gambaran preferensi pasar/kurasi kota.
- **Price Distribution** memperlihatkan rentang harga dominan; ekor kanan mengindikasikan destinasi premium.
- **Price vs Rating** membantu menilai apakah harga berkorelasi dengan rating (lihat garis trendline).
""")

# ======= DATA TABLE =======
with st.expander("Lihat data (setelah filter)"):
    st.dataframe(
        dff[["Place_Id","Place_Name","Category","City","Price","Rating","Time_Minutes","Lat","Long"]]
        .sort_values(["City","Category","Place_Name"]),
        use_container_width=True,
        height=320
    )

# ======= FOOTER =======
st.caption("Built with Streamlit + Plotly. Drop your CSV as 'tourism_with_id.csv' in the app folder or upload it from the sidebar.")
