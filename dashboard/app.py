from datetime import date
from pathlib import Path
import json
import re

import geopandas as gpd
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

# ============================================================
# 1. KONFIGURASI HALAMAN & PATH PROYEK
# ============================================================

st.set_page_config(
    page_title="Pantau Titik Panas Indonesia",
    page_icon="ÃƒÂ°Ã…Â¸Ã…â€™Ã‚Â²",
    layout="wide",
    initial_sidebar_state="expanded",
)

APP_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = APP_DIR.parent if APP_DIR.name.lower() == "dashboard" else APP_DIR

SEARCH_DIRS = [
    PROJECT_ROOT / "data" / "processed",
    PROJECT_ROOT / "data" / "raw",
    PROJECT_ROOT / "processed",
    PROJECT_ROOT / "raw",
    APP_DIR / "data" / "processed",
    APP_DIR / "data" / "raw",
    APP_DIR,
]

FILES = {
    "hotspot": "hotspot_bersih.csv",
    "forest_hotspot": "hotspot_dalam_hutan.csv",
    "area_catalog": "hasil_analisis.csv",
    "kpi_summary": "ringkasan_kpi.csv",
    "forest_geojson": "kawasan_hutan.geojson",
    "hasil_analisis_geojson": "kawasan_hutan_analisis.geojson",
    "dashboard_geojson": "kawasan_hutan_dashboard.geojson",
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
MONTH_ABBR_ID = [
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "Mei",
    "Jun",
    "Jul",
    "Agu",
    "Sep",
    "Okt",
    "Nov",
    "Des",
]

CONFIDENCE_ORDER = ["Tinggi", "Normal", "Rendah", "Tidak diketahui"]
MAX_SCATTER_POINTS = 5000
CONFIDENCE_COLORS = {
    "Tinggi": "#D95536",
    "Normal": "#E9A43B",
    "Rendah": "#659879",
    "Tidak diketahui": "#89968D",
}
DENSITY_SCALE = [
    "#E7F2DF",
    "#C7E3B2",
    "#9DCE87",
    "#70B85F",
    "#B9CF52",
    "#E4C644",
    "#F0A63A",
    "#E87932",
    "#D64D32",
    "#9D342B",
]
FOREST_SCALE = [
    [0.0, "#D8E8D9"],
    [0.18, "#7CC08A"],
    [0.42, "#358E5B"],
    [0.65, "#E9B443"],
    [0.84, "#E36B31"],
    [1.0, "#9E261B"],
]

def locate_file(filename: str, required: bool = True):
    for folder in SEARCH_DIRS:
        path = folder / filename
        if path.is_file():
            return path

    for base in (PROJECT_ROOT, APP_DIR):
        if base.exists():
            matches = list(base.rglob(filename))
            if matches:
                return matches[0]

    if not required:
        return None

    raise FileNotFoundError(
        f"File {filename} tidak ditemukan. Lokasi app.py: {APP_DIR}. "
        f"Folder data yang diharapkan: {PROJECT_ROOT / 'data' / 'processed'}"
    )


def normalize_confidence(series: pd.Series) -> pd.Series:
    cleaned = series.fillna("Tidak diketahui").astype(str).str.strip()
    mapping = {
        "tinggi": "Tinggi",
        "high": "Tinggi",
        "nominal": "Normal",
        "normal": "Normal",
        "sedang": "Normal",
        "medium": "Normal",
        "rendah": "Rendah",
        "low": "Rendah",
        "tidak diketahui": "Tidak diketahui",
    }
    return cleaned.map(lambda val: mapping.get(val.lower(), val.title()))


PROVINCE_NAMES = {
    "11": "Aceh",
    "12": "Sumatera Utara",
    "13": "Sumatera Barat",
    "14": "Riau",
    "15": "Jambi",
    "16": "Sumatera Selatan",
    "17": "Bengkulu",
    "18": "Lampung",
    "19": "Kepulauan Bangka Belitung",
    "21": "Kepulauan Riau",
    "31": "DKI Jakarta",
    "32": "Jawa Barat",
    "33": "Jawa Tengah",
    "34": "DI Yogyakarta",
    "35": "Jawa Timur",
    "36": "Banten",
    "51": "Bali",
    "52": "Nusa Tenggara Barat",
    "53": "Nusa Tenggara Timur",
    "61": "Kalimantan Barat",
    "62": "Kalimantan Tengah",
    "63": "Kalimantan Selatan",
    "64": "Kalimantan Timur",
    "65": "Kalimantan Utara",
    "71": "Sulawesi Utara",
    "72": "Sulawesi Tengah",
    "73": "Sulawesi Selatan",
    "74": "Sulawesi Tenggara",
    "75": "Gorontalo",
    "76": "Sulawesi Barat",
    "81": "Maluku",
    "82": "Maluku Utara",
    "91": "Papua",
    "92": "Papua Barat",
}


def format_area_name(value: str) -> str:
    name = value.strip()
    prefixes = {
        "TWA ": "Taman Wisata Alam ",
        "TAHURA ": "Taman Hutan Raya ",
        "TN ": "Taman Nasional ",
        "TNL ": "Taman Nasional Laut ",
        "CA ": "Cagar Alam ",
        "SM ": "Suaka Margasatwa ",
        "HW ": "Hutan Wisata ",
    }
    for prefix, expanded in prefixes.items():
        if name.upper().startswith(prefix):
            name = f"{expanded}{name[len(prefix):]}"
            break
    expansions = {
        r"\bHPK\b": "Hutan Produksi Konversi",
        r"\bHPT\b": "Hutan Produksi Terbatas",
        r"\bHSA\b": "Hutan Suaka Alam",
        r"\bHL\b": "Hutan Lindung",
        r"\bHP\b": "Hutan Produksi",
        r"\bRTK\b": "Register Hutan",
        r"\bREG\b": "Register",
        r"\bDAS\b": "Daerah Aliran Sungai",
        r"\bS\b": "Sungai",
        r"\bP\b": "Pulau",
        r"\bDSK\b": "dan Sekitarnya",
    }
    for abbreviation, expanded in expansions.items():
        name = re.sub(abbreviation, expanded, name, flags=re.IGNORECASE)
    formatted = re.sub(r"\s+", " ", name).strip().title()
    return re.sub(
        r"\b(Ii|Iii|Iv|Vi|Vii|Viii)\b",
        lambda match: match.group(1).upper(),
        formatted,
    )


def format_id_int(value: int) -> str:
    return f"{int(value):,}".replace(",", ".")


def format_id_decimal(value: float, digits: int = 2) -> str:
    formatted = f"{value:,.{digits}f}"
    return formatted.replace(",", "X").replace(".", ",").replace("X", ".")


def format_id_date(value: date) -> str:
    return f"{value.day} {MONTH_NAMES_ID[value.month - 1]} {value.year}"


def filter_hotspots(
    data: pd.DataFrame,
    start_date: date,
    end_date: date,
    confidence_categories: list[str],
) -> pd.DataFrame:
    start = pd.Timestamp(start_date)
    end = pd.Timestamp(end_date) + pd.Timedelta(days=1)
    mask = (
        data["tanggal"].ge(start)
        & data["tanggal"].lt(end)
        & data["confidence_kategori"].isin(confidence_categories)
    )
    filtered = data.loc[mask].copy()
    if "hotspot_id" in filtered.columns:
        filtered = filtered.drop_duplicates(subset="hotspot_id", keep="first")
    return filtered


def count_unique_hotspots(data: pd.DataFrame) -> int:
    if "hotspot_id" in data.columns:
        return int(data["hotspot_id"].nunique())
    return len(data)


def group_hotspot_counts(data: pd.DataFrame, column: str) -> pd.Series:
    if "hotspot_id" in data.columns:
        return data.groupby(column)["hotspot_id"].nunique()
    return data.groupby(column).size()


# ============================================================
# 2. TEMA VISUAL HUTAN YANG TENANG
# ============================================================

st.html("""
<style>
html, body, [class*="css"] {
    font-family: Inter, "Segoe UI", Aptos, -apple-system, BlinkMacSystemFont, sans-serif;
}

.stApp {
    background: #F3F6F2;
    color: #20342A;
}

[data-testid="stMetricValue"] {
    font-family: "Segoe UI", Arial, sans-serif !important;
    font-variant-numeric: tabular-nums !important;
    font-size: 1.72rem !important;
    font-weight: 700 !important;
    color: #173C2D !important;
    letter-spacing: -0.025em;
}

[data-testid="stMetricLabel"] {
    color: #53665A !important;
    font-size: 0.82rem !important;
    font-weight: 600 !important;
    letter-spacing: 0.01em;
}

.st-key-hero_banner {
    background: #E8F0E9;
    border: 1px solid #D4E1D6;
    border-radius: 18px;
    padding: 1.2rem 1.45rem 1rem;
    margin-bottom: 1rem;
    box-shadow: 0 8px 22px rgba(36, 76, 52, 0.08);
}

.st-key-hero_banner h1 {
    color: #173C2D;
    font-size: 2rem;
    font-weight: 700;
    letter-spacing: -0.03em;
    margin: 0 0 0.3rem 0;
}

.hero-sub {
    color: #40594A;
    font-size: 0.98rem;
    line-height: 1.55;
    margin-bottom: 0.45rem;
}

.hero-disclaimer {
    color: #627568;
    font-size: 0.82rem;
    line-height: 1.45;
}

.st-key-kpi_hotspot,
.st-key-kpi_density,
.st-key-kpi_high_conf {
    background: #FFFFFF;
    border: 1px solid #DCE6DE;
    border-radius: 16px;
    padding: 1rem 1.15rem 0.9rem;
    box-shadow: 0 6px 18px rgba(38, 72, 50, 0.07);
    transition: border-color 0.18s ease;
    text-align: center;
}

.st-key-kpi_hotspot [data-testid="stMetric"],
.st-key-kpi_density [data-testid="stMetric"],
.st-key-kpi_high_conf [data-testid="stMetric"] {
    display: flex;
    flex-direction: column;
    align-items: center;
    text-align: center;
}

.st-key-kpi_hotspot [data-testid="stMetricLabel"],
.st-key-kpi_density [data-testid="stMetricLabel"],
.st-key-kpi_high_conf [data-testid="stMetricLabel"],
.st-key-kpi_hotspot [data-testid="stMetricValue"],
.st-key-kpi_density [data-testid="stMetricValue"],
.st-key-kpi_high_conf [data-testid="stMetricValue"],
.st-key-kpi_hotspot [data-testid="stCaptionContainer"],
.st-key-kpi_density [data-testid="stCaptionContainer"],
.st-key-kpi_high_conf [data-testid="stCaptionContainer"] {
    justify-content: center;
    text-align: center;
    width: 100%;
}

.st-key-kpi_hotspot:hover,
.st-key-kpi_density:hover,
.st-key-kpi_high_conf:hover {
    border-color: #9EB9A5;
}

.st-key-kpi_hotspot { border-top: 2px solid #D95536; }
.st-key-kpi_density { border-top: 2px solid #3F805C; }
.st-key-kpi_high_conf { border-top: 2px solid #E9A43B; }

.st-key-box_map_main,
.st-key-box_density,
.st-key-box_choropleth,
.st-key-box_monthly,
.st-key-box_confidence,
.st-key-box_insight {
    background: #FFFFFF;
    border: 1px solid #DCE6DE;
    border-radius: 18px;
    padding: 1rem 1.1rem 0.85rem;
    box-shadow: 0 6px 18px rgba(38, 72, 50, 0.06);
}

.st-key-box_insight {
    padding-bottom: 1.35rem;
}

.st-key-box_map_main h3,
.st-key-box_density h3,
.st-key-box_choropleth h3,
.st-key-box_monthly h3,
.st-key-box_confidence h3,
.st-key-box_insight h3 {
    color: #1C3829;
    font-size: 1.02rem;
    font-weight: 600;
    letter-spacing: -0.01em;
    margin-bottom: 0.15rem;
}

.insight-pill {
    background: #F0F5F0;
    border: 1px solid #DCE7DE;
    border-radius: 12px;
    padding: 1.4rem 1.3rem;
    color: #30493A;
    font-size: 0.87rem;
    line-height: 1.65;
    margin-bottom: 1rem;
}

.st-key-sidebar_brand {
    background: #174C39;
    border: 1px solid #2B654D;
    border-radius: 16px;
    padding: 0.95rem 1rem 0.95rem;
    margin-bottom: 0.8rem;
}

.sidebar-brand-mark {
    color: #C3D9C8;
    font-size: 0.67rem;
    font-weight: 700;
    letter-spacing: 0.13em;
}

.sidebar-brand-title {
    color: #FFFFFF;
    font-size: 1.02rem;
    font-weight: 650;
    margin-top: 0.22rem;
}

.sidebar-brand-sub {
    color: #D8E6DA;
    font-size: 0.76rem;
    line-height: 1.45;
    margin-top: 0.15rem;
}

@media (min-width: 768px) {
    section[data-testid="stSidebar"][aria-expanded="true"] {
        width: 21.5rem !important;
        min-width: 21.5rem !important;
        max-width: 21.5rem !important;
        flex: 0 0 21.5rem !important;
    }
}

section[data-testid="stSidebar"] [style*="col-resize"] {
    display: none !important;
    pointer-events: none !important;
}

/* Kurangi spacing pada multiselect tags */
[data-baseweb="tag"] {
    margin: 2px 4px 2px 0 !important;
    padding: 4px 8px !important;
}

/* Styling multiselect container - hilangkan space bawah */
[data-baseweb="select"] > div {
    min-height: 2.5rem !important;
    padding-bottom: 0 !important;
}

[data-baseweb="select"] [data-baseweb="input"] {
    padding-bottom: 0 !important;
    margin-bottom: 0 !important;
}

/* Kurangi space di container multiselect */
div[data-baseweb="select"] > div:first-child {
    padding: 6px 8px 2px 8px !important;
}

/* Hilangkan spacing extra setelah tags */
div[data-baseweb="select"] > div > div:first-child {
    margin-bottom: 0 !important;
    padding-bottom: 0 !important;
}

</style>

<script>
// Translasi UI ke Bahasa Indonesia
(function() {
    function translate() {
        document.querySelectorAll('span, button, div, label').forEach(el => {
            const text = el.textContent.trim();
            if (text === 'Select all') el.textContent = 'Pilih semua';
            if (text === 'Clear all') el.textContent = 'Hapus semua';
            
            // Untuk innerText juga
            if (el.innerText === 'Select all') el.innerText = 'Pilih semua';
            if (el.innerText === 'Clear all') el.innerText = 'Hapus semua';
        });
    }
    
    // Eksekusi berulang
    setInterval(translate, 100);
    
    // Observer untuk perubahan DOM
    new MutationObserver(translate).observe(document.body, {
        childList: true,
        subtree: true,
        characterData: true,
        attributes: false
    });
})();
</script>

""")


# ============================================================
# 3. MUAT & VALIDASI DATA (TABULAR + SPASIAL GEOPANDAS)
# ============================================================

def detect_area_name_col(gdf: pd.DataFrame) -> str | None:
    candidates = [
        "nama_wilayah",
        "nkws",
        "nama_area",
        "NAMOBJ",
        "nama_kawasan",
        "provinsi",
        "WADMPR",
        "kode_wilayah",
        "name",
    ]
    columns_by_name = {str(column).casefold(): column for column in gdf.columns}
    for col in candidates:
        matching_column = columns_by_name.get(col.casefold())
        if matching_column is None:
            continue
        values = gdf[matching_column].astype("string").str.strip()
        has_name = values.notna() & ~values.str.casefold().isin(
            ["", "-", "nan", "none", "<na>"]
        )
        if has_name.any():
            return matching_column
    non_geom = [c for c in gdf.columns if c != "geometry"]
    return non_geom[0] if non_geom else None


def compute_area_km2(gdf: gpd.GeoDataFrame) -> pd.Series:
    valid = gdf[gdf.geometry.notna() & ~gdf.geometry.is_empty].copy()
    if valid.empty:
        return pd.Series(dtype=float)
    if valid.crs is None:
        valid = valid.set_crs("EPSG:4326")
    # Proyeksi equal-area untuk menghitung luas lintas Indonesia secara konsisten
    equal_area = valid.to_crs("ESRI:54009")
    areas = equal_area.geometry.area / 1_000_000.0
    result = pd.Series(np.nan, index=gdf.index, dtype=float)
    result.loc[valid.index] = areas
    return result


def add_area_attributes(
    points: pd.DataFrame,
    areas: gpd.GeoDataFrame,
) -> pd.DataFrame:
    enriched = points.copy()
    enriched["area_id"] = pd.Series(pd.NA, index=enriched.index, dtype="string")
    enriched["nama_area"] = pd.Series(pd.NA, index=enriched.index, dtype="string")
    valid_points = enriched.dropna(subset=["latitude", "longitude"])
    if valid_points.empty:
        return enriched

    point_geometries = gpd.GeoDataFrame(
        geometry=gpd.points_from_xy(
            valid_points["longitude"],
            valid_points["latitude"],
        ),
        index=valid_points.index,
        crs="EPSG:4326",
    )
    joined = gpd.sjoin(
        point_geometries,
        areas[["area_id", "nama_area", "geometry"]],
        how="left",
        predicate="within",
    )
    joined = joined.loc[~joined.index.duplicated(keep="first")]
    enriched.loc[joined.index, "area_id"] = joined["area_id"].astype("string")
    enriched.loc[joined.index, "nama_area"] = joined["nama_area"].astype("string")
    return enriched


@st.cache_data(show_spinner=False)
def load_all_datasets():
    hotspot = pd.read_csv(locate_file(FILES["hotspot"], required=True))
    forest_hotspot = pd.read_csv(locate_file(FILES["forest_hotspot"], required=True))
    area_catalog_path = locate_file(FILES["area_catalog"], required=False)
    kpi_summary_path = locate_file(FILES["kpi_summary"], required=False)
    area_catalog = (
        pd.read_csv(area_catalog_path)
        if area_catalog_path is not None
        else pd.DataFrame(
            columns=["objectid", "area_id", "nama_area", "label"]
        )
    )
    kpi_summary = (
        pd.read_csv(kpi_summary_path)
        if kpi_summary_path is not None
        else pd.DataFrame(columns=["indikator", "nilai"])
    )

    if "hotspot_id" in forest_hotspot.columns:
        forest_hotspot = forest_hotspot.drop_duplicates(subset="hotspot_id")

    for df in (hotspot, forest_hotspot):
        df["confidence_kategori"] = normalize_confidence(
            df["confidence_kategori"]
        )
        df["tanggal"] = pd.to_datetime(df["acq_date"], errors="coerce")
        df["bulan"] = df["tanggal"].dt.strftime("%Y-%m")
        df["frp"] = pd.to_numeric(df["frp"], errors="coerce")
        if "latitude" in df.columns:
            df["latitude"] = pd.to_numeric(df["latitude"], errors="coerce")
        if "longitude" in df.columns:
            df["longitude"] = pd.to_numeric(df["longitude"], errors="coerce")

    if "objectid" in forest_hotspot.columns:
        forest_ids = pd.to_numeric(
            forest_hotspot["objectid"], errors="coerce"
        ).astype("Int64")
        forest_hotspot["area_id"] = forest_ids.astype("string")

    if not area_catalog.empty:
        if "objectid" not in area_catalog.columns:
            raise ValueError("Kolom objectid tidak ditemukan di hasil_analisis.csv.")
        area_catalog["area_id"] = pd.to_numeric(
            area_catalog["objectid"], errors="coerce"
        ).astype("Int64").astype("string")
        label_column = detect_area_name_col(area_catalog)
        if label_column is None:
            area_catalog["nama_area"] = "Kawasan hutan"
        else:
            labels = area_catalog[label_column].astype("string").str.strip()
            area_catalog["nama_area"] = labels.where(
                labels.notna() & ~labels.isin(["", "-", "nan", "None"]),
                "Kawasan hutan",
            )
        area_catalog = area_catalog.dropna(subset=["area_id"]).drop_duplicates(
            subset="area_id"
        )
        province_codes = pd.to_numeric(
            area_catalog.get(
                "kode_prov",
                pd.Series(index=area_catalog.index, dtype="float64"),
            ),
            errors="coerce",
        ).astype("Int64")
        area_catalog["kode_prov"] = province_codes.astype("string")
        area_catalog["provinsi"] = (
            area_catalog["kode_prov"].map(PROVINCE_NAMES).fillna("Wilayah lainnya")
        )
        known_names = area_catalog["nama_area"].ne("Kawasan hutan")
        display_names = area_catalog["nama_area"].map(format_area_name)
        area_catalog["nama_tampil"] = display_names.where(
            known_names,
            "Kawasan hutan tanpa nama",
        )
        has_province = area_catalog["provinsi"].ne("Wilayah lainnya")
        area_catalog["label"] = area_catalog["nama_tampil"]
        area_catalog.loc[has_province, "label"] = (
            area_catalog.loc[has_province, "nama_tampil"]
            + " ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Â "
            + area_catalog.loc[has_province, "provinsi"]
        )
        unnamed = ~known_names
        area_catalog.loc[unnamed, "label"] += (
            " (Area " + area_catalog.loc[unnamed, "area_id"] + ")"
        )
        area_catalog = area_catalog.groupby(
            "label",
            as_index=False,
            sort=True,
        ).agg(
            area_ids=(
                "area_id",
                lambda values: sorted(set(values), key=lambda value: int(value)),
            ),
            nama_area=("nama_tampil", "first"),
            kode_prov=("kode_prov", "first"),
            provinsi=("provinsi", "first"),
        )

    return hotspot, forest_hotspot, area_catalog, kpi_summary


def _round_geojson_coords(coords):
    if isinstance(coords, list):
        if coords and isinstance(coords[0], (int, float)):
            return [round(val, 4) for val in coords]
        return [_round_geojson_coords(item) for item in coords]
    return coords


def _normalize_area_id(value) -> str | None:
    if value is None or pd.isna(value):
        return None
    text = str(value).strip()
    if not text or text.casefold() in {"nan", "none", "<na>"}:
        return None
    try:
        return str(int(float(text)))
    except ValueError:
        return text


@st.cache_resource(show_spinner=False)
def load_map_areas():
    path = locate_file(FILES["dashboard_geojson"], required=False)
    if path is None:
        path = locate_file(FILES["hasil_analisis_geojson"], required=False)
    if path is None:
        path = locate_file(FILES["forest_geojson"], required=True)

    if path.name == FILES["dashboard_geojson"]:
        with path.open("r", encoding="utf-8") as handle:
            map_geojson = json.load(handle)

        rows = []
        filtered_features = []
        for idx, feature in enumerate(map_geojson.get("features", [])):
            geometry = feature.get("geometry")
            if not geometry or not geometry.get("coordinates"):
                continue
            props = feature.get("properties") or {}
            area_id = (
                _normalize_area_id(props.get("objectid"))
                or _normalize_area_id(props.get("area_id"))
                or str(idx + 1)
            )
            raw_name = (
                props.get("nkws")
                or props.get("namobj")
                or props.get("nama_area")
                or ""
            )
            raw_name_str = str(raw_name).strip()
            if not raw_name_str or raw_name_str in {"-", "nan", "None", "<NA>"}:
                nama_area = "Kawasan hutan"
            else:
                nama_area = format_area_name(raw_name_str)

            luas_val = pd.to_numeric(props.get("luas_km2"), errors="coerce")
            rows.append(
                {
                    "area_id": area_id,
                    "nama_area": nama_area,
                    "luas_km2": float(luas_val) if pd.notna(luas_val) else np.nan,
                }
            )
            feature["properties"] = {"area_id": area_id}
            geometry["coordinates"] = _round_geojson_coords(geometry["coordinates"])
            filtered_features.append(feature)

        map_geojson["features"] = filtered_features
        areas_meta = pd.DataFrame(rows)
        areas_meta["area_id"] = areas_meta["area_id"].astype("string")
        return areas_meta, map_geojson, path.name, str(path)

    areas = gpd.read_file(path)
    areas = areas[areas.geometry.notna() & ~areas.geometry.is_empty].copy()
    if areas.crs is None:
        areas = areas.set_crs("EPSG:4326")
    else:
        areas = areas.to_crs("EPSG:4326")

    if "luas_km2" not in areas.columns:
        areas["luas_km2"] = compute_area_km2(areas)
    label_column = detect_area_name_col(areas)
    if label_column is None:
        areas["nama_area"] = "Kawasan hutan"
    else:
        labels = areas[label_column].astype("string").str.strip()
        known = labels.notna() & ~labels.isin(["", "-", "nan", "None", "<NA>"])
        areas["nama_area"] = labels.where(known, "Kawasan hutan")
        areas.loc[known, "nama_area"] = areas.loc[known, "nama_area"].map(format_area_name)
    if "objectid" in areas.columns:
        areas["area_id"] = (
            pd.to_numeric(areas["objectid"], errors="coerce")
            .astype("Int64")
            .astype("string")
        )
    else:
        areas["area_id"] = (areas.index + 1).astype(str)

    map_areas_for_display = areas[["area_id", "geometry"]].to_crs("EPSG:3857")
    map_areas_for_display["geometry"] = map_areas_for_display.geometry.simplify(
        750,
        preserve_topology=True,
    )
    map_geojson = json.loads(
        map_areas_for_display.to_crs("EPSG:4326").to_json()
    )
    areas_meta = areas[["area_id", "nama_area", "luas_km2"]].copy()
    return areas_meta, map_geojson, path.name, str(path)


@st.cache_resource(show_spinner=False)
def _load_area_geometries(path_str: str) -> gpd.GeoDataFrame:
    areas_gdf = gpd.read_file(path_str)
    if "objectid" in areas_gdf.columns:
        areas_gdf["area_id"] = (
            pd.to_numeric(areas_gdf["objectid"], errors="coerce")
            .astype("Int64")
            .astype("string")
        )
    else:
        areas_gdf["area_id"] = (areas_gdf.index + 1).astype(str)
    if areas_gdf.crs is None:
        areas_gdf = areas_gdf.set_crs("EPSG:4326")
    return areas_gdf


@st.cache_data(show_spinner=False)
def selected_area_union_km2(area_ids: tuple[str, ...]) -> float:
    areas_meta, _, _, path_str = load_map_areas()
    selected_meta = areas_meta.loc[areas_meta["area_id"].isin(area_ids)]
    if selected_meta.empty:
        return 0.0
    if len(selected_meta) == 1 and selected_meta["luas_km2"].notna().all():
        return float(selected_meta["luas_km2"].iloc[0])

    areas_gdf = _load_area_geometries(path_str)
    selected_areas = areas_gdf.loc[areas_gdf["area_id"].isin(area_ids)]
    if selected_areas.empty:
        return float(selected_meta["luas_km2"].dropna().sum())
    metric_areas = selected_areas.to_crs("ESRI:54009")
    valid_geometries = metric_areas.geometry.make_valid()
    return float(valid_geometries.union_all().area / 1_000_000.0)


with st.sidebar:
    with st.container(key="sidebar_brand"):
        st.markdown(
            "<div class='sidebar-brand-mark'>PEMANTAUAN NASIONAL</div>"
            "<div class='sidebar-brand-title'>Titik Panas Indonesia Ãƒâ€šÃ‚Â· 2025</div>"
            "<div class='sidebar-brand-sub'>Pantau sebaran titik panas dan kawasan hutan untuk masyarakat.</div>",
            unsafe_allow_html=True,
        )

st.markdown("<div id='ringkasan'></div>", unsafe_allow_html=True)
with st.container(key="hero_banner"):
    st.title("Pantau Titik Panas Kebakaran Hutan Indonesia")
    st.markdown(
        "<div class='hero-sub'>"
        "Layanan informasi publik untuk melihat sebaran titik panas dari pantauan satelit "
        "dan kedekatannya dengan kawasan hutan di seluruh Indonesia."
        "</div>",
        unsafe_allow_html=True,
    )
    period_slot = st.empty()
    st.markdown(
        "<div class='hero-disclaimer'>"
        "Data bersumber dari rekaman satelit tahun 2025. Titik panas adalah indikasi awal "
        "suhu tinggi di permukaan bumi, bukan bukti langsung terjadinya kebakaran."
        "</div>",
        unsafe_allow_html=True,
    )
    download_slot = st.empty()

try:
    with st.spinner("Memuat data titik panas..."):
        hotspot, forest_hotspot, area_catalog, kpi_summary = load_all_datasets()
        observation_dates = hotspot["tanggal"].dropna()
        if observation_dates.empty:
            raise ValueError(
                "Tidak ada tanggal pengamatan yang valid di hotspot_bersih.csv."
            )
except (OSError, ValueError, KeyError, pd.errors.ParserError) as error:
    st.error(
        f"Data tidak dapat dibuka ({type(error).__name__}). "
        "Periksa berkas data, lalu muat ulang halaman."
    )
    st.stop()

data_min_date = observation_dates.min().date()
data_max_date = observation_dates.max().date()
period_slot.caption(
    f"Cakupan: Seluruh Indonesia Ãƒâ€šÃ‚Â· Periode data: {format_id_date(data_min_date)} ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Å“ "
    f"{format_id_date(data_max_date)}"
)

available_months = sorted(hotspot["bulan"].dropna().unique())
month_labels = {
    month: f"{MONTH_NAMES_ID[int(month[5:7]) - 1]} {month[:4]}"
    for month in available_months
}
present_confidence = [
    category
    for category in CONFIDENCE_ORDER
    if category in set(hotspot["confidence_kategori"].unique())
] + sorted(
    set(hotspot["confidence_kategori"].unique()) - set(CONFIDENCE_ORDER)
)


# ============================================================
# 4. SIDEBAR FILTER INTERAKTIF
# ============================================================

def reset_dashboard_filters() -> None:
    st.session_state["date_mode"] = "Sepanjang tahun 2025"
    st.session_state["province_filter"] = "Semua provinsi"
    st.session_state["area_selection_v2"] = "Semua kawasan hutan"
    st.session_state.pop("confidence_filter", None)
    for key in ("month_filter", "start_date_filter", "end_date_filter"):
        st.session_state.pop(key, None)
    # Reset dan langsung terapkan filter default ke dashboard
    st.session_state.pop("filters_applied", None)


def save_dashboard_filters() -> None:
    """Simpan dan terapkan semua filter ke dashboard"""
    st.session_state["filters_applied"] = {
        "date_mode": st.session_state.get("date_mode", "Sepanjang tahun 2025"),
        "province": st.session_state.get("province_filter", "Semua provinsi"),
        "area": st.session_state.get("area_selection_v2", "Semua kawasan hutan"),
        "confidence": st.session_state.get("confidence_filter", []),
        "month": st.session_state.get("month_filter"),
        "start_date": st.session_state.get("start_date_filter"),
        "end_date": st.session_state.get("end_date_filter"),
        # Simpan juga computed values
        "selected_area_ids": st.session_state.get("_temp_area_ids"),
        "computed_start_date": st.session_state.get("_temp_start_date"),
        "computed_end_date": st.session_state.get("_temp_end_date"),
    }


available_provinces = (
    sorted(
        p
        for p in area_catalog["provinsi"].dropna().unique().tolist()
        if p != "Wilayah lainnya"
    )
    if not area_catalog.empty and "provinsi" in area_catalog.columns
    else []
)
province_options = ["Semua provinsi"] + available_provinces
province_area_ids = (
    area_catalog.groupby("provinsi")["area_ids"]
    .apply(lambda groups: [aid for ids in groups for aid in ids])
    .to_dict()
    if not area_catalog.empty and "provinsi" in area_catalog.columns
    else {}
)
area_lookup = (
    area_catalog.set_index("label")["area_ids"].to_dict()
    if not area_catalog.empty
    else {}
)

with st.sidebar:
    st.markdown("#### Saring data")
    date_mode = st.selectbox(
        "Rentang waktu",
        ["Sepanjang tahun 2025", "Per bulan", "Pilih tanggal"],
        index=0,
        key="date_mode",
    )
    if date_mode == "Per bulan":
        month_options = {
            month_labels[month]: month for month in available_months
        }
        selected_month_label = st.selectbox(
            "Pilih bulan",
            list(month_options),
            key="month_filter",
        )
        selected_month = month_options[selected_month_label]
        start_date = pd.Timestamp(f"{selected_month}-01").date()
        end_date = (
            pd.Timestamp(start_date) + pd.offsets.MonthEnd(0)
        ).date()
        st.caption(
            f"Periode: {format_id_date(start_date)} ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Å“ "
            f"{format_id_date(end_date)}"
        )
    elif date_mode == "Pilih tanggal":
        start_date = st.date_input(
            "Mulai tanggal",
            value=data_min_date,
            min_value=data_min_date,
            max_value=data_max_date,
            key="start_date_filter",
            format="DD/MM/YYYY",
        )
        end_date = st.date_input(
            "Sampai tanggal",
            value=data_max_date,
            min_value=data_min_date,
            max_value=data_max_date,
            key="end_date_filter",
            format="DD/MM/YYYY",
        )
        if start_date is None or end_date is None:
            st.warning("Silakan pilih tanggal mulai dan tanggal akhir.")
            st.stop()
        if start_date > end_date:
            st.error("Tanggal mulai tidak boleh melewati tanggal akhir.")
            st.stop()
        st.caption(
            f"Periode: {format_id_date(start_date)} ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Å“ "
            f"{format_id_date(end_date)}"
        )
    else:
        start_date, end_date = data_min_date, data_max_date
        st.caption(
            f"{format_id_date(data_min_date)} ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Å“ {format_id_date(data_max_date)}"
        )

    selected_province = st.selectbox(
        "Provinsi",
        province_options,
        key="province_filter",
        placeholder="Ketik atau pilih provinsi",
        help="Pilih provinsi untuk melihat kawasan hutan di wilayah tersebut.",
    )
    if selected_province == "Semua provinsi":
        all_areas_option = "Semua kawasan hutan"
        filtered_catalog = area_catalog
    else:
        all_areas_option = f"Semua kawasan di {selected_province}"
        filtered_catalog = area_catalog.loc[
            area_catalog["provinsi"].eq(selected_province)
        ]

    area_labels = [all_areas_option] + (
        filtered_catalog["label"].sort_values().tolist()
        if not filtered_catalog.empty
        else []
    )
    if st.session_state.get("area_selection_v2") not in area_labels:
        st.session_state["area_selection_v2"] = all_areas_option

    selected_area_label = st.selectbox(
        "Kawasan hutan",
        area_labels,
        key="area_selection_v2",
        placeholder="Ketik nama kawasan atau provinsi",
        help="Ketik langsung nama kawasan hutan atau nama provinsi untuk mencari dengan cepat.",
    )
    if selected_area_label == all_areas_option:
        selected_area_ids = (
            None
            if selected_province == "Semua provinsi"
            else province_area_ids.get(selected_province)
        )
    else:
        selected_area_ids = area_lookup.get(selected_area_label)

    # Simpan nilai computed untuk digunakan saat simpan filter
    st.session_state["_temp_area_ids"] = selected_area_ids
    st.session_state["_temp_start_date"] = start_date
    st.session_state["_temp_end_date"] = end_date

    selected_confidence = st.multiselect(
        "Tingkat kepastian deteksi",
        options=present_confidence,
        default=present_confidence,
        key="confidence_filter",
        placeholder="Pilih tingkat kepastian",
        help=(
            "Menggambarkan seberapa yakin sensor satelit mendeteksi sumber panas, "
            "bukan ukuran besar kecilnya api."
        ),
    )
    
    # Tombol aksi filter - kolom kanan lebih lebar agar tidak terpotong
        # Tombol aksi filter
    col_save, col_reset = st.columns([1, 1.2], gap="small")
    with col_save:
        st.button(
            "Simpan filter",
            icon=":material/save:",
            use_container_width=True,
            on_click=save_dashboard_filters,
            type="primary",
            key="btn_save_filter"
        )
    with col_reset:
        st.button(
            "Batalkan pilihan",
            icon=":material/restart_alt:",
            use_container_width=True,
            on_click=reset_dashboard_filters,
            key="btn_reset_filter"
        )


# Gunakan filter yang sudah disimpan (applied) atau default pada first load
filters_applied = st.session_state.get("filters_applied")

if filters_applied is None:
    # First load - gunakan semua data dengan filter default
    active_conf = present_confidence
    applied_start_date = data_min_date
    applied_end_date = data_max_date
    applied_area_ids = None
else:
    # Gunakan filter yang sudah disimpan
    active_conf = filters_applied.get("confidence", [])
    if not active_conf:
        active_conf = present_confidence
    
    applied_start_date = filters_applied.get("computed_start_date", data_min_date)
    applied_end_date = filters_applied.get("computed_end_date", data_max_date)
    applied_area_ids = filters_applied.get("selected_area_ids")

with st.spinner("Menyiapkan ringkasan data..."):
    hotspot_source = forest_hotspot if applied_area_ids is not None else hotspot

    filtered = filter_hotspots(
        hotspot_source,
        applied_start_date,
        applied_end_date,
        active_conf,
    )
    forest_filtered = filter_hotspots(
        forest_hotspot,
        applied_start_date,
        applied_end_date,
        active_conf,
    )
    if applied_area_ids is not None:
        filtered = filtered[filtered["area_id"].isin(applied_area_ids)].copy()
        forest_filtered = forest_filtered[
            forest_filtered["area_id"].isin(applied_area_ids)
        ].copy()

    forest_area_rows = kpi_summary[
        kpi_summary["indikator"].str.contains(
            "Luas kawasan hutan",
            case=False,
            na=False,
        )
    ]
    forest_area_km2 = (
        float(pd.to_numeric(forest_area_rows.iloc[0]["nilai"], errors="coerce"))
        if not forest_area_rows.empty
        else None
    )
    selected_area_km2 = forest_area_km2
    density_hotspot_count = count_unique_hotspots(forest_filtered)
    if applied_area_ids is not None:
        selected_area_km2 = selected_area_union_km2(
            tuple(sorted(str(area_id) for area_id in applied_area_ids))
        )
        density_hotspot_count = count_unique_hotspots(filtered)


# ============================================================
# 5. RINGKASAN UTAMA
# ============================================================

total_hotspot = count_unique_hotspots(filtered)
high_conf_count = count_unique_hotspots(
    filtered.loc[filtered["confidence_kategori"].eq("Tinggi")]
)
forest_hotspot_count = count_unique_hotspots(forest_filtered)
pct_high = high_conf_count / total_hotspot * 100 if total_hotspot else 0.0
pct_forest = forest_hotspot_count / total_hotspot * 100 if total_hotspot else 0.0

if selected_area_km2 and selected_area_km2 > 0:
    hotspot_per_km2 = density_hotspot_count / selected_area_km2
    density_label = format_id_decimal(hotspot_per_km2, 4)
    density_sub = "Rata-rata titik panas per kmÃƒâ€šÃ‚Â² kawasan hutan"
else:
    density_label = "ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Â"
    density_sub = "Data luas wilayah tidak tersedia"

monthly_series = (
    filtered.dropna(subset=["bulan"])
    .groupby("bulan", as_index=False)
    .size()
    .rename(columns={"size": "jumlah"})
    .sort_values("bulan")
)
forest_monthly = (
    forest_filtered.dropna(subset=["bulan"])
    .groupby("bulan", as_index=False)
    .size()
    .rename(columns={"size": "jumlah"})
    .sort_values("bulan")
)
daily_series = (
    filtered.dropna(subset=["tanggal"])
    .assign(tgl=lambda df: df["tanggal"].dt.floor("D"))
    .groupby("tgl", as_index=False)
    .size()
    .rename(columns={"size": "jumlah"})
    .sort_values("tgl")
)
download_slot.download_button(
    "Unduh data (CSV)",
    data=filtered.to_csv(index=False).encode("utf-8-sig"),
    file_name=(
        "titik_panas_indonesia_"
        f"{applied_start_date:%Y%m%d}_{applied_end_date:%Y%m%d}.csv"
    ),
    mime="text/csv",
    icon=":material/download:",
    help="Simpan daftar titik panas sesuai wilayah dan waktu yang dipilih dalam format CSV.",
    width="content",
)

k1, k2, k3 = st.columns(3)

with k1:
    with st.container(key="kpi_hotspot"):
        st.metric(
            "Jumlah titik panas",
            format_id_int(total_hotspot),
        )
        st.caption("Total titik panas yang terdeteksi")

with k2:
    with st.container(key="kpi_density"):
        st.metric("Kepadatan di kawasan hutan", density_label)
        st.caption(density_sub)

with k3:
    with st.container(key="kpi_high_conf"):
        st.metric(
            "Deteksi kepastian tinggi",
            format_id_int(high_conf_count),
        )
        st.caption(
            f"{format_id_decimal(pct_high, 1)}% dari total titik panas"
        )

st.write("")


# ============================================================
# 6. PENGATURAN PLOTLY BERSIH & KONSISTEN
# ============================================================

plotly_theme = dict(
    template="plotly_white",
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="#FFFFFF",
    font=dict(family="Aptos, Segoe UI, sans-serif", color="#30483A", size=12),
    margin=dict(l=44, r=20, t=18, b=44),
    hoverlabel=dict(
        bgcolor="#FFFFFF",
        bordercolor="#CCD9CE",
        font=dict(color="#20342A", size=12),
    ),
)

plotly_cfg = {
    "displaylogo": False,
    "modeBarButtonsToRemove": ["lasso2d", "select2d"],
}


# ============================================================
# 7. PETA PERSEBARAN HOTSPOT
# ============================================================

st.markdown("<div id='sebaran'></div>", unsafe_allow_html=True)

map_pts = filtered.dropna(subset=["latitude", "longitude"]).copy()
if len(map_pts) > MAX_SCATTER_POINTS:
    map_pts = map_pts.sample(n=MAX_SCATTER_POINTS, random_state=42)

map_scatter_col, map_density_col = st.columns(2, gap="medium")
with map_scatter_col:
    with st.container(key="box_map_main"):
        st.subheader("Peta sebaran titik panas")
        st.caption(
            "Warna menunjukkan tingkat kepastian deteksi; ukuran titik menunjukkan kekuatan panas."
        )

        if map_pts.empty:
            st.info("Tidak ada titik panas pada wilayah atau waktu yang dipilih.")
        else:
            with st.spinner("Memuat peta sebaran..."):
                pt_df = map_pts.assign(
                    ukuran_marker=map_pts["frp"].fillna(3.0).clip(lower=2.0, upper=40.0)
                )
                fig_peta_1 = px.scatter_map(
                    pt_df,
                    lat="latitude",
                    lon="longitude",
                    size="ukuran_marker",
                    size_max=9,
                    color="confidence_kategori",
                    color_discrete_map=CONFIDENCE_COLORS,
                    category_orders={"confidence_kategori": CONFIDENCE_ORDER},
                    zoom=3.4,
                    center={"lat": -2.2, "lon": 117.5},
                    map_style="carto-positron",
                    hover_name="confidence_kategori",
                    hover_data={
                        "latitude": ":.3f",
                        "longitude": ":.3f",
                        "frp": ":.2f",
                        "ukuran_marker": False,
                    },
                    labels={
                        "latitude": "Lintang",
                        "longitude": "Bujur",
                        "frp": "Kekuatan panas (MW)",
                        "confidence_kategori": "Tingkat kepastian",
                    },
                )
                fig_peta_1.update_layout(
                    **{**plotly_theme, "margin": dict(l=6, r=6, t=8, b=36)},
                    height=380,
                    legend=dict(
                        orientation="h",
                        yanchor="bottom",
                        y=-0.12,
                        xanchor="center",
                        x=0.5,
                        title_text="",
                    ),
                )
                fig_peta_1.update_traces(marker=dict(opacity=0.82))
                st.plotly_chart(
                    fig_peta_1,
                    width="stretch",
                    config=plotly_cfg,
                    alt="Sebaran titik panas di Indonesia menurut tingkat kepastian deteksi",
                )

with map_density_col:
    with st.container(key="box_density"):
        st.subheader("Peta area rawan titik panas")
        st.caption(
            "Area berwarna kuning hingga merah memiliki konsentrasi titik panas lebih padat."
        )
        density_points = filtered.dropna(subset=["latitude", "longitude"])
        if density_points.empty:
            st.info("Tidak ada titik panas pada wilayah atau waktu yang dipilih.")
        else:
            with st.spinner("Memuat peta kepadatan..."):
                density_plot_points = density_points
                if len(density_plot_points) > 20_000:
                    density_plot_points = density_plot_points.sample(
                        n=20_000,
                        random_state=42,
                    )
                fig_density = px.density_map(
                    density_plot_points,
                    lat="latitude",
                    lon="longitude",
                    radius=16,
                    zoom=3.4,
                    center={"lat": -2.2, "lon": 117.5},
                    map_style="carto-positron",
                    color_continuous_scale=DENSITY_SCALE,
                    hover_data={
                        "latitude": ":.3f",
                        "longitude": ":.3f",
                        "frp": ":.2f",
                    },
                    labels={"frp": "Kekuatan panas (MW)"},
                )
                fig_density.update_layout(
                    **{**plotly_theme, "margin": dict(l=6, r=6, t=8, b=6)},
                    height=380,
                    coloraxis_colorbar=dict(
                        title=dict(text="Tingkat kepadatan", side="right"),
                        x=1.01,
                        xanchor="left",
                        xpad=4,
                        thickness=14,
                        len=0.92,
                    ),
                )
                st.plotly_chart(
                    fig_density,
                    width="stretch",
                    config=plotly_cfg,
                    alt="Peta area rawan dan kepadatan titik panas di Indonesia",
                )


@st.fragment
def render_choropleth(
    filter_start: date,
    filter_end: date,
    confidence_categories: list[str],
    area_ids: list[str] | None,
):
    with st.container(key="box_choropleth"):
        st.subheader("Sebaran titik panas per kawasan hutan")
        st.caption(
            "Hijau muda berarti sedikit atau tidak ada deteksi; kuning hingga merah "
            "berarti titik panas lebih banyak."
        )
        try:
            with st.spinner("Memuat peta kawasan hutan..."):
                map_areas, map_geojson, _, _ = load_map_areas()
                _, forest_hotspot, _, _ = load_all_datasets()

                area_filtered = filter_hotspots(
                    forest_hotspot,
                    filter_start,
                    filter_end,
                    confidence_categories,
                )
                if area_ids is not None:
                    area_filtered = area_filtered[
                        area_filtered["area_id"].isin(area_ids)
                    ]

                area_stats = (
                    area_filtered.dropna(subset=["area_id"])
                    .groupby("area_id", as_index=False)
                    .agg(
                        jumlah_hotspot=("area_id", "size"),
                        rerata_frp=("frp", "mean"),
                    )
                )
                choro_df = map_areas.drop(
                    columns=["jumlah_hotspot", "geometry"],
                    errors="ignore",
                ).merge(area_stats, on="area_id", how="left")
                choro_df["jumlah_hotspot"] = choro_df["jumlah_hotspot"].fillna(0)
                choro_df["kepadatan_km2"] = np.where(
                    choro_df["luas_km2"] > 0,
                    choro_df["jumlah_hotspot"] / choro_df["luas_km2"],
                    0.0,
                )
                choro_df["warna_log"] = np.log1p(choro_df["jumlah_hotspot"])
                choro_df["rerata_frp_label"] = choro_df["rerata_frp"].map(
                    lambda val: (
                        f"{format_id_decimal(float(val), 2)} MW"
                        if pd.notna(val)
                        else "Tidak ada deteksi"
                    )
                )

                max_count = (
                    int(choro_df["jumlah_hotspot"].max())
                    if not choro_df.empty
                    else 0
                )
                if max_count <= 0:
                    tick_values = [0]
                    log_max = 1.0
                else:
                    candidate_ticks = [0, 1, 3, 10, 30, 100, 300, 900]
                    tick_values = [t for t in candidate_ticks if t < max_count]
                    if max_count not in tick_values:
                        if (
                            tick_values
                            and (np.log1p(max_count) - np.log1p(tick_values[-1])) < 0.45
                        ):
                            tick_values[-1] = max_count
                        else:
                            tick_values.append(max_count)
                    log_max = float(np.log1p(max_count))

                fig_choro = px.choropleth_map(
                    choro_df,
                    geojson=map_geojson,
                    locations="area_id",
                    featureidkey="properties.area_id",
                    color="warna_log",
                    range_color=[0.0, max(log_max, 0.1)],
                    hover_name="nama_area",
                    hover_data={
                        "jumlah_hotspot": ":,.0f",
                        "luas_km2": ":,.1f",
                        "kepadatan_km2": ":.4f",
                        "rerata_frp_label": True,
                        "warna_log": False,
                        "area_id": False,
                    },
                    zoom=3.4,
                    center={"lat": -2.2, "lon": 117.5},
                    opacity=0.88,
                    color_continuous_scale=FOREST_SCALE,
                    map_style="carto-positron",
                    labels={
                        "jumlah_hotspot": "Jumlah titik panas",
                        "luas_km2": "Luas kawasan (kmÃƒâ€šÃ‚Â²)",
                        "kepadatan_km2": "Kepadatan (titik/kmÃƒâ€šÃ‚Â²)",
                        "rerata_frp_label": "Rata-rata kekuatan panas",
                    },
                )
                fig_choro.update_traces(
                    marker_line_width=0.35,
                    marker_line_color="rgba(32, 52, 42, 0.25)",
                )
                fig_choro.update_layout(
                    **{**plotly_theme, "margin": dict(l=6, r=6, t=8, b=6)},
                    height=390,
                    coloraxis_colorbar=dict(
                        title=dict(text="Jumlah titik panas", side="right"),
                        x=1.01,
                        xanchor="left",
                        xpad=4,
                        thickness=14,
                        len=0.92,
                        tickmode="array",
                        tickvals=[float(np.log1p(t)) for t in tick_values],
                        ticktext=[format_id_int(t) for t in tick_values],
                    ),
                )
                st.plotly_chart(
                    fig_choro,
                    width="stretch",
                    config=plotly_cfg,
                    alt="Jumlah titik panas pada setiap kawasan hutan di Indonesia",
                )
        except (OSError, ValueError, KeyError, RuntimeError) as error:
            st.error(
                f"Peta kawasan hutan tidak dapat dibuka ({type(error).__name__}). "
                "Peta lainnya tetap dapat digunakan."
            )
            return
        st.caption(
            "Angka dihitung dari jumlah titik panas yang berada di dalam batas tiap kawasan hutan."
        )


# ============================================================
# 9. VISUALISASI 4 & 5: TREN BULANAN & DISTRIBUSI CONFIDENCE
# ============================================================

st.markdown("<div id='tren-waktu'></div>", unsafe_allow_html=True)
monthly_comparison = (
    monthly_series[["bulan", "jumlah"]]
    .rename(columns={"jumlah": "Seluruh wilayah"})
    .merge(
        forest_monthly[["bulan", "jumlah"]].rename(
            columns={"jumlah": "Di kawasan hutan"}
        ),
        on="bulan",
        how="outer",
    )
)
if not monthly_comparison.empty:
    all_selected_months = (
        pd.period_range(start=applied_start_date, end=applied_end_date, freq="M")
        .strftime("%Y-%m")
        .tolist()
    )
    monthly_comparison = (
        pd.DataFrame({"bulan": all_selected_months})
        .merge(monthly_comparison, on="bulan", how="left")
        .fillna(0)
        .sort_values("bulan")
    )
    monthly_comparison["bulan_label"] = monthly_comparison["bulan"].map(
        lambda month: f"{MONTH_ABBR_ID[int(month[5:7]) - 1]} {month[2:4]}"
    )
choro_col, monthly_col = st.columns(2, gap="medium")
with choro_col:
    render_choropleth(
        applied_start_date,
        applied_end_date,
        active_conf,
        applied_area_ids,
    )

with monthly_col:
    with st.container(key="box_monthly"):
        st.subheader("Perkembangan titik panas tiap bulan")
        st.caption("Membandingkan jumlah titik panas di seluruh wilayah dan di dalam kawasan hutan.")
        if monthly_comparison.empty:
            st.info("Tidak ada data bulanan untuk pilihan saat ini.")
        else:
            fig_monthly = px.line(
                monthly_comparison,
                x="bulan_label",
                y=["Seluruh wilayah", "Di kawasan hutan"],
                markers=True,
                color_discrete_map={
                    "Seluruh wilayah": "#E9A43B",
                    "Di kawasan hutan": "#3F805C",
                },
                labels={
                    "bulan_label": "Bulan",
                    "value": "Jumlah titik panas",
                    "variable": "Cakupan",
                },
            )
            tick_vals = (
                monthly_comparison["bulan_label"].iloc[::3].tolist()
                if len(monthly_comparison) > 6
                else monthly_comparison["bulan_label"].tolist()
            )
            fig_monthly.update_layout(
                **plotly_theme,
                height=360,
                xaxis=dict(
                    showgrid=False,
                    tickangle=0,
                    tickmode="array",
                    tickvals=tick_vals,
                ),
                yaxis=dict(gridcolor="#E5ECE6"),
                legend=dict(
                    orientation="h",
                    yanchor="bottom",
                    y=1.02,
                    xanchor="right",
                    x=1,
                    title_text="",
                ),
            )
            fig_monthly.update_yaxes(title_text="Jumlah titik panas")
            fig_monthly.update_traces(
                line_width=2.5,
                marker_size=7,
                hovertemplate="%{x}<br>%{fullData.name}: %{y:,.0f}<extra></extra>",
            )
            st.plotly_chart(
                fig_monthly,
                width="stretch",
                config=plotly_cfg,
                alt="Perkembangan bulanan titik panas di seluruh wilayah dan kawasan hutan",
            )

st.write("")

with st.container(key="box_confidence"):
    st.subheader("Titik panas berdasarkan tingkat kepastian")
    st.caption("Jumlah titik panas menurut tingkat kepastian deteksi sensor satelit.")
    confidence_summary = (
        group_hotspot_counts(filtered, "confidence_kategori")
        .rename("Jumlah titik panas")
        .reset_index()
    )
    if confidence_summary.empty:
        st.info("Tidak ada data untuk pilihan saat ini.")
    else:
        confidence_order = [
            category
            for category in CONFIDENCE_ORDER
            if category in present_confidence
        ] + sorted(set(present_confidence) - set(CONFIDENCE_ORDER))
        fig_confidence = px.bar(
            confidence_summary,
            x="confidence_kategori",
            y="Jumlah titik panas",
            color="confidence_kategori",
            color_discrete_map=CONFIDENCE_COLORS,
            category_orders={"confidence_kategori": confidence_order},
            labels={"confidence_kategori": "Tingkat kepastian"},
        )
        fig_confidence.update_layout(
            **plotly_theme,
            height=340,
            showlegend=False,
            xaxis=dict(showgrid=False, title_text="Tingkat kepastian"),
            yaxis=dict(gridcolor="rgba(183, 198, 181, 0.14)"),
        )
        fig_confidence.update_yaxes(title_text="Jumlah titik panas")
        fig_confidence.update_traces(
            marker_line_width=0,
            hovertemplate="%{x}<br>Jumlah titik panas: %{y:,.0f}<extra></extra>",
        )
        st.plotly_chart(
            fig_confidence,
            width="stretch",
            config=plotly_cfg,
            alt="Jumlah titik panas berdasarkan tingkat kepastian deteksi",
        )

st.write("")


# ============================================================
# 10. PANEL INSIGHT, POTENSI BIAS & REKOMENDASI
# ============================================================

st.markdown("<div id='insight-data'></div>", unsafe_allow_html=True)
with st.container(key="box_insight"):
    st.subheader("Ringkasan temuan")

    peak_month_text = "Tidak ada data"
    if not monthly_series.empty:
        peak_month_row = monthly_series.loc[monthly_series["jumlah"].idxmax()]
        peak_month_text = (
            f"{month_labels.get(peak_month_row['bulan'], peak_month_row['bulan'])} "
            f"({format_id_int(int(peak_month_row['jumlah']))} titik panas)"
        )

    peak_day_text = "Tidak ada data"
    if not daily_series.empty:
        peak_day_row = daily_series.loc[daily_series["jumlah"].idxmax()]
        peak_day_text = (
            f"{format_id_date(peak_day_row['tgl'].date())} "
            f"({format_id_int(int(peak_day_row['jumlah']))} titik panas)"
        )

    area_label_by_id = {
        str(area_id): row.label
        for row in area_catalog.itertuples(index=False)
        for area_id in row.area_ids
    }
    area_counts = group_hotspot_counts(
        forest_filtered.dropna(subset=["area_id"]),
        "area_id",
    ).sort_values(ascending=False)
    if area_counts.empty:
        top_area_text = "Belum ada titik panas di kawasan hutan yang dipilih."
    else:
        top_area_id = str(area_counts.index[0])
        top_area_label = area_label_by_id.get(top_area_id, "Kawasan hutan")
        top_area_text = (
            f"{top_area_label} "
            f"({format_id_int(int(area_counts.iloc[0]))} titik panas)."
        )

    confidence_counts = group_hotspot_counts(filtered, "confidence_kategori")
    confidence_order = [
        category
        for category in CONFIDENCE_ORDER
        if category in present_confidence
    ] + sorted(set(present_confidence) - set(CONFIDENCE_ORDER))
    confidence_distribution = "; ".join(
        f"{category}: {format_id_int(int(confidence_counts.get(category, 0)))} "
        f"({format_id_decimal(confidence_counts.get(category, 0) / total_hotspot * 100, 1)}%)"
        for category in confidence_order
        if confidence_counts.get(category, 0) > 0 and total_hotspot > 0
    ) or "Tidak ada data"

    insight_items = [
        (
            "Bulan terbanyak",
            f"Titik panas paling banyak tercatat pada {peak_month_text}.",
        ),
        (
            "Hari terbanyak",
            f"Puncak harian terjadi pada {peak_day_text}.",
        ),
        (
            "Kawasan terbanyak",
            top_area_text,
        ),
        (
            "Di kawasan hutan",
            f"{format_id_int(forest_hotspot_count)} titik "
            f"({format_id_decimal(pct_forest, 1)}% dari total data yang ditampilkan).",
        ),
        (
            "Sebaran tingkat kepastian",
            confidence_distribution,
        ),
    ]
    with st.grid("auto", min_column_width=300, gap="small"):
        for heading, detail in insight_items:
            st.markdown(
                "<div class='insight-pill'>"
                f"<strong>{heading}:</strong> {detail}"
                "</div>",
                unsafe_allow_html=True,
            )

st.write("")
st.caption(
    "Sumber data: Satelit NASA FIRMS (VIIRS Suomi-NPP) tahun 2025 dan peta kawasan hutan Indonesia. "
    "Disajikan untuk informasi publik dan pemantauan wilayah."
)
