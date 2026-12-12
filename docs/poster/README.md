# Poster A4 DISIAI

Poster prototipe DISIAI, mengikuti gaya poster akademik: header dengan judul
besar dan tangkapan layar, satu paragraf latar belakang, dua kolom isi, pita
statistik, dan footer identitas.

## Berkas

| Berkas | Isi |
|---|---|
| `poster-a4.html` | Sumber poster (HTML + CSS, ukuran kanvas 2480 x 3508 px) |
| `poster-a4.png` | Hasil render A4 300 dpi (2480 x 3508 px) |
| `poster-a4.pdf` | PDF A4 vektor (595 x 842 pt), teks tetap tajam saat dicetak |
| `assets/ui-voice.png` | Tangkapan layar kartu rekomendasi suara |
| `assets/ui-avatar.png` | Tangkapan layar rekomendasi avatar |
| `assets/ui-text.png` | Tangkapan layar mode teks (cadangan) |
| `assets/fonts/` | Montserrat + Poppins (SIL Open Font License) |

## Ukuran dan cetak

- Kanvas: **2480 x 3508 px** = A4 (210 x 297 mm) pada **300 dpi**.
- PDF memakai `@page { size: 210mm 297mm; margin: 0 }` dan skala 0,32001 dari
  kanvas, jadi ukuran halaman tetap A4 dan teks tetap vektor.
- Saat mencetak dari PDF, pilih **Actual size / 100%**, bukan *Fit to page*.

## Sumber gambar

`assets/ui-*.png` adalah potongan **tangkapan layar asli** prototipe yang diambil
dari `docs/demo/demo-disiai-slideshow.mp4` (bukan mockup baru):

- `ui-voice.png` — frame detik ke-28 (rekomendasi Voice, keyakinan 95%,
  switch text → voice, status disetujui).
- `ui-avatar.png` — frame detik ke-38 (rekomendasi Avatar untuk simulasi
  wawancara).
- `ui-text.png` — frame detik ke-18 (mode teks, `evaluation_log` tersimpan).

Percakapan pada tangkapan layar adalah **data sintetis** untuk demo, bukan data
responden.

## Sumber angka

Angka pada pita statistik diambil dari run nyata
`2026-12-02T14:45:09+00:00` (`evaluation/results/latest.json`):

- Akurasi routing 15/15 — 15 skenario berlabel, **in-sample**.
- HITL dan log 18/18 — pada jalur rekomendasi normal. Auto-switch diuji
  terpisah: 3/3 kasus lulus dengan fallback leksikon (`evaluation/results/escalation_latest.json`).
- Rata-rata `/recommend` 11,96 detik (median 11,72 detik) — run sebelum revisi
  classifier kepuasan, jadi angka ini tidak mengukur latensi classifier baru.

Jangan mengubah label "in-sample" menjadi klaim generalisasi. Usability testing
belum dijalankan, jadi poster tidak memuat angka usability.

## Placeholder yang harus diganti

Cari tanda `[` di `poster-a4.html`:

- `[Nama Kampus]`, `[Nama Prodi]`
- `[Nama Peneliti]` (dua slot; hapus salah satu bila penulis tunggal)
- `[Nama Dosen Pembimbing]`
- Kode kelompok `B` di footer
- Kotak `LOGO` (kiri atas dan kanan bawah) — ganti dengan berkas logo kampus

Setelah mengganti, render ulang (lihat bawah).

## Render ulang

Butuh Google Chrome. Dari folder ini:

```powershell
$chrome = 'C:\Program Files\Google\Chrome\Application\chrome.exe'

# PNG 300 dpi
& $chrome --headless=new --disable-gpu --hide-scrollbars `
  --allow-file-access-from-files --force-device-scale-factor=1 `
  --window-size=2480,3508 --virtual-time-budget=5000 `
  --screenshot="$PWD\poster-a4.png" "file:///$($PWD.Path -replace '\\','/')/poster-a4.html"

# PDF A4 vektor
& $chrome --headless=new --disable-gpu --allow-file-access-from-files `
  --no-pdf-header-footer --virtual-time-budget=5000 `
  --print-to-pdf="$PWD\poster-a4.pdf" "file:///$($PWD.Path -replace '\\','/')/poster-a4.html"
```

`--allow-file-access-from-files` diperlukan agar font dan gambar lokal
termuat saat render dari `file://`.

## Catatan gaya

- Palet: latar `#f3faff`, biru `#3477c6`, navy `#214d81`, tinta `#181d49`,
  aksen oranye `#ffb400`.
- Judul dan label memakai Montserrat; isi memakai Poppins.
- Semua teks di poster dapat disunting langsung di HTML; tidak ada teks yang
  dirasterisasi.
