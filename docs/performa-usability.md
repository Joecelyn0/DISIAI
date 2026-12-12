# Data Performa dan Hasil Usability Testing DISIAI

Dokumen ini melengkapi Deliverable 5. Bagian performa berisi data nyata dari
run evaluasi terakhir (`evaluation/results/latest.json`). Bagian usability
berisi desain, instrumen, dan template hasil; **angka usability belum diisi**
karena sesi dengan responden target belum dilaksanakan. Angka pada tabel
usability tidak boleh diisi dengan rekaan.

- Tanggal run performa: `2026-12-02T14:45:09+00:00`
- Model: `qwen2.5:3b-instruct` (Ollama)
- Database: `postgres`
- Skenario: 18 (15 berlabel, 3 eksploratif)
- Catatan: run ini terjadi **sebelum** classifier kepuasan dan jalur
  auto-switch revisi 3 aktif penuh. Angka akurasi/latensi di bawah tetap
  dilaporkan sebagai hasil jalur rekomendasi, bukan hasil akhir revisi.

## 1. Ringkasan performa

| Metrik | Nilai |
|---|---|
| Akurasi rekomendasi modalitas (15 skenario berlabel) | 100,0% (15/15) |
| Akurasi deteksi switch | 100,0% (15/15) |
| Akurasi ekstraksi intent | 100,0% |
| Akurasi ekstraksi urgency | 100,0% |
| Akurasi ekstraksi situation | 100,0% |
| Tingkat penerimaan rekomendasi (accept) | 72,2% (13/18) |
| Proporsi skenario yang memicu deteksi switch | 88,9% (16/18) |
| HITL dipatuhi | 18/18 |
| Keputusan user sesuai eksekusi | 18/18 |
| Baris `evaluation_log` tersimpan | 18/18 |
| Schema respons lengkap | Ya |

Confidence rekomendasi: minimum 0,60, rata-rata 0,864, maksimum 0,95.

Tingkat accept 72,2% memang dirancang: 5 dari 18 skenario adalah uji penolakan
HITL (`T05`, `V04`, `A04`, `E01`, `E03`). Penolakan tetap dicatat, sehingga
bukan kegagalan sistem.

### Matriks rekomendasi

| Diharapkan → aktual | Jumlah |
|---|---|
| text → text | 5 |
| voice → voice | 5 |
| avatar → avatar | 5 |

Tidak ada modalitas yang tertukar pada 15 skenario berlabel.

### Pembanding baseline statis

| Sistem | Akurasi modalitas | Benar/total |
|---|---|---|
| Statis: pertahankan modalitas input (tanpa switch) | 13,3% | 2/15 |
| Statis: selalu text | 33,3% | 5/15 |
| Statis: selalu voice | 33,3% | 5/15 |
| Statis: selalu avatar | 33,3% | 5/15 |
| **Adaptif DISIAI** | **100,0%** | **15/15** |

Baseline statis tidak memanggil engine dan tidak punya latensi rekomendasi.
Angka 33,3% adalah chance level karena label terbagi rata 5/5/5.

## 2. Latensi

Satuan milidetik. `recommend_client` diukur runner di sekitar `/recommend`;
`confirm_client` di sekitar `/confirm`; `stored_switching` adalah kolom
`switching_latency_ms` yang dihitung backend dari `recommended_at_ms` sampai
keputusan dicatat.

| Sumber | n | Min | Rata-rata | Median | P95 | Maks |
|---|---|---|---|---|---|---|
| recommend_client | 18 | 7985 | 11963.8 | 11715.0 | 17141.8 | 19963 |
| confirm_client | 18 | 7232 | 26228.3 | 24865.0 | 39586.0 | 51333 |
| stored_switching | 18 | 7971 | 26426.4 | 25447.0 | 40341.5 | 48958 |

### Latensi per kategori

