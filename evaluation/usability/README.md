# Usability Testing DISIAI

Paket ini berisi protokol, instrumen, template data, dan skrip analisis untuk
mengukur usability prototipe DISIAI. Hasil numerik **belum ada** sampai sesi
dengan responden dijalankan. Jangan mengisi data dengan angka rekaan.

## Isi folder

| File | Fungsi |
|---|---|
| `README.md` | Protokol dan langkah pelaksanaan |
| `instrumen.md` | Consent, briefing, tugas, SUS, lembar observasi, wawancara |
| `templates/tasks_template.csv` | Template data tugas |
| `templates/sus_template.csv` | Template data SUS |
| `data/` | Tempat data nyata setelah sesi |
| `analyze_usability.py` | Analisis stdlib: success, waktu, switch acceptance, SUS |
| `results/` | Output analisis (`latest.md`, `latest.json`) |

## Desain singkat

- **Within-subject**, dua kondisi: `manual` dan `adaptive`.
- Setiap responden mengerjakan 3 tugas per kondisi (text, voice, avatar).
- Set A dipakai pada kondisi pertama, Set B pada kondisi kedua, sehingga isi
  tugas seimbang antar kondisi saat urutan AB/BA seimbang.
- Urutan kondisi diacak seimbang (AB/BA).
- Metrik: task success, waktu, switch acceptance, SUS, preferensi.
- Target 5–8 responden, satu sesi 30–40 menit.

## Sebelum sesi

1. Jalankan backend dan frontend:
   ```powershell
   cd disiai-backend
   .\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
   ```
   ```powershell
   cd disiai-frontend
   corepack pnpm dev
   ```
2. Buka `http://localhost:3000/disiai`, pastikan mode text, voice, dan avatar
   menghasilkan respons.
3. Siapkan mikrofon dan izin browser untuk voice.
4. Cetak/siapkan `instrumen.md`.
5. Siapkan timer dan lembar observasi.

## Saat sesi

1. Minta responden membaca dan menandatangani consent.
2. Bacakan briefing; tekankan tidak ada penilaian benar/salah.
3. Lakukan satu tugas percobaan (tidak dicatat).
4. Tentukan urutan kondisi dari daftar acak (mis. P01: manual lalu adaptif;
   P02: adaptif lalu manual).
5. Untuk setiap tugas:
   - bacakan tugas,
   - mulai timer saat responden mengirim pesan,
   - hentikan saat jawaban selesai tampil,
   - catat `success`, `time_sec`, `mode_used`, `switch_detected`, `decision`.
6. Setelah kondisi pertama, minta responden mengisi SUS.
7. Istirahat 2 menit, lanjut kondisi kedua.
8. Isi SUS kedua, lalu wawancara singkat.
9. Anonimkan data: gunakan `P01`, `P02`, dst.

## Data asli: langkah per responden

Satu responden menghasilkan:

- **6 baris** di `data/tasks.csv` (3 tugas × 2 kondisi),
- **2 baris** di `data/sus.csv` (SUS manual dan adaptif).

Tambahkan baris setelah sesi selesai, jangan menunggu semua responden.

### tasks.csv

Kolom: `participant_id, order, condition, task_id, expected_mode, mode_used,
success, time_sec, switch_detected, decision, notes`.

Contoh untuk `P01` dengan urutan `AB` (manual memakai Set A, adaptif Set B):

```text
P01,AB,manual,A1,text,text,1,42.5,,,-
P01,AB,manual,A2,voice,voice,1,55,,,-
P01,AB,manual,A3,avatar,avatar,0,70,,,avatar tidak muncul
P01,AB,adaptive,B1,text,text,1,31,0,accept,-
P01,AB,adaptive,B2,voice,voice,1,40,1,accept,-
P01,AB,adaptive,B3,avatar,avatar,1,48,0,accept,-
```

- Urutan `AB`: manual Set A, adaptif Set B.
- Urutan `BA`: adaptif Set A, manual Set B.
- `switch_detected` dan `decision` dikosongkan untuk kondisi manual.
- `mode_used` diisi modalitas yang benar-benar dipakai, meskipun berbeda dari
  `expected_mode`.

### sus.csv

Kolom: `participant_id, condition, q1..q10, preference, comment`.

```text
P01,manual,4,2,4,2,4,2,4,2,4,2,adaptive,
P01,adaptive,5,2,4,1,5,2,4,2,4,1,adaptive,
```

- `q1`–`q10` skala 1–5.
- `preference` cukup diisi pada salah satu baris; skrip menghitungnya sekali
  per responden.
- `comment` opsional.

### Excel dan format file

- Simpan sebagai **CSV UTF-8 (comma delimited)**.
- Jika Excel locale Indonesia menulis titik koma (`;`) dan desimal koma
  (`42,5`), skrip tetap bisa membacanya.
- Jangan mengubah nama kolom atau urutan header.
- File `data/*.csv` sudah di-gitignore; data responden tidak akan ter-commit.

### Setelah semua data masuk

```powershell
cd evaluation/usability
python analyze_usability.py --data-dir data --output-dir results
```

Output:

- `results/latest.md` — tabel siap ditempel ke skripsi.
- `results/latest.json` — data mentah untuk lampiran.

Salin angka dari `results/latest.md` ke bagian 6.8
`docs/performa-usability.md`. Jangan menyalin angka dari demo dummy.

## Aturan pengisian

- `success`: `1` berhasil, `0` gagal.
- `time_sec`: detik, bilangan bulat/desimal.
- `condition`: `manual` atau `adaptive`.
- `task_id`: `A1`–`A3` (Set A) atau `B1`–`B3` (Set B).
- `expected_mode`: `text`, `voice`, `avatar`.
- `mode_used`: modalitas yang benar-benar dipakai.
- `switch_detected`: `0`/`1`; kosongkan untuk kondisi manual.
- `decision`: `accept`/`reject`; kosongkan untuk kondisi manual.
- SUS: `q1`–`q10` skala 1–5.
- `preference`: `manual`, `adaptive`, `netral`, atau kosong. Isi minimal pada
  satu baris per responden.
- Jangan menyalin data antar-responden. Satu baris = satu tugas atau satu
  kuesioner.

## Etika

- Partisipasi sukarela; responden boleh berhenti kapan saja.
- Data dianonimkan; nama asli tidak disimpan di CSV.
- Rekaman audio/video hanya jika responden memberi izin terpisah.
- Jangan menampilkan data pribadi di laporan.

## Catatan

- Skrip analisis hanya memakai stdlib Python; tidak perlu instal paket.
- Jika data kurang dari 5 responden, hasil dilaporkan sebagai pilot dan tidak
  diklaim representatif.
- Usability testing mengukur pengalaman pengguna, bukan akurasi engine. Akurasi
  dan latensi ada di `docs/performa-usability.md`.
