from pathlib import Path
import json

import geopandas as gpd
import numpy as np
import pandas as pd
import plotly.express as px


ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
OUTPUT_DIR = ROOT / "output"
REPORT_DIR = ROOT / "reports"

for directory in (PROCESSED_DIR, OUTPUT_DIR, REPORT_DIR):
    directory.mkdir(parents=True, exist_ok=True)


hotspot_raw = pd.read_csv(RAW_DIR / "viirs-snpp_2025_Indonesia.csv")
raw_forest_path = RAW_DIR / "kawasan_hutan.geojson"
if raw_forest_path.is_file():
    forest = gpd.read_file(raw_forest_path)
else:
    forest = gpd.read_file(PROCESSED_DIR / "kawasan_hutan_analisis.geojson")

for column in ("latitude", "longitude"):
    hotspot_raw[column] = pd.to_numeric(hotspot_raw[column], errors="coerce")

hotspot_raw = (
    hotspot_raw.dropna(subset=["latitude", "longitude"])
    .drop_duplicates()
)
hotspot_raw = hotspot_raw[
    hotspot_raw["latitude"].between(-90, 90)
    & hotspot_raw["longitude"].between(-180, 180)
]

hotspot_raw["acq_date"] = pd.to_datetime(hotspot_raw["acq_date"], errors="coerce")
hotspot_raw["tanggal"] = hotspot_raw["acq_date"].dt.strftime("%Y-%m-%d")
hotspot_raw["bulan"] = hotspot_raw["acq_date"].dt.strftime("%Y-%m")
hotspot_raw["frp"] = pd.to_numeric(hotspot_raw["frp"], errors="coerce")

confidence = hotspot_raw["confidence"].astype(str).str.strip().str.lower()
hotspot_raw["confidence_kategori"] = confidence.map(
    {"h": "Tinggi", "n": "Normal", "l": "Rendah"}
).fillna("Rendah")

if forest.crs is None:
    raise ValueError("CRS kawasan hutan tidak ditemukan")

hotspot_gdf = gpd.GeoDataFrame(
    hotspot_raw,
    geometry=gpd.points_from_xy(hotspot_raw["longitude"], hotspot_raw["latitude"]),
    crs="EPSG:4326",
)
forest = forest.to_crs(hotspot_gdf.crs)
forest.geometry = forest.geometry.make_valid()
if "objectid" not in forest.columns:
    raise ValueError("Kolom objectid tidak ditemukan pada layer kawasan hutan.")
forest["objectid"] = pd.to_numeric(
    forest["objectid"],
    errors="coerce",
).astype("Int64")

forest_columns = [
    column
    for column in ("objectid", "namobj", "kode_prov", "fungsitap")
    if column in forest.columns
]
forest_columns.append("geometry")

forest_hotspot_path = PROCESSED_DIR / "hotspot_dalam_hutan.csv"
forest_join = gpd.sjoin(
    hotspot_gdf,
    forest[forest_columns],
    how="left",
    predicate="within",
)
forest_points = forest_join[forest_join["index_right"].notna()].copy()
forest_points["hotspot_id"] = forest_points.index
forest_points = forest_points.drop(columns=["index_right"])

if "hotspot_id" not in forest_points.columns:
    forest_points["hotspot_id"] = forest_points.index
forest_points = (
    forest_points.sort_values(["hotspot_id", "objectid"])
    .drop_duplicates(subset="hotspot_id")
    .copy()
)
forest_points["objectid"] = pd.to_numeric(
    forest_points["objectid"], errors="coerce"
).astype("Int64")

hotspot_clean = hotspot_raw.copy()
hotspot_clean["hotspot_id"] = hotspot_clean.index

hotspot_clean["dalam_kawasan_hutan"] = hotspot_clean["hotspot_id"].isin(
    set(forest_points["hotspot_id"])
)

forest_metric = forest.to_crs("EPSG:3857")
hotspot_metric = hotspot_gdf.to_crs("EPSG:3857")
buffer_matches = forest_metric.sindex.query(
    hotspot_metric.geometry,
    predicate="dwithin",
    distance=1000,
)
buffer_hotspot_ids = set(hotspot_metric.index[buffer_matches[0]])
hotspot_clean["dalam_buffer_1km"] = hotspot_clean["hotspot_id"].isin(
    buffer_hotspot_ids
)

