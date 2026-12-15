# Poster A4 DISIAI

Poster prototipe DISIAI versi aktif: rekomendasi modalitas berbasis **bandwidth
(Mbps) x kebisingan (dB)** dengan konfirmasi pengguna (HITL).

## Berkas

| Berkas | Isi |
|---|---|
| `poster-a4.html` | Sumber poster (HTML + CSS, ukuran kanvas 2480 x 3508 px) |
| `poster-a4.png` | Hasil render A4 300 dpi |
| `poster-a4.pdf` | PDF A4 vektor (595 x 842 pt) |
| `assets/ui-voice.png` | Tangkapan layar prototipe (rekomendasi suara) |
| `assets/ui-avatar.png` | Tangkapan layar prototipe (rekomendasi avatar) |
| `assets/ui-text.png` | Tangkapan layar prototipe (mode teks/cadangan) |
| `assets/fonts/` | Montserrat + Poppins (SIL Open Font License) |

## Ukuran dan cetak

- Kanvas: **2480 x 3508 px** = A4 (210 x 297 mm) pada **300 dpi**.
- PDF memakai `@page { size: 210mm 297mm; margin: 0 }`.
- Saat mencetak dari PDF, pilih **Actual size / 100%**.

## Sumber angka (harus tetap jujur)

Angka pada poster diambil dari bukti aktual:

- **9/9** skenario penggunaan sesuai aturan mutlak bandwidth x kebisingan (15 Des 2026).
- **27/27** deteksi switching sesuai (3 mode aktif x 9 skenario).
- **9,89 us** latensi engine rata-rata (engine-only benchmark, 13 Des 2026; median 9,40 us; P95 13,00 us).

Sumber: `evaluation/results/sensor_scenarios_latest.md` dan `evaluation/results/sensor_matrix_latest.md`.

Jangan mengubah angka ini menjadi klaim akurasi sensor fisik, akurasi empiris pengguna, atau latensi end-to-end.
Usability testing belum dijalankan (n=0).

## Placeholder yang harus diganti

Cari tanda `[` di `poster-a4.html`:

- `[Nama Kampus]`, `[Nama Prodi]`
- `[Nama Peneliti]`
- `[Nama Dosen Pembimbing]`
- Kode kelompok `B` di footer
- Kotak `LOGO` (ganti dengan logo kampus)

Setelah mengganti, render ulang.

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
