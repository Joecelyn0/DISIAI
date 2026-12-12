# Panduan Video Demo DISIAI

Dokumen ini berisi shot list, naskah narasi, prompt demo, dan checklist rekaman
untuk video demo prototipe. Rekaman dilakukan di mesin yang menjalankan
backend + frontend; video bukan animasi konsep.

> **Versi cepat (sudah dibuat):** `docs/demo/demo-disiai-slideshow.mp4` adalah
> slideshow otomatis dari 9 tangkapan layar prototipe, tanpa narasi. Lihat
> `docs/demo/README.md`. Panduan di bawah untuk rekaman layar penuh dengan
> narasi dan gerakan kursor.

## 1. Tujuan dan batasan

- Durasi target: **2–3 menit**, resolusi 1920×1080, 30 fps.
- Isi: alur nyata input → ekstraksi konteks → rekomendasi → HITL → output.
- Tunjukkan ketiga mode: teks, suara, avatar.
- Tunjukkan satu penolakan (`reject`) agar HITL terlihat.
- **Avatar masih mock on-demand.** Sebutkan di narasi; jangan diklaim sebagai
  video call real-time atau SadTalker penuh.
- Jangan tampilkan data pribadi, riwayat chat nyata, atau kredensial.
- Untuk skripsi, rekaman layar asli lebih kuat daripada video AI generatif.

## 2. Alat

| Kebutuhan | Pilihan |
|---|---|
| Rekaman layar | Xbox Game Bar (`Win+G`), PowerPoint Record, OBS |
| Mikrofon | Mic laptop/headset; tes 10 detik sebelum rekaman |
| Editing | Clipchamp (bawaan Windows), PowerPoint, CapCut |
| Timer | Stopwatch HP untuk durasi tiap segmen |

## 3. Persiapan sebelum rekaman

1. Jalankan backend dan frontend:
   ```powershell
   cd disiai-backend
   .\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
   ```
   ```powershell
   cd disiai-frontend
   corepack pnpm dev
   ```
2. Buka `http://localhost:3000/disiai`.
3. Tes ketiga mode sampai keluar respons. Pastikan mikrofon diizinkan.
4. Mulai percakapan baru agar layar bersih. Riwayat `eval-*`/`probe-*` sudah
   disembunyikan, tetapi percakapan demo lama tetap bisa terlihat.
5. Set resolusi 1920×1080, zoom browser 100–110%.
6. Nyalakan Focus Assist / matikan notifikasi.
7. Tutup tab pribadi dan bookmark yang sensitif.
8. Siapkan prompt demo di bawah; bisa ditempel dari Notepad agar cepat.

## 4. Shot list

| Waktu | Visual | Aksi | Poin narasi |
|---|---|---|---|
| 0:00–0:10 | Judul + logo | — | Nama, tujuan, “prototipe skripsi” |
| 0:10–0:30 | `docs/system-flow.svg` | Sorot alur | Masalah: satu mode tidak cocok untuk semua konteks |
| 0:30–1:05 | Mode teks | Kirim prompt T01, tunjukkan kartu rekomendasi, klik **Setuju & pindah ke Teks** | Konteks teknis → teks; skor dan alasan terlihat |
| 1:05–1:40 | Mode suara | Kirim prompt V01, tunjukkan rekomendasi suara, klik setuju, audio diputar | Hands-free + mendesak → suara |
| 1:40–2:15 | Mode avatar | Kirim prompt A01, setujui rekomendasi avatar, video mock tampil | Interpersonal → avatar; sebut video masih mock |
| 2:15–2:35 | HITL reject | Kirim V04, klik **Tetap di Teks** | Rekomendasi jalur normal tidak dieksekusi tanpa persetujuan |
| 2:35–2:50 | Overlay angka | Tempel angka dari `evaluation/results/latest.md` dan `escalation_latest.md` | Akurasi 15/15, HITL 18/18, baseline 13,3%, eskalasi 3/3 |
| 2:50–3:00 | Penutup | — | Keterbatasan dan rencana usability testing |

Catatan teknis:

- `/recommend` memakan sekitar 8–20 detik dan `/confirm` sekitar 7–51 detik.
  Jangan menunggu diam di video; potong atau percepat 4× dengan caption
  “dipercepat, durasi asli … detik”.
- Jika autoplay audio/video diblokir browser, klik tombol play. Rekam dari awal
  segmen agar tidak terlihat seperti error.
- Klik perlahan; beri jeda 1 detik setelah klik agar editor mudah memotong.

## 5. Prompt demo

