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
- Rekomendasi tidak pernah dieksekusi otomatis. Slide 9–10 menunjukkan
  penolakan (`reject`) yang tidak mengubah modalitas.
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
