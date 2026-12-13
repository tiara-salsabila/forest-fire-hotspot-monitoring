# Forest Intelligence Indonesia

Dashboard interaktif untuk menjelajahi titik panas satelit, pola waktunya, dan
keterkaitannya dengan kawasan hutan di Indonesia.

## Fitur

- Filter periode, tingkat confidence, dan kawasan hutan melalui panel samping.
- KPI untuk jumlah hotspot, kepadatan hotspot di kawasan hutan, dan confidence
  tinggi, dihitung dari hotspot unik sesuai filter.
- Peta sebaran, kepadatan, serta jumlah hotspot per poligon kawasan hutan.
- Tren bulanan, perbandingan confidence, dan insight yang mengikuti filter.
- Unduh CSV sesuai filter yang sedang dipilih.

## Sumber dan batasan data

- Titik panas berasal dari NASA FIRMS, sensor VIIRS pada satelit Suomi-NPP,
  untuk periode historis 2025
  ([NASA FIRMS](https://firms.modaps.eosdis.nasa.gov/)).
- Layer kawasan hutan tersedia di `data/raw/kawasan_hutan.geojson` dan disebut
  bersumber dari Badan Informasi Geospasial (BIG) dalam keterangan proyek.
  Metadata berkas tidak mencatat tautan katalog maupun tanggal pembaruan;
  atribusi perlu diverifikasi sebelum publikasi luas.
- Titik panas menunjukkan anomali termal, bukan konfirmasi kebakaran. Cakupan
  awan/asap, waktu lintasan, resolusi sensor, dan sumber panas non-kebakaran
  dapat memengaruhi hasil.
- Data bersifat historis, bukan pemantauan langsung atau layanan peringatan
  darurat.
- Batas kawasan tidak menyediakan nama provinsi; filter wilayah memakai nama
  kawasan (`nkws`) dan kode provinsi yang tercantum pada layer.
- Buffer 1 km pada hasil olahan menggunakan EPSG:3857. Karena distorsi jarak
  proyeksi ini berubah menurut lintang, hasil buffer bersifat indikatif dan
  perlu dihitung ulang dengan proyeksi lokal yang sesuai untuk analisis jarak
  presisi.

## Menjalankan secara lokal

```bash
pip install -r requirements.txt
python scripts/analyze_hotspots.py
python -m streamlit run dashboard/app.py
```

Pipeline menyimpan hasil olahan di `data/processed/`. Pastikan atribusi dan
tanggal pembaruan setiap sumber data tercatat saat dataset diganti atau
diperbarui.

Berkas sumber berukuran besar tidak disertakan di Git. Untuk deployment,
sediakan dataset di penyimpanan server yang aman dan pastikan pipeline
menghasilkan layer peta ringkas sebelum aplikasi dijalankan.
