
import streamlit as st
import pandas as pd
import plotly.express as px
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

# ==========================================
# 1. KONFIGURASI DASHBOARD
# ==========================================

st.set_page_config(
    page_title="Earthquake Monitoring",
    page_icon="🌍",
    layout="wide"
)

st.title("🌍 Global Earthquake Monitoring Dashboard")
st.caption(
    "Pipeline: USGS API → PySpark (Google Colab) "
    "→ Supabase PostgreSQL → Streamlit Cloud"
)

# ==========================================
# 2. KONEKSI KE SUPABASE
# ==========================================

@st.cache_resource
def get_engine():
    cfg = st.secrets["database"]

    url = URL.create(
        drivername="postgresql+psycopg2",
        username=cfg["user"],
        password=cfg["password"],
        host=cfg["host"],
        port=int(cfg["port"]),
        database=cfg["dbname"],
        query={"sslmode": "require"},
    )

    return create_engine(url, pool_pre_ping=True)


# ==========================================
# 3. MEMBACA DATA DARI SUPABASE
# ==========================================

@st.cache_data(ttl=60)
def load_data():
    engine = get_engine()

    with engine.connect() as conn:
        df_clean = pd.read_sql(
            text("""
                SELECT *
                FROM public.earthquakes_clean
                ORDER BY event_time DESC
            """),
            conn
        )

        df_summary = pd.read_sql(
            text("""
                SELECT *
                FROM public.earthquakes_summary
                ORDER BY total_events DESC
            """),
            conn
        )

        df_depth = pd.read_sql(
            text("""
                SELECT *
                FROM public.earthquakes_depth_summary
                ORDER BY total_events DESC
            """),
            conn
        )

    return df_clean, df_summary, df_depth


# ==========================================
# 4. REFRESH DATA
# ==========================================

if st.button("🔄 Refresh Data from Supabase"):
    st.cache_data.clear()

df_clean, df_summary, df_depth = load_data()

if df_clean.empty:
    st.warning("Belum ada data gempa di database Supabase.")
    st.stop()

# ==========================================
# 5. FILTER DATA
# ==========================================

st.sidebar.header("Filter Data")

min_mag = st.sidebar.slider(
    "Minimum Magnitude",
    0.0, 8.0, 2.0, 0.5
)

categories = sorted(
    df_clean["magnitude_category"].dropna().unique().tolist()
)

selected_categories = st.sidebar.multiselect(
    "Magnitude Category",
    options=categories,
    default=categories
)

search_place = st.sidebar.text_input(
    "Search Location (e.g., Alaska, Japan)"
)

filtered = df_clean[
    (df_clean["magnitude"] >= min_mag) &
    (df_clean["magnitude_category"].isin(selected_categories))
].copy()

if search_place:
    filtered = filtered[
        filtered["place"].str.contains(
            search_place,
            case=False,
            na=False
        )
    ]

# ==========================================
# 6. KPI METRICS
# ==========================================

st.subheader("Earthquake Statistics")

c1, c2, c3, c4 = st.columns(4)

c1.metric("Total Events", len(filtered))

c2.metric(
    "Average Magnitude",
    f"{filtered['magnitude'].mean():.2f}"
    if len(filtered) else "0.00"
)

c3.metric(
    "Max Magnitude",
    f"{filtered['magnitude'].max():.2f}"
    if len(filtered) else "0.00"
)

c4.metric(
    "Tsunami Alerts",
    int(filtered["tsunami"].fillna(0).sum())
    if len(filtered) else 0
)

# ==========================================
# 7. GRAFIK KATEGORI MAGNITUDO
# ==========================================

st.subheader("Events by Magnitude Category")

fig_bar = px.bar(
    df_summary,
    x="magnitude_category",
    y="total_events",
    color="magnitude_category",
    text="total_events",
    title="Earthquake Events by Magnitude"
)

st.plotly_chart(fig_bar, use_container_width=True)

# ==========================================
# 8. GRAFIK DISTRIBUSI KEDALAMAN
# ==========================================

st.subheader("Earthquake Depth Distribution")

depth_filtered = filtered.dropna(
    subset=["depth_category"]
)

depth_counts = (
    depth_filtered
    .groupby("depth_category")
    .size()
    .reset_index(name="total_events")
)

depth_order = ["Shallow", "Intermediate", "Deep"]

fig_depth = px.bar(
    depth_counts,
    x="depth_category",
    y="total_events",
    color="depth_category",
    text="total_events",
    category_orders={"depth_category": depth_order},
    title="Earthquake Distribution by Depth Category",
    labels={
        "depth_category": "Depth Category",
        "total_events": "Total Events"
    }
)

st.plotly_chart(fig_depth, use_container_width=True)

# ==========================================
# 9. RINGKASAN KEDALAMAN
# ==========================================

st.subheader("Depth Category Summary")

st.dataframe(
    df_depth,
    use_container_width=True
)

# ==========================================
# 10. PETA EPICENTER GEMPA
# ==========================================

st.subheader("Earthquake Epicenter Map")

if len(filtered) > 0:
    st.map(
        filtered.rename(
            columns={
                "latitude": "lat",
                "longitude": "lon"
            }
        )
    )
else:
    st.info("Tidak ada data sesuai filter yang dipilih.")

# ==========================================
# 11. TABEL DATA GEMPA
# ==========================================

st.subheader("Cleaned Earthquake Records")

st.dataframe(
    filtered,
    use_container_width=True
)

st.caption(
    "Data source: USGS Earthquake API | "
    "Database: Supabase PostgreSQL"
)
