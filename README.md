# Forest Fire Hotspot Monitoring

**Geospatial Analysis and Interactive Monitoring Dashboard**

A geospatial data analysis project focused on monitoring satellite-detected forest fire hotspots through spatial analysis, temporal patterns, and interactive visualization.

> This project is developed as part of the Final Examination (UAS) for an Informatics course.

## Project Overview

Forest fire hotspots can provide important information for understanding the spatial and temporal distribution of thermal anomalies.

This project aims to analyze hotspot distribution in relation to forest areas and present the findings through an interactive geospatial dashboard.

The analysis will use geospatial data processing and visualization techniques to explore hotspot patterns over time.

## Project Objectives

- Identify the spatial distribution of detected hotspots.
- Analyze hotspot concentration across geographic areas.
- Examine changes in hotspot occurrence over time.
- Explore the relationship between hotspot locations and forest areas.
- Present analytical results through an interactive dashboard.

## Technology Stack

- Python
- Pandas and NumPy
- GeoPandas
- Shapely and PyProj
- Plotly

## Planned Analysis

- Data cleaning and validation
- Coordinate reference system (CRS) handling
- Spatial join and buffer analysis
- Hotspot density analysis
- Temporal aggregation
- Interactive geospatial visualization

## Project Status

**Dashboard implementation completed for geospatial assignment.**

The project includes data cleaning, CRS validation, spatial join, 1 km buffer analysis,
temporal aggregation, five Plotly visualizations, and an interactive Streamlit dashboard.

## Data Sources

- **Satellite hotspots:** NASA FIRMS / VIIRS SNPP, 2025 dataset in
  `data/raw/viirs-snpp_2025_Indonesia.csv`
  ([NASA FIRMS](https://firms.modaps.eosdis.nasa.gov/)).
- **Forest areas:** `data/raw/kawasan_hutan.geojson`, metadata layer
  `PNTPNKWSNHUTAN_AR_50K`. The supplied file does not record its publishing
  agency, original download URL, or access date. Confirm the original catalogue
  attribution through [Geoportal Indonesia](https://tanahair.indonesia.go.id/)
  before external publication.

The hotspot CSV also does not retain its original download URL or retrieval
date. Record those details when reproducing or refreshing the dataset.

## Reproduce the analysis

```bash
pip install -r requirements.txt
python scripts/analyze_hotspots.py
python -m streamlit run dashboard/app.py
```

The script exports cleaned and spatially analyzed data to `data/processed/`,
and standalone Plotly visualizations to `output/`.

## Important Note

Satellite-detected hotspots represent thermal anomalies and should not automatically be interpreted as confirmed forest fires.

The dashboard analyzes historical 2025 observations; it is not a real-time monitoring or emergency-alert service. The app must be separately deployed before it is accessible to the public.

## Academic Project

Developed by **Tiara Salsabila**  
Informatics Undergraduate  
Final Examination (UAS) Project — 2026
