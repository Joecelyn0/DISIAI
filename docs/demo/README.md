# Demo Video DISIAI

`demo-disiai-slideshow.mp4` — slideshow 1920×1080, 30 fps, sekitar 60 detik,
tanpa narasi. Video ini disusun dari **9 tangkapan layar asli** prototipe yang
berjalan, bukan animasi konsep dan bukan UI palsu. Ukuran file sekitar 4,1 MB.

## Isi video

| Slide | Isi |
|---|---|
| 1 | Judul dan ringkasan singkat |
| 2 | Mulai percakapan dan memilih mode awal |
| 3 | Wizard konteks menghasilkan rekomendasi teks |
| 4 | Mode teks menjawab pesan teknis |
| 5 | Deteksi perpindahan teks → suara (HITL) |
| 6 | Suara setelah pengguna menyetujui |
| 7 | Rekomendasi avatar untuk simulasi wawancara (HITL) |
| 8 | Avatar mock on-demand setelah disetujui |
| 9 | Pengguna menolak rekomendasi suara |
| 10 | Tetap di mode aktif; penolakan tercatat |
| 11 | Ringkasan hasil evaluasi 18 skenario |
| 12 | Keterbatasan dan penutup |

Setiap slide punya panel kanan yang menjelaskan konteks, keputusan HITL, dan
batasan yang relevan. Angka pada slide 11 berasal dari
`evaluation/results/latest.md` (run 2 Desember 2026).

## Batasan yang harus disebut

- Avatar masih **mock on-demand**, bukan video call real-time atau SadTalker
  penuh. Slide 8 menyebutkan ini secara eksplisit.
- Jalur rekomendasi tidak dieksekusi otomatis; slide 9–10 menunjukkan
  penolakan (`reject`) yang tidak mengubah modalitas. Auto-switch hanya ada di
  jalur eskalasi setelah 5 respons tidak memuaskan, dan tidak ditampilkan di
  slideshow ini.
- Metrik performa masih **in-sample** (15 skenario berlabel). Usability testing
  dengan pengguna belum dijalankan.
- Slideshow ini bukan rekaman interaksi kontinu. Untuk video dengan narasi,
  gerakan kursor, dan audio asli, ikuti `docs/demo-video.md`.

## Build ulang

Prasyarat (di luar dependensi aplikasi):

```powershell
python -m venv C:\Users\<nama>\AppData\Local\Temp\opencode\video-venv
& C:\Users\<nama>\AppData\Local\Temp\opencode\video-venv\Scripts\python.exe `
  -m pip install pillow imageio imageio-ffmpeg
```

Siapkan folder berisi screenshot berurutan `01.jpeg` … `09.jpeg`, lalu:

```powershell
python scripts/build_demo_video.py `
  --shots <folder-screenshot> `
  --out docs/demo/demo-disiai-slideshow.mp4 `
  --still-dir <folder-still-opsional>
```

Screenshot tidak disimpan di repo. Isinya percakapan sintetis dari prototipe;
jangan memakai tangkapan layar yang memuat data pribadi, riwayat chat nyata,
atau kredensial.

## Segmen hasil evaluasi (2:05–2:35)

Aset 30 detik untuk sisipan segmen hasil pengujian pada video 3 menit:

| Berkas | Isi |
|---|---|
| `results-segment-2m05-2m35.mp4` | 1920×1080, 30 fps, 30,0 dtk, dengan narasi Bahasa Indonesia |
| `results-segment-2m05-2m35-silent.mp4` | Visual sama, tanpa audio — untuk voice-over sendiri |
| `results-segment-preview.png` | Contact sheet 6 frame untuk cek cepat |

Alur visual:

| Waktu | Isi |
|---|---|
| 0–7 dtk | **15/15** rekomendasi sesuai skenario uji + ring 100%, label *in-sample* |
| 7–12 dtk | **18/18** keputusan HITL tercatat (grid 18 titik), 13 diterima · 5 ditolak |
| 12–16 dtk | Latensi `/recommend` **11,96 dtk**; median 11,72 · p95 17,14 · maks 19,96 |
| 16–23 dtk | Baseline: tanpa switch 13,3%, satu modalitas 33,3%, DISIAI 100% |
| 23–30 dtk | Potongan poster A4 + tiga tangkapan layar prototipe + catatan keterbatasan |

Narasi memakai kalimat naskah sebagai pembuka, lalu tiga kalimat fakta dari
`evaluation/results/latest.json` agar segmen 30 detik tidak kosong:

1. “Hasil pengujian awal: lima belas dari lima belas rekomendasi sesuai skenario uji.”
2. “Delapan belas dari delapan belas keputusan tercatat.”
3. “Rata-rata rekomendasi memakan sekitar dua belas detik.”
4. “Sebagai pembanding, sistem tanpa perpindahan hanya benar tiga belas koma tiga persen.”
5. “Angka ini masih uji awal, bukan generalisasi.”

Angka 100% tetap **in-sample** (15 skenario berlabel). Jangan menghapus label itu
atau mengubahnya menjadi klaim generalisasi. Usability testing belum dijalankan,
jadi segmen ini tidak memuat angka usability. Tangkapan layar memakai percakapan
sintetis, bukan data responden.

Build ulang:

```powershell
python -m pip install pillow numpy edge-tts imageio-ffmpeg
python scripts/build_results_clip.py
```

Edge-TTS butuh internet. Untuk visual tanpa narasi saja:

```powershell
python scripts/build_results_clip.py --no-voice
```

Sumber visual: `docs/poster/poster-a4.png` dan
`docs/poster/assets/ui-voice.png`, `ui-avatar.png`, `ui-text.png`. Palet dan font
(Montserrat + Poppins) sama dengan poster.

## Catatan git

File MP4 (sekitar 4 MB) ikut disimpan sebagai artefak demo. Jika repo perlu
lebih ringan, keluarkan video dari git dan lampirkan terpisah saat presentasi;
script dan dokumentasi ini tetap dipertahankan.

Screenshot mentah tidak disimpan di repo. Isinya percakapan sintetis dari
prototipe; jangan memakai tangkapan layar yang memuat data pribadi, riwayat chat
nyata, atau kredensial.

## Verifikasi cepat

```powershell
# durasi, codec, resolusi
ffmpeg -i docs/demo/demo-disiai-slideshow.mp4
```

Jika `ffmpeg` tidak ada di PATH, gunakan binary dari paket `imageio-ffmpeg`:

```powershell
& <video-venv>\Lib\site-packages\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-*.exe `
  -i docs/demo/demo-disiai-slideshow.mp4
```
