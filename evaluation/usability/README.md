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

## Setelah sesi

Salin template ke folder `data/`:

```powershell
cd evaluation/usability
Copy-Item templates\tasks_template.csv data\tasks.csv
Copy-Item templates\sus_template.csv data\sus.csv
```

Isi dengan data nyata, lalu jalankan:

```powershell
python analyze_usability.py --data-dir data --output-dir results
```

Output:

- `results/latest.md` — tabel siap ditempel ke skripsi.
- `results/latest.json` — data mentah untuk lampiran.

## Aturan pengisian

- `success`: `1` berhasil, `0` gagal.
- `time_sec`: detik, bilangan bulat/desimal.
- `condition`: `manual` atau `adaptive`.
- `task_id`: `T1`, `T2`, `T3`.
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
