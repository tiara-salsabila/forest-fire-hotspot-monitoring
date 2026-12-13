
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

# ============================================================
# 1. PAGE CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="Pemantauan Hotspot Indonesia",
    page_icon="🌲",
    layout="wide",
    initial_sidebar_state="expanded",
)

# app.py pada screenshot berada di folder dashboard/, sedangkan data/ berada
# satu tingkat di atasnya. Deteksi root proyek secara otomatis.
APP_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = APP_DIR.parent if APP_DIR.name.lower() == "dashboard" else APP_DIR
ROOT = PROJECT_ROOT

# Prioritaskan folder data proyek, lalu fallback ke folder aplikasi.
SEARCH_DIRS = [
    PROJECT_ROOT / "data" / "processed",
    PROJECT_ROOT / "data" / "raw",
    PROJECT_ROOT / "processed",
    PROJECT_ROOT / "raw",
    APP_DIR / "data" / "processed",
    APP_DIR / "data" / "raw",
    APP_DIR
]

FILES = {
    "hotspot": "hotspot_bersih.csv",
    "forest_hotspot": "hotspot_dalam_hutan.csv"
}
MONTH_NAMES_ID = [
    "Januari",
    "Februari",
    "Maret",
    "April",
    "Mei",
    "Juni",
    "Juli",
    "Agustus",
    "September",
    "Oktober",
    "November",
    "Desember",
]


def locate_file(filename):
    # Pencarian langsung pada lokasi yang paling umum.
    for folder in SEARCH_DIRS:
        path = folder / filename
        if path.is_file():
            return path

    # Fallback: cari pada subfolder proyek (misalnya jika folder data
    # memiliki satu tingkat folder tambahan).
    for base in (PROJECT_ROOT, APP_DIR):
        if base.exists():
            matches = list(base.rglob(filename))
            if matches:
                return matches[0]

    raise FileNotFoundError(
        f"File {filename} tidak ditemukan. Lokasi app.py: {APP_DIR}. "
        f"Folder data yang diharapkan: {PROJECT_ROOT / 'data' / 'processed'}"
    )


st.html("""
<style>
.st-key-dashboard_hero {
    background: linear-gradient(118deg, #10241c 0%, #17382b 56%, #1b2e38 100%);
    border: 1px solid #2d4b3d;
    border-radius: 20px;
    padding: 1.35rem 1.6rem 1rem;
    margin-bottom: 1.15rem;
    box-shadow: 0 16px 36px rgba(0, 0, 0, 0.18);
}

.st-key-dashboard_hero h1 {
    color: #f3f8f4;
    letter-spacing: -0.035em;
    margin-bottom: 0.35rem;
}

.st-key-dashboard_hero p {
    color: #d7e5dc !important;
    opacity: 1 !important;
}

.st-key-kpi_total,
.st-key-kpi_forest,
.st-key-kpi_confidence,
.st-key-kpi_frp {
    border: 1px solid #2a4036;
    border-radius: 16px;
    padding: 0.9rem 1rem 0.7rem;
    min-height: 112px;
    box-shadow: 0 10px 24px rgba(0, 0, 0, 0.12);
}

.st-key-kpi_total {
    background: linear-gradient(145deg, #142a21 0%, #102019 100%);
    border-top: 2px solid #55c99a;
}

.st-key-kpi_forest {
    background: linear-gradient(145deg, #172b2a 0%, #11201e 100%);
    border-top: 2px solid #65b6cb;
}

.st-key-kpi_confidence {
    background: linear-gradient(145deg, #30291d 0%, #201c17 100%);
    border-top: 2px solid #e5aa54;
}

.st-key-kpi_frp {
    background: linear-gradient(145deg, #2d211f 0%, #211918 100%);
    border-top: 2px solid #e17d70;
}

.st-key-monthly_chart,
.st-key-confidence_chart,
.st-key-hotspot_map,
.st-key-daily_chart,
.st-key-density_map,
.st-key-forest_monthly {
    background: linear-gradient(145deg, #14211c 0%, #101a16 100%);
    border: 1px solid #293d34;
    border-radius: 18px;
    padding: 1rem 1rem 0.35rem;
    box-shadow: 0 12px 30px rgba(0, 0, 0, 0.14);
}

.st-key-monthly_chart h3,
.st-key-confidence_chart h3,
.st-key-hotspot_map h3,
.st-key-daily_chart h3,
.st-key-density_map h3,
.st-key-forest_monthly h3 {
    color: #eff6f0;
    letter-spacing: -0.015em;
}
</style>
""")