| Scene | Prompt yang diketik | Rekomendasi yang diharapkan | Tindakan |
|---|---|---|---|
| Teks | `Tolong analisis kode Python ini dan jelaskan error-nya` | Teks (tanpa switch) | Setuju |
| Suara | `Sibuk menyetir, segera jawab singkat` | Suara (switch text → voice) | Setuju |
| Avatar | `Simulasi wawancara kerja, saya ingin latihan` | Avatar (switch text → avatar) | Setuju |
| Reject | `Jam berapa rapatnya?` | Suara | **Tetap di Teks** |

Keempat prompt berasal dari `evaluation/scenarios.json` dan sudah terbukti
memicu rekomendasi yang diharapkan pada run evaluasi.

## 6. Naskah narasi

Sesuaikan gaya bahasa, tetapi pertahankan bagian yang menyebut mock dan HITL.

> **0:00** “DISIAI adalah prototipe middleware yang membantu memilih modalitas
> percakapan: teks, suara, atau avatar. Prototipe ini dibuat untuk skripsi saya.”
>
> **0:10** “Masalahnya, satu mode tidak cocok untuk semua situasi. Membaca teks
> nyaman saat mengerjakan tugas, tetapi berbahaya saat menyetir. Video avatar
> membantu simulasi wawancara, tetapi boros bandwidth. DISIAI mengekstrak
> konteks dari pesan, menghitung skor tiap mode, lalu memberikan rekomendasi.”
>
> **0:30** “Contoh pertama, saya minta analisis kode Python. Sistem mendeteksi
> konteks teknis dan memilih teks. Saya tetap harus menekan setuju; pada jalur
> rekomendasi, sistem tidak berpindah sendiri.”
>
> **1:05** “Contoh kedua, saya sedang menyetir dan butuh jawaban singkat.
> Sistem mendeteksi tangan tidak bebas dan urgensi tinggi, lalu merekomendasikan
> suara. Setelah saya setujui, jawaban dibacakan.”
>
> **1:40** “Contoh ketiga, saya ingin simulasi wawancara. Sistem mendeteksi
> kebutuhan interpersonal dan merekomendasikan avatar. Untuk prototipe ini,
> video avatar masih berupa mock on-demand, bukan video call real-time.”
>
> **2:15** “Rekomendasi tidak selalu harus diterima. Di contoh ini sistem
> menyarankan suara, tetapi saya memilih tetap di teks. Keputusan itu tetap
> dicatat, dan tidak ada perpindahan yang dieksekusi.”
>
> **2:35** “Pada evaluasi 15 skenario berlabel, rekomendasi modalitas dan deteksi
> switch mencapai 100 persen. HITL dipatuhi 18 dari 18. Sistem juga punya jalur
> eskalasi: setelah lima respons tidak memuaskan, sistem otomatis naik satu
> mode, mencatat alasannya, dan menyediakan tombol undo.”
>
> **2:50** “Keterbatasannya, evaluasi masih in-sample dengan 15 skenario, dan
> usability testing dengan pengguna belum dijalankan. Terima kasih.”

## 7. Checklist rekaman

- [ ] Backend dan frontend hidup; ketiga mode sudah dites.
- [ ] Resolusi 1080p, fps 30, cursor terlihat.
- [ ] Notifikasi mati; tidak ada tab/data pribadi.
- [ ] Mikrofon dites; tidak ada echo.
- [ ] Prompt demo sudah disiapkan.
- [ ] Rekam per segmen (judul, teks, suara, avatar, reject, penutup).
- [ ] Setiap segmen diberi jeda 1 detik sebelum dan sesudah aksi.
- [ ] Tidak ada dead air saat menunggu loading.
- [ ] Audio dan video avatar ikut terekam (bukan hanya layar diam).

## 8. Editing

1. Gabungkan segmen sesuai shot list.
2. Potong waktu tunggu; beri caption “dipercepat 4×” bila perlu.
3. Tambahkan lower-third: “Mode Teks”, “Rekomendasi: Suara”, “HITL: Terima”.
4. Tempel angka asli dari `evaluation/results/latest.md`; jangan mengarang.
5. Export MP4 H.264, 1080p, nama `demo-disiai-<tanggal>.mp4`.

## 9. Jika ingin video konsep tambahan

Video AI generatif boleh dipakai sebagai teaser pembuka, tetapi:

- beri label “ilustrasi konsep”, bukan rekaman prototipe;
- jangan memakai UI palsu untuk mengklaim fitur yang belum ada;
- tetap sertakan rekaman layar asli sebagai bukti utama.