daily = (
    hotspot_clean.groupby("tanggal", as_index=False)
    .size()
    .rename(columns={"size": "jumlah_hotspot"})
)
monthly = (
    hotspot_clean.groupby("bulan", as_index=False)
    .size()
    .rename(columns={"size": "jumlah_hotspot"})
)

hotspot_clean.to_csv(PROCESSED_DIR / "hotspot_bersih.csv", index=False)
forest_points.drop(
    columns=[column for column in ("geometry", "index_right") if column in forest_points.columns]
).to_csv(PROCESSED_DIR / "hotspot_dalam_hutan.csv", index=False)
daily.to_csv(PROCESSED_DIR / "hotspot_harian.csv", index=False)
monthly.to_csv(PROCESSED_DIR / "hotspot_bulanan.csv", index=False)

forest_area_equal_area = forest.to_crs("ESRI:54009")
forest_area_equal_area.geometry = forest_area_equal_area.geometry.make_valid()
forest["luas_km2"] = forest_area_equal_area.geometry.area / 1_000_000
forest_area_km2 = float(
    forest_area_equal_area.geometry.union_all().area / 1_000_000
)

polygon_counts = (
    forest_points.groupby("objectid", dropna=False)
    .size()
    .rename("jumlah_hotspot")
    .reset_index()
)

choropleth = forest.drop(columns="geometry").copy()
choropleth = choropleth.merge(
    polygon_counts,
    on="objectid",
    how="left",
)
choropleth["jumlah_hotspot"] = choropleth["jumlah_hotspot"].fillna(0)
choropleth.to_csv(PROCESSED_DIR / "hasil_analisis.csv", index=False)

dashboard_areas = forest.merge(
    polygon_counts,
    on="objectid",
    how="left",
)
dashboard_areas["jumlah_hotspot"] = dashboard_areas["jumlah_hotspot"].fillna(0)
dashboard_areas["area_id"] = dashboard_areas["objectid"].astype("string")
dashboard_areas = dashboard_areas[
    [
        column
        for column in (
            "objectid",
            "area_id",
            "nkws",
            "namobj",
            "kode_prov",
            "luas_km2",
            "jumlah_hotspot",
            "geometry",
        )
        if column in dashboard_areas.columns
    ]
]
dashboard_areas = dashboard_areas.to_crs("EPSG:3857")
dashboard_areas.geometry = dashboard_areas.geometry.simplify(
    250,
    preserve_topology=True,
)
dashboard_areas = dashboard_areas.to_crs("EPSG:4326")
dashboard_areas.to_file(
    PROCESSED_DIR / "kawasan_hutan_dashboard.geojson",
    driver="GeoJSON",
    index=False,
)

total_hotspot = len(hotspot_clean)
forest_hotspot_count = len(forest_points)
high_confidence_count = int(
    (hotspot_clean["confidence_kategori"] == "Tinggi").sum()
)
buffer_count = int(hotspot_clean["dalam_buffer_1km"].sum())
kpi = pd.DataFrame(
    {
        "indikator": [
            "Total hotspot",
            "Kepadatan hotspot di kawasan hutan (hotspot/km2)",
            "Hotspot confidence tinggi",
            "Hotspot di dalam kawasan hutan",
            "Hotspot dalam jangkauan buffer 1 km",
            "Luas kawasan hutan (km2)",
        ],
        "nilai": [
            total_hotspot,
            forest_hotspot_count / forest_area_km2 if forest_area_km2 else 0,
            high_confidence_count,
            forest_hotspot_count,
            buffer_count,
            forest_area_km2,
        ],
    }
)
kpi.to_csv(PROCESSED_DIR / "ringkasan_kpi.csv", index=False)

center = {
    "lat": float(hotspot_gdf.geometry.y.mean()),
    "lon": float(hotspot_gdf.geometry.x.mean()),
}
map_style = "carto-positron"

map_hotspot = hotspot_clean
if len(map_hotspot) > 5000:
    map_hotspot = map_hotspot.sample(n=5000, random_state=42)

fig1 = px.scatter_map(
    map_hotspot,
    lat="latitude",
    lon="longitude",
    color="confidence_kategori",
    size="frp",
    size_max=12,
    hover_data=["acq_date", "frp", "confidence_kategori"],
    title="Distribusi Hotspot Indonesia",
    color_discrete_map={"Tinggi": "#d7301f", "Normal": "#fc8d59", "Rendah": "#fdae6b"},
    zoom=3,
    center=center,
    map_style=map_style,
)