@st.cache_data(show_spinner=False)
def load_dashboard_data_v2():
    hotspot = pd.read_csv(locate_file(FILES["hotspot"]))
    forest_hotspot = pd.read_csv(locate_file(FILES["forest_hotspot"]))
    if "hotspot_id" in forest_hotspot.columns:
        forest_hotspot = forest_hotspot.drop_duplicates(subset="hotspot_id")

    hotspot["tanggal"] = pd.to_datetime(hotspot["acq_date"], errors="coerce")
    hotspot["bulan"] = hotspot["tanggal"].dt.strftime("%Y-%m")
    hotspot["frp"] = pd.to_numeric(hotspot["frp"], errors="coerce")
    forest_hotspot["tanggal"] = pd.to_datetime(
        forest_hotspot["acq_date"], errors="coerce"
    )
    forest_hotspot["bulan"] = forest_hotspot["tanggal"].dt.strftime("%Y-%m")
    return hotspot, forest_hotspot


hotspot, forest_hotspot = load_dashboard_data_v2()

with st.sidebar:
    st.markdown("### Sesuaikan tampilan")
    available_months = sorted(hotspot["bulan"].dropna().unique())
    month_labels = {
        month: f"{MONTH_NAMES_ID[int(month[5:7]) - 1]} {month[:4]}"
        for month in available_months
    }
    selected_month_label = st.selectbox(
        "Periode kejadian",
        ["Semua periode"] + [month_labels[month] for month in available_months],
    )
    selected_month = next(
        (
            month
            for month, label in month_labels.items()
            if label == selected_month_label
        ),
        None,
    )
    confidence_options = sorted(
        hotspot["confidence_kategori"].dropna().astype(str).unique(),
        key=str.lower,
    )
    selected_confidence = st.multiselect(
        "Kategori keyakinan deteksi",
        confidence_options,
        default=confidence_options,
    )
    st.markdown("---")
    st.caption("Cakupan: seluruh Indonesia · VIIRS SNPP · 2025")

filtered = hotspot.copy()
forest_filtered = forest_hotspot.copy()
if selected_month is not None:
    filtered = filtered[filtered["bulan"] == selected_month]
    forest_filtered = forest_filtered[forest_filtered["bulan"] == selected_month]
filtered = filtered[
    filtered["confidence_kategori"].astype(str).isin(selected_confidence)
]
forest_filtered = forest_filtered[
    forest_filtered["confidence_kategori"].astype(str).isin(selected_confidence)
]

with st.container(key="dashboard_hero"):
    st.title("Pemantauan Hotspot Indonesia")
    st.caption(
        "Peta sebaran dan tren anomali termal satelit di seluruh Indonesia"
    )
    st.caption(
        "Data tahun 2025 · Bukan pemantauan langsung. Hotspot bukan konfirmasi kebakaran."
    )

with st.expander("Sumber data, metode, dan batasan"):
    source_col, layer_col = st.columns(2)
    with source_col:
        st.markdown("**Titik hotspot satelit — NASA FIRMS / VIIRS SNPP**")
        st.markdown(
            "[NASA Fire Information for Resource Management System (FIRMS)]"
            "(https://firms.modaps.eosdis.nasa.gov/)"
        )
        st.caption(
            "Berkas yang dianalisis: `data/raw/viirs-snpp_2025_Indonesia.csv` · "
            "periode 2025. URL unduhan dan tanggal akses tidak tercatat "
            "di metadata berkas."
        )
    with layer_col:
        st.markdown("**Batas kawasan hutan — GeoJSON proyek**")
        st.markdown(
            "[Geoportal Indonesia](https://tanahair.indonesia.go.id/)"
        )
        st.caption(
            "Berkas: `data/raw/kawasan_hutan.geojson` · metadata layer "
            "`PNTPNKWSNHUTAN_AR_50K`. Instansi penerbit dan tanggal unduh tidak "
            "tercantum; asal-usul layer belum terverifikasi dan perlu dipastikan "
            "sebelum dipakai untuk keputusan atau publikasi resmi."
        )
    st.caption(
        "Analisis menggunakan CRS EPSG:4326, spatial join titik ke polygon, dan "
        "agregasi waktu sesuai filter. Tingkat keyakinan menunjukkan kategori "
        "deteksi, bukan tingkat kerusakan atau luas terbakar."
    )
    st.caption(
        "Peta kepadatan menggunakan basemap CARTO Dark Matter dan memerlukan "
        "koneksi internet. Dashboard ini bukan layanan peringatan darurat."
    )

total_hotspot = len(filtered)
forest_hotspot_count = len(forest_filtered)
high_confidence = int(
    filtered["confidence_kategori"].astype(str).str.lower().eq("tinggi").sum()
)
mean_frp = filtered["frp"].mean()

