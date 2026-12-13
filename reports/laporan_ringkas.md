# Laporan Ringkas - Forest Fire Hotspot Monitoring

## Data dan sumber
- NASA FIRMS / VIIRS SNPP: hotspot satelit Indonesia tahun 2025.
- Lapisan kawasan hutan: dataset GeoJSON lokal.
- Data ini berupa anomali termal, bukan bukti kebakaran terkonfirmasi.

## Metodologi
- Titik divalidasi dan dibangun sebagai GeoDataFrame ber-CRS EPSG:4326.
- Hasil cleaning: 96,056 titik.
- Spatial join `within` menghubungkan setiap titik dengan polygon kawasan hutan.
- Buffer 1 km dibuat di sekitar polygon hutan pada CRS metrik EPSG:3857; titik di dalam atau dekat polygon dihitung satu kali.
- Luas gabungan polygon dihitung pada proyeksi equal-area ESRI:54009.
- Kepadatan dihitung sebagai hotspot di dalam hutan dibagi luas gabungan kawasan hutan.
- Choropleth mengagregasi jumlah titik per `objectid` polygon, bukan per provinsi.

## Hasil utama
- Total hotspot: 96,056.
- Hotspot dalam kawasan hutan: 29,931.
- Hotspot confidence tinggi: 2,557.
- Hotspot dalam buffer 1 km: 39,783.
- Luas kawasan hutan: 977,674.53 km2.

## Insight
1. Pola temporal perlu dibaca bersama jumlah titik pengamatan dan kondisi awan.
2. Hotspot di dalam atau dekat kawasan hutan memerlukan verifikasi; bukan bukti kebakaran.
3. Confidence tinggi merupakan indikator keyakinan deteksi, bukan ukuran kerusakan.
4. Buffer 1 km adalah jarak lurus, bukan estimasi waktu atau luas dampak.
5. Kepadatan perlu dipisahkan dari jumlah absolut saat membandingkan wilayah.

## Potensi bias
- Tidak tersedianya variabel penduduk atau denominator wilayah seragam dapat memengaruhi perbandingan.
- Cakupan satelit, resolusi spasial, awan, dan hari malam dapat melewatkan atau mendeteksi anomali.

## Rekomendasi
Gabungkan hasil ini dengan rekaman BMKG, laporan lapangan, dan citra optik sebelum penetapan status kebakaran.