| Kategori | n | recommend rata-rata | recommend median | confirm rata-rata | confirm median | stored rata-rata | stored median |
|---|---|---|---|---|---|---|---|
| text | 5 | 9577.0 | 9070 | 23828.2 | 25047 | 24467.8 | 25433 |
| voice | 5 | 11529.8 | 12309 | 22093.4 | 22064 | 20925.6 | 22919 |
| avatar | 5 | 12690.8 | 12325 | 31613.6 | 24683 | 32084.0 | 25525 |

Interpretasi:

- `/recommend` memakan sekitar **8–20 detik** karena ekstraksi Qwen 2.5 3B.
- `/confirm` lebih lama karena sudah termasuk generasi jawaban dan pembuatan
  media. Rata-rata keseluruhan **26,2 detik**.
- Avatar paling mahal: rata-rata `confirm` **31,6 detik**, maksimum **51,3
  detik** pada `A05_roleplay`.
- `stored_switching` sedikit berbeda dari `confirm_client` karena titik mulai
  dan akhir pengukuran berbeda; keduanya mengukur alur yang sama.
- Angka ini berasal dari mesin lokal saat evaluasi, bukan lingkungan produksi.
  Beban CPU/GPU, cache model, dan koneksi database akan mengubah hasil.

### 2.1 Validasi jalur eskalasi otomatis (revisi 3)

Jalur eskalasi diuji terpisah dengan `evaluation/run_escalation.py`. Runner
membangun percakapan sintetis dan memakai **fallback leksikon deterministik**
(`--use-llm false`) agar perilaku dapat direproduksi tanpa Ollama. Hasil ini
menguji mekanisme, bukan kualitas classifier Qwen.

| Kasus | Yang diuji | Hasil |
|---|---|---|
| `text_to_voice` | 5 respons tidak memuaskan berturut-turut | Auto-switch pada turn 5, `text → voice`, log tercatat, undo mengembalikan text |
| `satisfied_resets_streak` | 3 tidak puas → 1 puas → 3 tidak puas | Tidak ada switch; streak direset oleh kepuasan |
| `negation_skips_voice` | 5 tidak puas + "jangan pakai suara" | Voice dilewati, auto-switch `text → avatar` |

Ringkasan run: **3/3 kasus lulus**, auto-switch terjadi pada turn **5**, sumber
penilaian `heuristic`. Pada turn sebelum ambang, `requires_user_confirmation`
tetap `true`; pada turn auto-switch nilainya `false` tetapi keputusan tercatat
di `evaluation_log` dan dapat diurungkan. Hasil lengkap:
`evaluation/results/escalation_latest.md`.

Yang belum diukur: akurasi classifier Qwen pada percakapan nyata, latensi
`/recommend` setelah tambahan panggilan klasifikasi, dan penerimaan pengguna
terhadap auto-switch. Karena itu angka di atas tidak boleh dipakai sebagai
klaim usability.

## 3. Detail per skenario

| ID | Input | Target | Aktual | Keputusan | Recommend (ms) | Confirm (ms) | Stored (ms) |
|---|---|---|---|---|---|---|---|
| T01_tech_debug | text | text | text | accept | 11678 | 16320 | 16731 |
| T02_report_long | voice | text | text | accept | 10859 | 37513 | 38821 |
| T03_low_bandwidth | avatar | text | text | accept | 8206 | 25047 | 25433 |
| T04_public_privacy | voice | text | text | accept | 9070 | 7232 | 7971 |
| T05_analytical_reject | text | text | text | reject | 8072 | 33029 | 33383 |
| V01_driving_urgent | text | voice | voice | accept | 7985 | 25088 | 25461 |
| V02_urgent_cannot_type | text | voice | voice | accept | 9251 | 10986 | 11981 |
| V03_cooking_low_bw | avatar | voice | voice | accept | 13568 | 36681 | 29041 |
| V04_short_question_reject | text | voice | voice | reject | 14536 | 15648 | 15226 |
| V05_private_workout | text | voice | voice | accept | 12309 | 22064 | 22919 |
| A01_interview | text | avatar | avatar | accept | 11630 | 36054 | 36154 |
| A02_consultation | voice | avatar | avatar | accept | 11752 | 24683 | 25393 |
| A03_reflection | text | avatar | avatar | accept | 14586 | 23647 | 25525 |
| A04_facetime_reject | text | avatar | avatar | reject | 13161 | 22351 | 24390 |
| A05_roleplay | voice | avatar | avatar | accept | 12325 | 51333 | 48958 |
| E01_ambiguous_waiting | text | eksploratif | voice | reject | 16644 | 33393 | 34567 |
| E02_short_neutral | text | eksploratif | voice | accept | 9754 | 20581 | 21170 |
| E03_conflict | text | eksploratif | avatar | reject | 19963 | 30459 | 32552 |

