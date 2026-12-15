# Bukti Uji Skenario Penggunaan (Bandwidth x Kebisingan)

- Waktu uji: `2026-12-15T07:58:57+07:00` (UTC+07:00)
- Ruang lingkup: Uji konformansi 9 skenario penggunaan (bandwidth x kebisingan) pada engine deterministik; nilai sensor diberikan langsung (bukan pengukuran mikrofoni/speedtest nyata).
- Hasil: **9/9 lulus** (100.0%)
- Deteksi switching (target != mode aktif, 3 mode x 9 skenario): **27/27 sesuai**

## Tabel hasil uji

| No | Skenario | Bandwidth | Kebisingan | Hasil diharapkan | Hasil uji | Status | Rule | Alasan ringkas |
|---:|---|---:|---:|---|---|---|---|---|
| 1 | Koneksi lambat, tempat tenang | 1.5 Mbps | 42 dB | Text | Text | Lulus | `text_low_bandwidth` | Bandwidth <=2,0 Mbps adalah kondisi mutlak Text |
| 2 | Koneksi lambat, tempat sedang | 1.5 Mbps | 58 dB | Text | Text | Lulus | `text_low_bandwidth` | Bandwidth <=2,0 Mbps adalah kondisi mutlak Text |
| 3 | Koneksi lambat, tempat bising | 1.5 Mbps | 74 dB | Text | Text | Lulus | `text_low_bw_and_high_noise` | Bandwidth lambat dan kebisingan tinggi (mutlak Text) |
| 4 | Koneksi sedang, tempat tenang | 3 Mbps | 42 dB | Voice | Voice | Lulus | `voice_balanced` | Bukan kondisi Text atau Avatar |
| 5 | Koneksi sedang, tempat sedang | 3 Mbps | 58 dB | Voice | Voice | Lulus | `voice_balanced` | Kombinasi terukur selain kondisi mutlak |
| 6 | Koneksi sedang, tempat bising | 3 Mbps | 74 dB | Text | Text | Lulus | `text_high_noise` | Kebisingan >65,0 dB adalah kondisi mutlak Text |
| 7 | Koneksi cepat, tempat tenang | 8 Mbps | 42 dB | Avatar | Avatar | Lulus | `avatar_fast_bw_quiet` | Bandwidth >4,0 Mbps dan kebisingan <=50,0 dB |
| 8 | Koneksi cepat, tempat sedang | 8 Mbps | 58 dB | Voice | Voice | Lulus | `voice_balanced` | Tidak memenuhi syarat lingkungan untuk Avatar |
| 9 | Koneksi cepat, tempat bising | 8 Mbps | 74 dB | Text | Text | Lulus | `text_high_noise` | Kebisingan >65,0 dB adalah kondisi mutlak Text |

## Bukti detail engine

| ID | Input (Mbps,dB) | Output | Confidence | Scores (text/voice/avatar) | Deteksi switch dari text | dari voice | dari avatar |
|---|---|---|---:|---|---|---|---|
| S1 | (1.5, 42) | text | 1.0 | 1/0/0 | False | True | True |
| S2 | (1.5, 58) | text | 1.0 | 1/0/0 | False | True | True |
| S3 | (1.5, 74) | text | 1.0 | 1/0/0 | False | True | True |
| S4 | (3, 42) | voice | 1.0 | 0/1/0 | True | False | True |
| S5 | (3, 58) | voice | 1.0 | 0/1/0 | True | False | True |
| S6 | (3, 74) | text | 1.0 | 1/0/0 | False | True | True |
| S7 | (8, 42) | avatar | 1.0 | 0/0/1 | True | True | False |
| S8 | (8, 58) | voice | 1.0 | 0/1/0 | True | False | True |
| S9 | (8, 74) | text | 1.0 | 1/0/0 | False | True | True |

## Catatan

- Uji ini membuktikan konformansi logika `engine.recommend()` terhadap tabel aturan mutlak bandwidth/kebisingan.
- Uji ini **bukan** pengukuran akurasi sensor mikrofon/Web Audio API, bukan speed test nyata, dan bukan latensi end-to-end.
- Bukti end-to-end (pembacaan sensor browser/backend -> `/recommend` -> UI rekomendasi/switch) perlu dicatat terpisah sebagai uji manual/integrasi.