kpi_items = [
    ("kpi_total", "Total hotspot", f"{total_hotspot:,}", "Observasi terfilter"),
    ("kpi_forest", "Hotspot di kawasan hutan", f"{forest_hotspot_count:,}", "Titik di dalam layer kawasan hutan"),
    ("kpi_confidence", "Keyakinan tinggi", f"{high_confidence:,}", "Kategori keyakinan deteksi satelit"),
    (
        "kpi_frp",
        "Rata-rata daya pancar",
        f"{mean_frp:.2f} MW" if pd.notna(mean_frp) else "—",
        "Fire Radiative Power (FRP)",
    ),
]

kpi_cols = st.columns(4)
for col, (key, label, value, detail) in zip(kpi_cols, kpi_items):
    with col:
        with st.container(key=key):
            st.metric(label, value, help=detail)

st.divider()

chart_layout = dict(
    template="plotly_dark",
    paper_bgcolor="#111D19",
    plot_bgcolor="#111D19",
    font=dict(family="Arial, sans-serif", color="#E6F0E9", size=13),
    margin=dict(l=48, r=24, t=24, b=48),
    hoverlabel=dict(bgcolor="#1D2D25", bordercolor="#476355", font_color="#F3F8F4"),
)

left, right = st.columns([1.15, 1])

with left:
    with st.container(key="monthly_chart"):
        st.subheader("Jumlah hotspot per bulan")
        plot_monthly = (
            filtered.groupby("bulan", as_index=False)
            .size()
            .rename(columns={"size": "jumlah_hotspot"})
        )
        plot_monthly["bulan_label"] = plot_monthly["bulan"].map(month_labels)
        if plot_monthly.empty:
            st.info("Tidak ada hotspot untuk kombinasi filter ini.")
        else:
            fig_monthly = px.bar(
                plot_monthly,
                x="bulan_label",
                y="jumlah_hotspot",
                labels={"bulan_label": "Bulan", "jumlah_hotspot": "Jumlah hotspot"},
                color_discrete_sequence=["#55C99A"],
            )
            fig_monthly.update_layout(
                **chart_layout,
                height=330,
                xaxis=dict(showgrid=False, tickangle=-35),
                yaxis=dict(gridcolor="#2A3D35"),
            )
            st.plotly_chart(
                fig_monthly,
                width="stretch",
                alt="Jumlah hotspot per bulan sesuai filter yang dipilih.",
                key="chart_monthly",
            )

with right:
    with st.container(key="confidence_chart"):
        st.subheader("Kategori keyakinan deteksi")
        confidence_counts = (
            filtered["confidence_kategori"]
            .fillna("Tidak diketahui")
            .astype(str)
            .value_counts()
            .reset_index()
        )
        confidence_counts.columns = ["confidence", "jumlah"]
        if confidence_counts.empty:
            st.info("Tidak ada hotspot untuk kombinasi filter ini.")
        else:
            fig_confidence = px.pie(
                confidence_counts,
                names="confidence",
                values="jumlah",
                hole=0.68,
                color="confidence",
                color_discrete_map={
                    "Tinggi": "#E17D70",
                    "Nominal": "#E5AA54",
                    "Rendah": "#65B6CB",
                    "Tidak diketahui": "#A9BBB1",
                },
                labels={
                    "confidence": "Kategori keyakinan",
                    "jumlah": "Jumlah hotspot",
                },
            )
            fig_confidence.update_layout(
                **chart_layout,
                height=330,
                showlegend=True,
                legend=dict(orientation="h", y=-0.12),
            )
            fig_confidence.update_traces(
                textposition="inside",
                textinfo="percent",
                textfont=dict(color="#FFFFFF", size=13),
            )
            st.plotly_chart(
                fig_confidence,
                width="stretch",
                alt="Proporsi hotspot menurut kategori keyakinan deteksi.",
                key="chart_confidence",
            )

st.divider()

map_col, detail_col = st.columns([1.7, 1])

with map_col:
    with st.container(key="hotspot_map"):
        st.subheader("Sebaran anomali termal di Indonesia")
        map_data = filtered[["latitude", "longitude", "frp", "confidence_kategori"]].dropna(
            subset=["latitude", "longitude"]
        )
        if len(map_data) > 5000:
            map_data = map_data.sample(n=5000, random_state=42)
        if map_data.empty:
            st.info("Tidak ada titik hotspot untuk kombinasi filter ini.")
        else:
            fig_map = px.scatter_geo(
                map_data,
                lat="latitude",
                lon="longitude",
                size="frp",
                color="confidence_kategori",
                color_discrete_map={
                    "Tinggi": "#E17D70",
                    "Nominal": "#E5AA54",
                    "Rendah": "#65B6CB",
                },
                projection="natural earth",
                hover_name="confidence_kategori",
                hover_data={
                    "latitude": ":.3f",
                    "longitude": ":.3f",
                    "frp": ":.2f",
                    "confidence_kategori": False,
                },
                labels={
                    "latitude": "Lintang",
                    "longitude": "Bujur",
                    "frp": "Daya pancar (MW)",
                    "confidence_kategori": "Kategori keyakinan",
                },
            )
            fig_map.update_geos(
                bgcolor="#111D19",
                landcolor="#1D3027",
                oceancolor="#101A16",
                showland=True,
                showocean=True,
                showcountries=True,
                countrycolor="#3B5549",
                coastlinecolor="#3B5549",
                lonaxis=dict(range=[94, 142]),
                lataxis=dict(range=[-12, 7]),
            )
            fig_map.update_layout(
                **chart_layout,
                height=440,
                legend=dict(orientation="h", y=-0.12),
            )
            st.plotly_chart(
                fig_map,
                width="stretch",
                alt="Peta lokasi anomali termal satelit di seluruh Indonesia.",
                key="chart_hotspot_map",
            )