`T*` = text sebagai target, `V*` = voice, `A*` = avatar, `E*` = eksploratif.

## 4. Media dan confidence

| Metrik | Nilai |
|---|---|
| Respons dengan audio | 9 |
| Respons dengan video avatar | 4 |
| Respons fallback | 2 |
| Error TTS | 0 |

Empat video avatar berasal dari empat skenario avatar yang diterima
(`A01`, `A02`, `A03`, `A05`). Skenario `A04` ditolak sehingga tidak menghasilkan
video. Video avatar masih **mock on-demand**; SadTalker/real-time video call di
luar cakupan.

## 5. Interpretasi performa

Kekuatan:

- Pada 15 skenario berlabel, engine memilih modalitas yang diharapkan tanpa
  kesalahan, termasuk saat input sengaja berbeda dari target.
- HITL konsisten: semua keputusan user dihormati dan tercatat.
- Guardrail membuat sinyal eksplisit (hands-free, publik, negasi) menang atas
  tebakan LLM.

Keterbatasan:

- 15 skenario masih kecil dan **in-sample**. Angka 100% menunjukkan kecocokan
  terhadap label yang dipakai untuk menyetel aturan, bukan bukti generalisasi.
- Belum ada run berulang untuk mengukur stabilitas antar-run.
- Latensi rekomendasi ~12 detik dan switching end-to-end ~26 detik terlalu
  tinggi untuk pengalaman real-time. Ini konsekuensi model 3B lokal + generasi
  jawaban + TTS.
- Baseline pembanding baru sistem statis, belum manusia yang memilih modalitas
  secara manual.

## 6. Usability testing

### 6.1 Status

Belum dilaksanakan. Yang sudah tersedia: desain studi, instrumen, lembar
persetujuan, template data, dan skrip analisis di `evaluation/usability/`.
Hasil numerik akan diisi setelah sesi dengan responden.

### 6.2 Tujuan dan pertanyaan penelitian

1. Apakah pengguna dapat menyelesaikan tugas dengan sistem adaptif?
2. Apakah sistem adaptif lebih efisien dan lebih disukai daripada pemilihan
   modalitas manual?
3. Apakah rekomendasi switch dapat dipahami dan diterima pengguna?

### 6.3 Desain

- **Within-subject**: setiap responden mencoba dua kondisi.
  - **Manual**: responden memilih text/voice/avatar sendiri.
  - **Adaptif**: engine merekomendasikan; responden `accept` atau `reject`.
- Urutan kondisi diacak seimbang (AB/BA) untuk mengurangi efek belajar.
- Tiga tugas per kondisi (text, voice, avatar) dengan isi berbeda antar-kondisi.
- Satu sesi sekitar 30–40 menit.

### 6.4 Partisipan

- 5–8 responden target (mahasiswa/pengguna chatbot 18–35 tahun).
- Purposive sampling; belum pernah memakai DISIAI.
- Minimal terbiasa memakai browser di laptop/HP.
- Rekrutmen dan jadwal diserahkan ke peneliti; data dianonimkan dengan ID
  `P01`, `P02`, dst.

### 6.5 Metrik

