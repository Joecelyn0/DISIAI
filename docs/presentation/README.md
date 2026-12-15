# Presentasi DISIAI (Proyek Individu)

Deck 16:9 untuk presentasi Proyek Individu. Sebelas slide, bahasa Indonesia,
mengikuti versi aktif proyek: **rekomendasi modalitas berbasis sensor bandwidth
(Mbps) dan kebisingan (dB)** dengan konfirmasi pengguna (HITL).

## Berkas

| Berkas | Isi |
|---|---|
| `disiai-proyek-individu.pptx` | Deck sumber, 16:9 (13,333 x 7,5 in), 11 slide + catatan pembicara |
| `disiai-proyek-individu.pdf` | Ekspor PDF untuk cadangan saat presentasi |
| `../../scripts/build_presentation.py` | Skrip pembangun deck (python-pptx) |

Tangkapan layar diambil dari `docs/poster/assets/ui-*.png` (frame prototipe).
Percakapan pada layar adalah **data sintetis**, bukan data responden.

## Isi slide (versi sensor)

| # | Slide | Pesan utama |
|---|---|---|
| 1 | Cover | Identitas proyek: rekomendasi berbasis bandwidth+kebisingan, keputusan tetap pada pengguna |
| 2 | Latar belakang | Ketidakcocokan modalitas dipengaruhi kondisi jaringan/lingkungan |
| 3 | Tujuan dan ruang lingkup | Sensor BW+noise, aturan mutlak + HITL, bukti uji; batasan jelas |
| 4 | Solusi | Tiga modalitas + alur baca sensor -> rekomendasi -> konfirmasi -> eksekusi |
| 5 | Arsitektur dan tech stack | Frontend sensor, FastAPI, rule engine BWxnoise, Qwen hanya untuk jawaban |
| 6 | Alur pengguna | Dari pembacaan sensor sampai log; inisiatif tetap menunggu konfirmasi |
| 7 | Decision engine | Aturan mutlak BW/noise + contoh keputusan |
| 8 | Antarmuka | Contoh kartu rekomendasi/antarmuka prototipe |
| 9 | Hasil evaluasi | 9/9 skenario, 27/27 deteksi switching, 9,89 us latensi engine (engine-only) |
| 10 | Batasan dan rencana | Konformansi aturan != akurasi sensor fisik/usability; end-to-end & usability belum |
| 11 | Kesimpulan | Aturan sensor berjalan, HITL tetap, bukti+batasan terdokumentasi |

Setiap slide punya **catatan pembicara** (View -> Notes).

## Sumber angka

Angka diambil dari bukti yang benar-benar dijalankan:

- Uji 9 skenario penggunaan (15 Des 2026): **9/9 lulus**, **27/27** deteksi switching sesuai.
  Sumber: `evaluation/results/sensor_scenarios_latest.md`.
- Benchmark engine (13 Des 2026, engine-only): **22/22** konformansi, **66/66** deteksi switch,
  latensi rata-rata **9,89 us** (median 9,40 us, P95 13,00 us, 20.000 pemanggilan).
  Sumber: `evaluation/results/sensor_matrix_latest.md`.
- Usability testing: **belum dijalankan (n=0)**.

Jangan mengubah angka konformansi menjadi klaim akurasi sensor fisik, akurasi pengguna, atau latensi end-to-end.

## Placeholder yang harus diganti

Cari tanda `[` di `scripts/build_presentation.py`, lalu bangun ulang:

- `[Nama Mahasiswa]`, `[NIM]`, `[Program Studi]`
- `[Nama Dosen Pembimbing]`
- `[Nama Universitas]`
- Tahun bila bukan 2026

## Bangun ulang

```powershell
python -m pip install python-pptx
python scripts/build_presentation.py
```

Ekspor PDF (PowerPoint terpasang):

```powershell
$ppt = New-Object -ComObject PowerPoint.Application
$pres = $ppt.Presentations.Open("$PWD\docs\presentation\disiai-proyek-individu.pptx", $true, $false, $false)
$pres.SaveAs("$PWD\docs\presentation\disiai-proyek-individu.pdf", 32)
$pres.Close(); $ppt.Quit()
```