fig2 = px.density_map(
    map_hotspot,
    lat="latitude",
    lon="longitude",
    z="frp",
    radius=12,
    title="Kepadatan Hotspot dan FRP",
    zoom=3,
    center=center,
    map_style=map_style,
)

geojson = json.loads(dashboard_areas.to_json())
fig3 = px.choropleth_map(
    dashboard_areas,
    geojson=geojson,
    locations="area_id",
    featureidkey="properties.area_id",
    color="jumlah_hotspot",
    hover_name="nkws",
    hover_data=["jumlah_hotspot", "luas_km2"],
    title="Choropleth Jumlah Hotspot Kawasan Hutan",
    color_continuous_scale="YlOrRd",
    zoom=3,
    center=center,
    map_style=map_style,
)

fig4 = px.bar(
    monthly,
    x="bulan",
    y="jumlah_hotspot",
    title="Jumlah Hotspot per Bulan",
    labels={"bulan": "Bulan", "jumlah_hotspot": "Jumlah hotspot"},
)

fig5 = px.line(
    daily,
    x="tanggal",
    y="jumlah_hotspot",
    markers=True,
    title="Tren Harian Hotspot",
    labels={"tanggal": "Tanggal", "jumlah_hotspot": "Jumlah hotspot"},
)

for number, figure in enumerate((fig1, fig2, fig3, fig4, fig5), 1):
    figure.update_layout(template="plotly_white")
    figure.write_html(
        OUTPUT_DIR / f"visualisasi_{number}.html",
        include_plotlyjs=True,
    )

REPORT_DIR.joinpath("laporan_ringkas.md").write_text(
    "\n".join(
        [
            "# Laporan Ringkas - Forest Fire Hotspot Monitoring",
            "",
            "## Data dan sumber",
            "- NASA FIRMS / VIIRS SNPP: hotspot satelit Indonesia tahun 2025.",
            "- Lapisan kawasan hutan: dataset GeoJSON lokal.",
            "- Data ini berupa anomali termal, bukan bukti kebakaran terkonfirmasi.",
            "",
            "## Metodologi",
            f"- Titik divalidasi dan dibangun sebagai GeoDataFrame ber-CRS EPSG:4326.",
            f"- Hasil cleaning: {total_hotspot:,} titik.",
            "- Spatial join `within` menghubungkan setiap titik dengan polygon kawasan hutan.",
            "- Buffer 1 km dibuat di sekitar polygon hutan pada CRS metrik EPSG:3857; titik di dalam atau dekat polygon dihitung satu kali.",
            "- Luas gabungan polygon dihitung pada proyeksi equal-area ESRI:54009.",
            "- Kepadatan dihitung sebagai hotspot di dalam hutan dibagi luas gabungan kawasan hutan.",
            "- Choropleth mengagregasi jumlah titik per `objectid` polygon, bukan per provinsi.",
            "",
            "## Hasil utama",
            f"- Total hotspot: {total_hotspot:,}.",
            f"- Hotspot dalam kawasan hutan: {forest_hotspot_count:,}.",
            f"- Hotspot confidence tinggi: {high_confidence_count:,}.",
            f"- Hotspot dalam buffer 1 km: {buffer_count:,}.",
            f"- Luas kawasan hutan: {forest_area_km2:,.2f} km2.",
            "",
            "## Insight",
            "1. Pola temporal perlu dibaca bersama jumlah titik pengamatan dan kondisi awan.",
            "2. Hotspot di dalam atau dekat kawasan hutan memerlukan verifikasi; bukan bukti kebakaran.",
            "3. Confidence tinggi merupakan indikator keyakinan deteksi, bukan ukuran kerusakan.",
            "4. Buffer 1 km adalah jarak lurus, bukan estimasi waktu atau luas dampak.",
            "5. Kepadatan perlu dipisahkan dari jumlah absolut saat membandingkan wilayah.",
            "",
            "## Potensi bias",
            "- Tidak tersedianya variabel penduduk atau denominator wilayah seragam dapat memengaruhi perbandingan.",
            "- Cakupan satelit, resolusi spasial, awan, dan hari malam dapat melewatkan atau mendeteksi anomali.",
            "",
            "## Rekomendasi",
            "Gabungkan hasil ini dengan rekaman BMKG, laporan lapangan, dan citra optik sebelum penetapan status kebakaran.",
        ]
    ),
    encoding="utf-8",
)

print(f"Processed {total_hotspot:,} hotspots")
print(f"Forest hotspots: {forest_hotspot_count:,}")
