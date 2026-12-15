# Data Performa dan Hasil Usability Testing DISIAI

Dokumen ini merangkum bukti performa decision engine versi aktif (matriks **bandwidth × kebisingan**) serta status usability testing. Angka pada dokumen ini hanya berasal dari hasil uji yang benar-benar dijalankan; tidak ada data usability rekaan.

## 1. Ringkasan status

| Bagian | Status | Hasil saat ini |
|---|---|---|
| Akurasi rekomendasi (9 skenario penggunaan) | Diukur | **9/9 (100%)** sesuai tabel aturan mutlak |
| Akurasi deteksi switching (9 skenario × 3 mode aktif) | Diukur | **27/27 (100%)** |
| Konformansi rule engine + batas + sensor parsial | Diukur | **22/22 (100%)** |
| Konformansi deteksi switch (22 kasus × 3 mode aktif) | Diukur | **66/66 (100%)** |
| Latensi komputasi engine (lokal) | Diukur | Rata-rata **9,89 µs**; median **9,40 µs**; P95 **13,00 µs** (20.000 pemanggilan) |
| Usability testing dengan responden | Belum dijalankan | **n=0**; belum ada SUS, task success rate, waktu tugas, atau preferensi pengguna |

Catatan cakupan: versi aktif memakai dua parameter sensor (`bandwidth_mbps` dan `noise_db`). Qwen/Ollama dipakai untuk menghasilkan jawaban AI, **bukan** untuk menebak konteks atau menilai kepuasan respons. Hasil evaluasi engine skenario lama (versi berbobot/strens respons) disimpan sebagai arsip, bukan bukti versi ini.

## 2. Parameter dan aturan mutlak

| Parameter | Batas | Kategori |
|---|---|---|
| Bandwidth | ≤ 2,0 Mbps | Lambat |
| Bandwidth | > 2,0 s.d. ≤ 4,0 Mbps | Sedang |
| Bandwidth | > 4,0 Mbps | Cepat |
| Kebisingan | ≤ 50,0 dB | Tenang |
| Kebisingan | > 50,0 s.d. ≤ 65,0 dB | Sedang |
| Kebisingan | > 65,0 dB | Bising |

Aturan keputusan (mutlak):

- **Text**: `bandwidth <= 2,0 Mbps` **atau** `kebisingan > 65,0 dB`.
- **Avatar**: `bandwidth > 4,0 Mbps` **dan** `kebisingan <= 50,0 dB`.
- **Voice**: kombinasi lain yang valid (`bandwidth > 2,0 Mbps` dan `kebisingan <= 65,0 dB`, di luar syarat Avatar).
- **Fallback aman**: jika data sensor belum lengkap dan tidak ada kondisi mutlak Text yang sudah terbukti, sistem kembali ke `text` (`text_sensor_incomplete`).

Implementasi: `disiai-backend/engine.py` (`classify_bandwidth`, `classify_noise`, `recommend`).

## 3. Bukti uji skenario penggunaan (9 skenario)

Pengujian dijalankan pada **2026-12-15 07:58:57 UTC+07:00** dengan memanggil `engine.recommend()` secara langsung menggunakan nilai sensor yang diberikan (uji konformansi logika, bukan pengukuran sensor fisik).

Sumber hasil: `evaluation/results/sensor_scenarios_latest.json` dan `evaluation/results/sensor_scenarios_latest.md`.

| No | Skenario | Bandwidth | Kebisingan | Hasil diharapkan | Hasil uji | Status | Rule | Alasan ringkas |
|---:|---|---:|---:|---|---|---|---|---|
| 1 | Koneksi lambat, tempat tenang | 1,5 Mbps | 42 dB | Text | Text | Lulus | `text_low_bandwidth` | Bandwidth ≤ 2,0 Mbps adalah kondisi mutlak Text |
| 2 | Koneksi lambat, tempat sedang | 1,5 Mbps | 58 dB | Text | Text | Lulus | `text_low_bandwidth` | Bandwidth ≤ 2,0 Mbps adalah kondisi mutlak Text |
| 3 | Koneksi lambat, tempat bising | 1,5 Mbps | 74 dB | Text | Text | Lulus | `text_low_bw_and_high_noise` | Bandwidth ≤ 2,0 Mbps dan kebisingan > 65,0 dB (mutlak Text) |
| 4 | Koneksi sedang, tempat tenang | 3 Mbps | 42 dB | Voice | Voice | Lulus | `voice_balanced` | Bandwidth > 2,0 Mbps dan kebisingan ≤ 65,0 dB (di luar syarat Avatar) |
| 5 | Koneksi sedang, tempat sedang | 3 Mbps | 58 dB | Voice | Voice | Lulus | `voice_balanced` | Kombinasi terukur selain kondisi mutlak Text/Avatar |
| 6 | Koneksi sedang, tempat bising | 3 Mbps | 74 dB | Text | Text | Lulus | `text_high_noise` | Kebisingan > 65,0 dB adalah kondisi mutlak Text |
| 7 | Koneksi cepat, tempat tenang | 8 Mbps | 42 dB | Avatar | Avatar | Lulus | `avatar_fast_bw_quiet` | Bandwidth > 4,0 Mbps dan kebisingan ≤ 50,0 dB |
| 8 | Koneksi cepat, tempat sedang | 8 Mbps | 58 dB | Voice | Voice | Lulus | `voice_balanced` | Bandwidth cepat, tetapi kebisingan tidak tenang (bukan syarat Avatar) |
| 9 | Koneksi cepat, tempat bising | 8 Mbps | 74 dB | Text | Text | Lulus | `text_high_noise` | Kebisingan > 65,0 dB adalah kondisi mutlak Text |

