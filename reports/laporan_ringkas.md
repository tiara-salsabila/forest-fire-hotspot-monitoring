# Laporan Ringkas - Forest Fire Hotspot Monitoring

## Data dan sumber

- Hotspot: NASA FIRMS / VIIRS SNPP tahun 2025, file `data/raw/viirs-snpp_2025_Indonesia.csv`
  ([NASA FIRMS](https://firms.modaps.eosdis.nasa.gov/)).
- Kawasan hutan: `data/raw/kawasan_hutan.geojson`, metadata layer
  `PNTPNKWSNHUTAN_AR_50K`; instansi penerbit, URL unduh, dan tanggal akses
  belum tercatat pada file.
- Hotspot merupakan anomali termal satelit, bukan bukti kebakaran terkonfirmasi.

## Metodologi

- Koordinat latitude dan longitude divalidasi serta dibangun sebagai GeoDataFrame dengan CRS EPSG:4326.
- Titik hotspot di dalam kawasan hutan ditentukan melalui spatial join berdasarkan geometri polygon.
- Analisis buffer 1 km menggunakan pendekatan jarak lurus pada CRS metrik.
- Kepadatan dihitung sebagai jumlah hotspot dibagi luas kawasan hutan.
- Visualisasi disusun menggunakan Plotly dan dashboard Streamlit.

## Hasil utama

- Dataset terdiri atas 96.056 titik hotspot yang telah dibersihkan.
- Terdapat 29.931 titik dalam kawasan hutan.
- Terdapat 2.557 titik dengan confidence tinggi.
- Terdapat 39.938 titik dalam jangkauan buffer 1 km.
- Luas kawasan hutan yang digunakan sebagai denominator adalah 971.187,47 km2.

## Minimal lima insight

1. Distribusi hotspot tidak seragam dan memiliki konsentrasi musiman.
2. Sebagian besar pola peningkatan dan penurunan perlu dibaca bersamaan dengan tren bulanan.
3. Hotspot dalam kawasan hutan tidak otomatis berarti luas hutan yang terbakar.
4. Confidence tinggi merupakan indikator kepastian deteksi, bukan ukuran kerusakan.
5. Kepadatan hotspot memberi konteks yang berbeda dari jumlah absolut saat membandingkan wilayah.

## Potensi bias

- Cakupan awan, resolusi sensor, waktu observasi, dan fase orbit dapat memengaruhi deteksi.
- Denominator luas atau wilayah dapat memengaruhi perbandingan kepadatan dan harus dipastikan konsisten.

## Rekomendasi

Gabungkan hasil ini dengan data BMKG, laporan lapangan, dan citra optik sebelum menyatakan status kebakaran. Prioritaskan verifikasi lapangan pada wilayah dengan confidence tinggi dan konsentrasi temporal yang meningkat.
