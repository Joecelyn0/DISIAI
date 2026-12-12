# Presentasi DISIAI (Proyek Individu)

Deck 16:9 untuk presentasi Proyek Individu. Sebelas slide, bahasa Indonesia,
memakai fakta dan angka dari repo ini. Semua teks bisa diedit langsung di
PowerPoint; tidak ada slide yang berupa gambar.

## Berkas

| Berkas | Isi |
|---|---|
| `disiai-proyek-individu.pptx` | Deck sumber, 16:9 (13,333 x 7,5 in), 11 slide + catatan pembicara |
| `disiai-proyek-individu.pdf` | Ekspor PDF untuk cadangan saat presentasi |
| `../../scripts/build_presentation.py` | Skrip pembangun deck (python-pptx) |

Tangkapan layar diambil dari `docs/poster/assets/ui-*.png`, yaitu frame asli
prototipe dari `docs/demo/demo-disiai-slideshow.mp4`. Percakapan pada layar
adalah **data sintetis**, bukan data responden.

## Isi slide

| # | Slide | Pesan utama |
|---|---|---|
| 1 | Cover | Identitas proyek dan satu kalimat: rekomendasi adaptif, keputusan tetap pada pengguna |
| 2 | Latar belakang | Satu mode chat tidak cocok untuk semua situasi (menyetir, ruang publik, butuh kehadiran) |
| 3 | Tujuan dan ruang lingkup | Tiga tujuan; batas eksplisit: auto-switch hanya setelah ambang dan dapat di-undo, tanpa RAG/fine-tuning, avatar belum real-time |
| 4 | Solusi | Tiga modalitas dan alur HITL, dengan eksepsi auto-switch berbatas: rekomendasi → terima/tolak → eksekusi + log |
| 5 | Arsitektur dan tech stack | FastAPI sebagai backend + middleware, Qwen hanya untuk ekstraksi/penulisan, rule engine penentu modalitas |
| 6 | Alur pengguna | Tujuh langkah dari pesan sampai `evaluation_log`, termasuk catatan chat biasa |
| 7 | Decision engine | Aturan skor per modalitas, aturan khusus, dan contoh nyata dari run evaluasi |
| 8 | Antarmuka | Tiga keadaan UI: rekomendasi suara, avatar, dan mode teks |
| 9 | Hasil evaluasi | 15/15 routing (in-sample), 18/18 HITL tercatat, 3/3 kasus eskalasi, 11,96 detik rata-rata `/recommend` |
| 10 | Batasan dan rencana | In-sample, avatar mock, usability belum dijalankan, kualitas jawaban dan classifier kepuasan belum dievaluasi |
| 11 | Kesimpulan | Tiga hal yang bisa dibawa pulang + identitas penutup |

Setiap slide punya **catatan pembicara** (View → Notes Page) berisi kalimat
kunci yang bisa langsung diucapkan.

## Sumber angka

Semua angka di slide 9 dan 10 berasal dari run
`2026-12-02T14:45:09+00:00` (`evaluation/results/latest.json`):

- Routing 15/15 — 15 skenario berlabel, **in-sample**.
- HITL dan log 18/18 — jalur rekomendasi normal; accept 13/18, 5 penolakan memang dirancang.
- Eskalasi otomatis 3/3 kasus (fallback leksikon, `evaluation/results/escalation_latest.json`), terpisah dari run utama.
- `/recommend` rata-rata 11,96 detik, median 11,72 detik, p95 17,14 detik.
- Baseline: tanpa switch 2/15 (13,3%); satu modalitas 5/15 (33,3%).

Jangan mengubah label "in-sample" menjadi klaim generalisasi. Usability
testing belum dijalankan, jadi deck tidak memuat angka usability.

## Placeholder yang harus diganti

Cari tanda `[` di `scripts/build_presentation.py`, lalu bangun ulang:

- `[Nama Mahasiswa]`, `[NIM]`, `[Program Studi]` (cover dan slide penutup)
- `[Nama Dosen Pembimbing]`
- `[Nama Universitas]`, nama fakultas bila berbeda
- Tahun pada cover dan penutup bila bukan 2026

## Bangun ulang

Butuh Python 3 dan `python-pptx`:

```powershell
python -m pip install python-pptx
python scripts/build_presentation.py
```

Ekspor PDF (butuh Microsoft PowerPoint terpasang):

```powershell
$ppt = New-Object -ComObject PowerPoint.Application
$pres = $ppt.Presentations.Open("$PWD\docs\presentation\disiai-proyek-individu.pptx", $true, $false, $false)
$pres.SaveAs("$PWD\docs\presentation\disiai-proyek-individu.pdf", 32)
$pres.Close(); $ppt.Quit()
```

Tanpa PowerPoint, buka PPTX di LibreOffice Impress lalu **File → Export as →
Export as PDF**.

## Catatan gaya

- Palet sama dengan poster: latar `#f3faff`, biru `#3477c6`, navy `#214d81`,
  tinta `#181d49`, aksen oranye `#ffb400`.
- Font: **Segoe UI** (aman di Windows dan Office). Poster memakai Montserrat +
  Poppins; bila ingin sama persis, pasang font itu lalu ganti konstanta `FONT`
  di skrip.
- Ukuran judul 29 pt, isi 10–12,5 pt, angka besar 30 pt. Sudah dicek agar tidak
  meluber dari kotak pada ukuran 16:9.