**Hasil:** 9/9 lulus (100%).

### 3.1 Bukti deteksi switching (per skenario)

Deteksi switching diuji dengan logika: rekomendasi dianggap "memicu switch" bila `recommended_modality != current_modality`. Untuk setiap skenario, dicek terhadap 3 mode aktif (`text`, `voice`, `avatar`).

| ID | Input (Mbps, dB) | Rekomendasi | Switch dari Text | Switch dari Voice | Switch dari Avatar | Sesuai |
|---|---|---|---|---|---|---|
| S1 | (1.5, 42) | text | Tidak | Ya | Ya | Ya |
| S2 | (1.5, 58) | text | Tidak | Ya | Ya | Ya |
| S3 | (1.5, 74) | text | Tidak | Ya | Ya | Ya |
| S4 | (3, 42) | voice | Ya | Tidak | Ya | Ya |
| S5 | (3, 58) | voice | Ya | Tidak | Ya | Ya |
| S6 | (3, 74) | text | Tidak | Ya | Ya | Ya |
| S7 | (8, 42) | avatar | Ya | Ya | Tidak | Ya |
| S8 | (8, 58) | voice | Ya | Tidak | Ya | Ya |
| S9 | (8, 74) | text | Tidak | Ya | Ya | Ya |

**Hasil:** 27/27 pemeriksaan sesuai (100%).

## 4. Bukti benchmark engine (konformansi + latensi)

Benchmark dijalankan oleh `evaluation/run_sensor_benchmark.py` pada **2026-12-13 23:08:00 UTC+07:00** (Python 3.12.3, Windows 11). Benchmark ini bersifat *engine-only*: nilai sensor sudah tersedia sebagai objek, tanpa sampling mikrofon, speed test, HTTP, database, LLM, TTS, atau render UI.

Sumber hasil: `evaluation/results/sensor_matrix_latest.json` dan `evaluation/results/sensor_matrix_latest.md`.

### 4.1 Konformansi aturan

| Metrik | Hasil | Arti |
|---|---:|---|
| Matriks + nilai batas + data sensor parsial | **22/22 (100%)** | Semua output sesuai tabel aturan yang ditetapkan |
| Deteksi switch (`target != mode aktif`) | **66/66 (100%)** | 22 kasus × 3 mode aktif; semua benar |

Cakupan 22 kasus: 9 kombinasi matriks 3×3, 8 nilai tepat/di sekitar batas (`2,0`, `4,0` Mbps; `50,0`, `65,0` dB), dan 5 kondisi sensor parsial/tidak lengkap.

### 4.2 Latensi komputasi engine

Pengukuran 20.000 pemanggilan `recommend()` (setelah 1.000 pemanggilan pemanasan):

| Metrik | Latensi |
|---|---:|
| Rata-rata | 9,89 µs |
| Median | 9,40 µs |
| P95 | 13,00 µs |
| Minimum | 7,30 µs |
| Maksimum | 74,30 µs |

**Interpretasi:** angka ini adalah waktu hitung fungsi keputusan saja. Ini **bukan** latensi end-to-end. Latensi end-to-end akan bertambah oleh pembacaan sensor (`navigator.connection.downlink` / speed test / sampling mic Web Audio), request jaringan, query DB, generasi jawaban Qwen, TTS/avatar, dan render UI.

## 5. Bukti pengujian yang masih perlu dilengkapi (manual/integrasi)