| Metrik | Definisi | Cara ukur |
|---|---|---|
| Task success | Tugas selesai dengan modalitas yang diminta dan jawaban relevan | Biner 1/0 per tugas |
| Time on task | Waktu dari kirim pesan sampai jawaban selesai | Stopwatch/detik |
| Switch acceptance | Proporsi rekomendasi yang diterima pada kondisi adaptif | `accept / (accept+reject)` |
| SUS | System Usability Scale 0–100 per kondisi | Kuesioner 10 item |
| Preferensi | Kondisi yang dipilih dan alasannya | Wawancara singkat |

### 6.6 Prosedur

1. Sambut responden, jelaskan tujuan, minta tanda tangan/consent.
2. Briefing: sistem hanya prototipe, tidak ada jawaban benar/salah, boleh
   berhenti kapan saja.
3. Latihan singkat 2 menit (satu tugas percobaan, tidak dinilai).
4. Kondisi pertama (manual atau adaptif sesuai urutan): 3 tugas.
5. Isi SUS untuk kondisi pertama.
6. Istirahat 2 menit.
7. Kondisi kedua: 3 tugas.
8. Isi SUS untuk kondisi kedua.
9. Wawancara singkat: mana yang lebih disukai, apa yang membingungkan.
10. Debrief dan ucapan terima kasih.

### 6.7 Instrumen

Semua instrumen ada di `evaluation/usability/instrumen.md`:

- lembar persetujuan,
- skrip briefing,
- 2 set tugas (A dan B),
- kuesioner SUS Bahasa Indonesia,
- lembar observasi dan wawancara.

Template data dan skrip analisis ada di `evaluation/usability/`.

### 6.8 Template hasil

Tabel berikut **belum diisi**. Isi hanya setelah data nyata terkumpul.

| Kondisi | n | Task success | Rata-rata waktu (detik) | SUS rata-rata | SD SUS |
|---|---|---|---|---|---|
| Manual | — | — | — | — | — |
| Adaptif | — | — | — | — | — |

| Perbandingan | Nilai |
|---|---|
| Rata-rata selisih SUS (adaptif − manual) | — |
| Responden yang lebih menyukai adaptif | — |
| Switch acceptance (adaptif) | — |

Hasil per tugas:

| Tugas | Kondisi | Success | Rata-rata waktu (detik) |
|---|---|---|---|
| T1 text | Manual | — | — |
| T2 voice | Manual | — | — |
| T3 avatar | Manual | — | — |
| T1 text | Adaptif | — | — |
| T2 voice | Adaptif | — | — |
| T3 avatar | Adaptif | — | — |

Setelah data terkumpul, jalankan:

```powershell
cd evaluation/usability
python analyze_usability.py --data-dir data
```

Skrip akan menulis `results/latest.md` dan `latest.json` berisi tabel di atas
secara otomatis, termasuk skor SUS per responden.

### 6.9 Analisis

- Task success dan waktu: statistik deskriptif per kondisi dan per tugas.
- SUS: skor per responden, rata-rata, SD, dan selisih berpasangan.
- Karena n kecil, uji inferensial bersifat eksploratif. Jika n ≥ 6, Wilcoxon
  signed-rank dapat dilaporkan; jika tidak, cukup deskriptif.
- Data kualitatif dianalisis tematik (kebingungan, alasan menerima/menolak,
  preferensi modalitas).

## 7. Batasan

- Usability testing belum dijalankan, sehingga belum ada klaim efektivitas
  pengguna.
- Performa diukur pada mesin lokal dengan 18 skenario; bukan benchmark
  produksi.
- Video avatar masih mock, sehingga penilaian pengalaman avatar terbatas pada
  alur dan audio, bukan kualitas lip-sync nyata.
- Belum ada autentikasi; preferensi tersimpan per percakapan.

## 8. Rujukan

- Data mentah performa: `evaluation/results/latest.json`
- Laporan performa: `evaluation/results/latest.md`
- Metodologi evaluasi: `evaluation/README.md`
- Paket usability: `evaluation/usability/README.md`
- Panduan dan naskah video demo: `docs/demo-video.md`
- Variabel dan skenario: `docs/variabel-konteks.md`
- Model decision engine: `docs/decision-engine.md`
