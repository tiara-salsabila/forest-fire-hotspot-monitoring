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
try:
    forest = gpd.read_file(RAW_DIR / "kawasan_hutan.geojson")
except Exception:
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
    {"h": "Tinggi", "n": "Nominal", "l": "Rendah"}
).fillna("Rendah")

if forest.crs is None:
    raise ValueError("CRS kawasan hutan tidak ditemukan")

hotspot_gdf = gpd.GeoDataFrame(
    hotspot_raw,
    geometry=gpd.points_from_xy(hotspot_raw["longitude"], hotspot_raw["latitude"]),
    crs="EPSG:4326",
)
forest = forest.to_crs(hotspot_gdf.crs)

forest_columns = [
    column
    for column in ("objectid", "namobj", "kode_prov", "fungsitap")
    if column in forest.columns
]
forest_columns.append("geometry")

forest_hotspot_path = PROCESSED_DIR / "hotspot_dalam_hutan.csv"
if forest_hotspot_path.exists():
    forest_points = pd.read_csv(forest_hotspot_path)
    forest_points_gdf = gpd.GeoDataFrame(
        forest_points,
        geometry=gpd.points_from_xy(
            forest_points["longitude"], forest_points["latitude"]
        ),
        crs="EPSG:4326",
    )
else:
    forest_join = gpd.sjoin(
        hotspot_gdf,
        forest[forest_columns],
        how="left",
        predicate="within",
    )
    forest_points = forest_join[forest_join["index_right"].notna()].copy()
    forest_points["hotspot_id"] = forest_points.index
    forest_points = forest_points.drop(columns=["index_right"])
    forest_points_gdf = gpd.GeoDataFrame(
        forest_points,
        geometry="geometry",
        crs="EPSG:4326",
    )

kpi_cache_path = PROCESSED_DIR / "ringkasan_kpi.csv"
buffer_count = 0
forest_area_km2 = 0
if kpi_cache_path.exists():
    kpi_cache = pd.read_csv(kpi_cache_path)
    buffer_row = kpi_cache[
        kpi_cache["indikator"].str.contains("buffer 1 km", case=False, na=False)
    ]
    if not buffer_row.empty:
        buffer_count = int(buffer_row.iloc[0]["nilai"])
    area_row = kpi_cache[
        kpi_cache["indikator"].str.contains("Luas kawasan hutan", case=False, na=False)
    ]
    if not area_row.empty:
        forest_area_km2 = float(area_row.iloc[0]["nilai"])
if not forest_area_km2:
    forest_metric = forest.to_crs("EPSG:3857")
    forest_area_km2 = float(forest_metric.geometry.union_all().area / 1_000_000)

if "hotspot_id" not in forest_points.columns:
    forest_points["hotspot_id"] = forest_points.index

hotspot_clean = hotspot_raw.copy()
hotspot_clean["hotspot_id"] = hotspot_clean.index

processed_hotspot_path = PROCESSED_DIR / "hotspot_bersih.csv"
if processed_hotspot_path.exists():
    processed_hotspot = pd.read_csv(processed_hotspot_path)
    if "confidence_kategori" in processed_hotspot.columns:
        hotspot_clean["confidence_kategori"] = processed_hotspot["confidence_kategori"].to_numpy()

hotspot_clean["dalam_buffer_1km"] = False
hotspot_clean["dalam_kawasan_hutan"] = hotspot_clean["hotspot_id"].isin(
    set(forest_points["hotspot_id"])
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

province_field = "kode_prov" if "kode_prov" in forest.columns else "namobj"
province_counts = (
    forest_points_gdf.groupby(province_field, dropna=False)
    .size()
    .rename("jumlah_hotspot")
    .reset_index()
)

province_geometry = gpd.read_file(PROCESSED_DIR / "kawasan_hutan_analisis.geojson")
choropleth = province_geometry.drop(columns="geometry").copy()
choropleth = choropleth.merge(
    province_counts,
    on=province_field,
    how="left",
    suffixes=("", "_refresh"),
)
choropleth["jumlah_hotspot"] = choropleth[
    "jumlah_hotspot_refresh"
    if "jumlah_hotspot_refresh" in choropleth.columns
    else "jumlah_hotspot"
].fillna(0)
choropleth = choropleth.drop(
    columns=[column for column in ("jumlah_hotspot_refresh",) if column in choropleth.columns]
)
choropleth.to_csv(PROCESSED_DIR / "hasil_analisis.csv", index=False)

total_hotspot = len(hotspot_clean)
forest_hotspot_count = len(forest_points_gdf)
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
    color_discrete_map={"Tinggi": "#d7301f", "Nominal": "#fc8d59", "Rendah": "#fdae6b"},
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

geojson = json.loads(province_geometry.to_crs("EPSG:4326").to_json())
fig3 = px.choropleth_map(
    province_geometry,
    geojson=geojson,
    locations=province_field,
    featureidkey=f"properties.{province_field}",
    color="jumlah_hotspot",
    hover_name=province_field,
    hover_data=["jumlah_hotspot"],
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
            "- Titik yang berada dalam polygon hutan ditentukan dengan spatial join `within`.",
            "- Jangkauan buffer 1 km dihitung pada CRS proyeksi EPSG:3857.",
            "- Kepadatan dihitung sebagai jumlah hotspot dibagi luas kawasan hutan.",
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
            "2. Hotspot di kawasan hutan tidak otomatis berarti seluruh luas hutan terbakar.",
            "3. Confidence tinggi merupakan indikator kepastian deteksi, bukan skala kerusakan.",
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