Pengujian berikut belum memiliki log otomatis di repo dan perlu dicatat saat demo/uji:

| Item | Status | Bukti yang perlu disimpan |
|---|---|---|
| Pembacaan bandwidth browser (`navigator.connection.downlink`) | Perlu bukti uji | Screenshot/log nilai Mbps + kelas bandwidth |
| Pengukuran kebisingan mic (Web Audio API, dB) | Perlu bukti uji | Screenshot/log nilai dB + kelas noise |
| Speed test backend (`speedtest-cli`/endpoint cache) | Perlu bukti uji | Output endpoint/log hasil Mbps |
| Alur `/recommend` end-to-end (sensor → rekomendasi → UI) | Perlu bukti uji | Screenshot request/response atau rekaman layar |
| Inisiatif pindah modalitas otomatis saat kondisi berubah | Perlu bukti uji | Rekaman/screenshot sebelum-sesudah + nilai sensor |
| "Bantu pilih mode" (jalur manual/fallback) | Perlu bukti uji | Screenshot alur pertanyaan dan hasil |

## 6. Usability testing

### 6.1 Status hasil

Usability testing dengan responden **belum dijalankan** (`n=0`). Karena itu belum ada data yang dapat dilaporkan untuk:

- skor SUS,
- task success rate,
- waktu penyelesaian tugas,
- tingkat penerimaan/penolakan rekomendasi oleh pengguna,
- preferensi pengguna.

Tidak ada angka usability yang diisi sebagai placeholder palsu.

### 6.2 Desain uji yang disiapkan

Instrumen dan protokol tersedia di `evaluation/usability/`:

- `evaluation/usability/README.md` — protokol.
- `evaluation/usability/instrumen.md` — instrumen.
- `evaluation/usability/tasks.csv` — tugas.
- `evaluation/usability/questionnaire.csv` — kuesioner SUS.
- `evaluation/usability/sessions_template.csv` — template sesi.
- `evaluation/usability/consent_template.md` — consent.
- `evaluation/usability/analyze_usability.py` — analisis (stdlib).

Rencana minimum (sesuaikan dengan persetujuan dosen):

| Item | Target |
|---|---|
| Responden | ≥ 5 pengguna (bukan peneliti sebagai data utama) |
| Sesi | 1 sesi per responden, tugas setara |
| Metrik | SUS, task success, waktu tugas, error/confusion, accept/reject rekomendasi |
| Data | Disimpan lokal (CSV), dianonimkan; jangan commit data pribadi |

### 6.3 Tabel hasil (menunggu data nyata)

| Kondisi / Metrik | Nilai |
|---|---|
| Jumlah responden | Belum ada (n=0) |
| Task success rate | Belum ada |
| Rata-rata waktu tugas | Belum ada |
| Skor SUS rata-rata | Belum ada |
| Rekomendasi diterima/ditolak | Belum ada |
| Temuan kualitatif utama | Belum ada |

Setelah data nyata tersedia, jalankan:

```powershell
cd evaluation/usability
..\..\disiai-backend\.venv\Scripts\python.exe analyze_usability.py --data-dir data --output-dir results
```

Masukkan hanya angka yang dihasilkan dari data aktual.

## 7. Batasan pelaporan

- Akurasi 100% pada bagian 3–4 adalah **konformansi terhadap aturan yang didefinisikan**, bukan akurasi empiris terhadap preferensi manusia.
- Latensi pada bagian 4.2 adalah **latensi komputasi engine lokal**, bukan latensi end-to-end sistem.
- Uji 9 skenario menggunakan nilai sensor yang diberikan langsung; belum membuktikan akurasi pembacaan sensor fisik (mic dB SPL terkalibrasi / speed test nyata).
- Belum ada data usability responden; klaim usability tidak boleh dibuat sebelum pengujian dijalankan.
- Hasil benchmark berasal dari satu mesin lokal (Windows 11, Python 3.12.3) dan dapat berbeda pada lingkungan lain.

## 8. Referensi bukti

- `evaluation/results/sensor_scenarios_latest.md` — bukti 9 skenario penggunaan.
- `evaluation/results/sensor_scenarios_latest.json` — data mentah 9 skenario.
- `evaluation/results/sensor_matrix_latest.md` — benchmark 22 kasus + latensi.
- `evaluation/results/sensor_matrix_latest.json` — data mentah benchmark.
- `evaluation/run_sensor_benchmark.py` — skrip benchmark.
- `disiai-backend/engine.py` — implementasi aturan mutlak bandwidth × kebisingan.
- `evaluation/usability/` — protokol dan instrumen usability testing.