with detail_col:
    with st.container(key="daily_chart"):
        st.subheader("Jumlah hotspot per hari")
        plot_daily = (
            filtered.dropna(subset=["tanggal"])
            .assign(tanggal=lambda frame: frame["tanggal"].dt.floor("D"))
            .groupby("tanggal", as_index=False)
            .size()
            .rename(columns={"size": "jumlah_hotspot"})
        )
        if plot_daily.empty:
            st.info("Tidak ada data tren untuk kombinasi filter ini.")
        else:
            fig_daily = px.area(
                plot_daily,
                x="tanggal",
                y="jumlah_hotspot",
                labels={"tanggal": "Tanggal", "jumlah_hotspot": "Jumlah hotspot"},
                color_discrete_sequence=["#65B6CB"],
            )
            fig_daily.update_layout(
                **chart_layout,
                height=440,
                xaxis=dict(
                    showgrid=False,
                    tickangle=-35,
                    tickformat="%d/%m/%Y",
                ),
                yaxis=dict(gridcolor="#2A3D35"),
            )
            fig_daily.update_traces(
                fill="tozeroy",
                line_width=2,
                hovertemplate=(
                    "%{x|%d/%m/%Y}<br>Jumlah hotspot: %{y}<extra></extra>"
                ),
            )
            st.plotly_chart(
                fig_daily,
                width="stretch",
                alt="Jumlah hotspot per hari sesuai filter yang dipilih.",
                key="chart_daily",
            )

st.divider()

density_col, choropleth_col = st.columns(2)

with density_col:
    with st.container(key="density_map"):
        st.subheader("Kepadatan anomali termal")
        density_data = map_data.head(5000)
        if density_data.empty:
            st.info("Tidak ada titik untuk membuat peta kepadatan.")
        else:
            fig_density = px.density_map(
                density_data,
                lat="latitude",
                lon="longitude",
                z="frp",
                radius=10,
                zoom=3,
                center={"lat": -2.5, "lon": 118},
                map_style="carto-darkmatter",
                color_continuous_scale=["#F0C76A", "#E88745", "#C64D3E"],
            )
            fig_density.update_layout(
                paper_bgcolor="#111D19",
                font=dict(family="Arial, sans-serif", color="#E6F0E9", size=13),
                margin=dict(l=10, r=10, t=16, b=10),
                height=390,
                coloraxis_colorbar=dict(title="Daya pancar (MW)"),
            )
            st.plotly_chart(
                fig_density,
                width="stretch",
                alt="Peta kepadatan anomali termal berdasarkan energi pancar.",
                key="chart_density",
            )

with choropleth_col:
    with st.container(key="forest_monthly"):
        st.subheader("Anomali termal di kawasan hutan")
        forest_counts = (
            forest_filtered["bulan"].value_counts().sort_index().reset_index()
        )
        forest_counts.columns = ["bulan", "jumlah_hotspot"]
        forest_counts["bulan_label"] = forest_counts["bulan"].map(month_labels)
        if forest_counts.empty:
            st.info("Tidak ada hotspot kawasan hutan untuk filter ini.")
        else:
            fig_forest = px.bar(
                forest_counts,
                x="bulan_label",
                y="jumlah_hotspot",
                color_discrete_sequence=["#E5AA54"],
                labels={"bulan_label": "Bulan", "jumlah_hotspot": "Jumlah hotspot"},
            )
            fig_forest.update_layout(
                **chart_layout,
                height=390,
                xaxis=dict(showgrid=False, tickangle=-35),
                yaxis=dict(gridcolor="#2A3D35"),
            )
            st.plotly_chart(
                fig_forest,
                width="stretch",
                alt="Jumlah anomali termal dalam kawasan hutan per bulan.",
                key="chart_forest",
            )

st.caption(
    "Sumber titik: NASA FIRMS / VIIRS SNPP · "
    "Layer kawasan hutan: GeoJSON proyek, atribusi belum terverifikasi · "
    "Periode data: 2025, bukan data waktu nyata."
)