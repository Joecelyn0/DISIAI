# DISIAI — Prototipe Skripsi

Middleware adaptive multimodal routing untuk **Text / Voice / Avatar** dengan
human-in-the-loop (HITL). Frontend adalah demo pembuktian engine; fokus utama
penelitian ada di ekstraksi konteks, rule engine, switch detection, dan
`evaluation_log`.

## Struktur

```
DISIAI/
├── disiai-backend/     # FastAPI: /recommend, /confirm, /evaluations, ...
├── disiai-frontend/    # Next.js clone + halaman demo /disiai via proxy same-origin
└── evaluation/         # Tahap 5: 18 skenario + runner metrik + laporan
```

## Menjalankan

Backend:

```powershell
cd disiai-backend
.\.venv\Scripts\python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

Frontend (terminal lain):

```powershell
cd disiai-frontend
corepack pnpm dev
```

Buka `http://localhost:3000/disiai`.

## Demo video

Slideshow 1920×1080 dari 9 tangkapan layar alur nyata: `docs/demo/README.md`.
Panduan rekaman layar penuh dengan narasi dan gerakan kursor:
`docs/demo-video.md`.

## Presentasi

Deck 16:9 sebelas slide untuk presentasi Proyek Individu (PowerPoint + PDF,
dilengkapi catatan pembicara): `docs/presentation/README.md`. Sumbernya
`scripts/build_presentation.py`, bisa dibangun ulang setelah identitas diisi.

## Alur inti

1. `POST /recommend` mengekstrak `intent`, `urgency`, `situation`
   (`private | public | hands_free | unknown`), `historical_preference`, dan
   `bandwidth`, lalu mengembalikan
   `recommended_modality`, `reason`, `confidence`, `modality_switch_detected`,
   `from_modality`, dan `to_modality`.
2. Pada jalur normal, backend **tidak** menjalankan perpindahan modalitas pada
   tahap ini; eksepsi auto-switch dijelaskan di langkah 5.
3. `POST /confirm` dengan `accept` atau `reject` baru mengeksekusi dispatch
   handler dan menulis `evaluation_log`.
4. Di tengah percakapan, tombol mode memanggil `POST /switch/request`; mode baru
   belum aktif sampai `POST /switch/confirm` menerima `accept`. Permintaan
   eksplisit di prompt (mis. "pindah ke voice") memakai hard override sehingga
   rekomendasi mengikuti permintaan user, tetapi eksekusinya tetap lewat HITL.
5. Setiap pesan baru dinilai terhadap jawaban sebelumnya. Setelah **5 respons
   berturut-turut tidak memuaskan**, sistem otomatis naik satu tingkat
   (`text → voice → avatar`), memberi notifikasi, mencatat alasan ke
   `evaluation_log`, dan menyediakan `POST /interaction/undo`. Ini adalah
   eksepsi HITL yang disengaja, bukan jalur default.
6. `GET /evaluations` dipakai runner Tahap 5 untuk mengambil
   `switching_latency_ms` dan keputusan user.

Diagram mekanisme switch dan alur sistem: `DIAGRAMS.md` (sumber Mermaid).
Ringkasan teknis untuk konsultasi bimbingan, lengkap dengan diagram, tabel
bobot, contoh hitung, dan usulan revisi switching: `docs/ringkasan-teknis.md`
(PDF: `docs/ringkasan-teknis.pdf`). Model skor formal: `docs/decision-engine.md`.
Daftar variabel konteks dan skenario penggunaan: `docs/variabel-konteks.md`.
Penjelasan sumber input/output dan tanya-jawab bimbingan:
`docs/sistem-detail.md`. Kebutuhan produk revisi 2: `docs/prd.md`. Arsitektur
dan tabel perbandingan tools: `docs/arsitektur.md`.

## Evaluasi Tahap 5

```powershell
python evaluation/run_evaluation.py
python evaluation/run_evaluation.py --use-llm false      # baseline deterministik
python evaluation/run_escalation.py --use-llm false      # jalur eskalasi
```

Hasil terbaru: `evaluation/results/latest.md` dan `latest.json`.
Pada 15 skenario ber-label, engine mencapai 100% akurasi rekomendasi dan switch
dengan HITL 18/18 serta `evaluation_log` 18/18. Angka ini berasal dari run
2 Desember 2026 (jalur rekomendasi, sebelum classifier kepuasan aktif penuh).
Sebagai pembanding, sistem statis (tanpa switch) hanya benar 13,3% dan sistem
satu-modalitas 33,3%.

Jalur eskalasi diuji terpisah: **3/3 kasus lulus** (auto-switch pada turn 5,
streak direset oleh kepuasan, negasi melewati voice). Hasil:
`evaluation/results/escalation_latest.md`. Metodologi, perbandingan tiga run,
dan definisi metrik: `evaluation/README.md`. Data performa lengkap dan desain
usability testing: `docs/performa-usability.md`. Instrumen dan skrip analisis
usability: `evaluation/usability/`.

Unit test deterministik:

```powershell
cd disiai-backend
.\.venv\Scripts\python -m unittest discover -s tests -v
```

## Catatan scope

- Model utama: Qwen 2.5 3B via Ollama (`qwen2.5:3b-instruct`).
- Kredensial hanya dibaca server dari `.env`; tidak pernah dikirim ke browser
  atau disimpan di hasil evaluasi.
- Video avatar saat ini berupa mock on-demand. SadTalker/real-time video call
  masuk scope lanjutan.
- "Switching otomatis" punya dua lapis: rekomendasi otomatis dengan HITL, dan
  eskalasi otomatis setelah 5 respons tidak memuaskan (tercatat dan dapat
  diurungkan). Lihat `docs/decision-engine.md` bagian 1 dan 5.7.
