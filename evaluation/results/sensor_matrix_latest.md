# Benchmark Mesin Sensor DISIAI

- Waktu pengukuran: `2026-12-15T07:58:55+07:00` (UTC+07:00)
- Python: `3.12.3`
- Platform: `Windows-11-10.0.26200-SP0`
- Ruang lingkup: engine-only; no sensors, network, HTTP, database, LLM answer generation, or UI.

## Kesesuaian aturan

- Matriks + batas + data sensor parsial: **22/22** (100.0%).
- Deteksi apakah rekomendasi berbeda dari mode aktif: **66/66** (100.0%).
- Angka ini mengukur kesesuaian terhadap tabel aturan yang ditentukan, bukan akurasi empiris terhadap label pengguna.

## Latensi komputasi engine

Pengukuran `20,000` pemanggilan `recommend()` pada objek sensor yang sudah tersedia:

| Metrik | Latensi (µs) |
|---|---:|
| Rata-rata | 28.61 |
| Median | 19.20 |
| P95 | 49.00 |
| Minimum | 15.00 |
| Maksimum | 1558.50 |

Latensi ini hanya waktu komputasi aturan. Pengukuran tidak mencakup izin/sampling mikrofon, speed test, request HTTP, database, generasi jawaban Qwen, TTS, atau tampilan UI.

## Per kasus

| Kasus | Bandwidth (Mbps) | Noise (dB) | Target | Aktual | Lulus |
|---|---:|---:|---|---|---|
| matrix_slow_quiet | 1.5 | 42 | text | text | Ya |
| matrix_slow_moderate | 1.5 | 58 | text | text | Ya |
| matrix_slow_noisy | 1.5 | 74 | text | text | Ya |
| matrix_medium_quiet | 3 | 42 | voice | voice | Ya |
| matrix_medium_moderate | 3 | 58 | voice | voice | Ya |
| matrix_medium_noisy | 3 | 74 | text | text | Ya |
| matrix_fast_quiet | 8 | 42 | avatar | avatar | Ya |
| matrix_fast_moderate | 8 | 58 | voice | voice | Ya |
| matrix_fast_noisy | 8 | 74 | text | text | Ya |
| bw_2_00 | 2 | 58 | text | text | Ya |
| bw_2_01 | 2.0001 | 58 | voice | voice | Ya |
| bw_4_00 | 4 | 42 | voice | voice | Ya |
| bw_4_01 | 4.0001 | 42 | avatar | avatar | Ya |
| noise_50_00 | 3 | 50 | voice | voice | Ya |
| noise_50_01 | 3 | 50.0001 | voice | voice | Ya |
| noise_65_00 | 3 | 65 | voice | voice | Ya |
| noise_65_01 | 3 | 65.0001 | text | text | Ya |
| partial_low_bw | 1.5 | — | text | text | Ya |
| partial_noisy | — | 74 | text | text | Ya |
| partial_fast_bw | 8 | — | text | text | Ya |
| partial_moderate_noise | — | 58 | text | text | Ya |
| both_unknown | — | — | text | text | Ya |

> Gunakan hasil ini sebagai uji konformansi prototipe. Jangan menyebutnya validasi usability atau akurasi generalisasi.
