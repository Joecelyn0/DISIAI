# Evaluasi Tahap 5 — DISIAI

Paket evaluasi end-to-end untuk membuktikan perilaku middleware adaptif
Text / Voice / Avatar. Runner hanya memanggil API publik backend, sehingga
tidak mengubah engine dan tidak mengekspos kredensial.

## Isi folder

| File | Fungsi |
|---|---|
| `scenarios.json` | 18 skenario: 15 ber-label + 3 eksploratif |
| `run_evaluation.py` | Runner stdlib Python: `/recommend` → `/confirm` → `/evaluations` → metrik |
| `run_escalation.py` | Runner jalur eskalasi otomatis: streak 5x, auto-switch, negasi, undo |
| `results/` | Output JSON dan Markdown (dibuat saat runner dijalankan) |
| `usability/` | Paket usability testing: instrumen, template CSV, skrip analisis |

## Menjalankan

Pastikan backend aktif di `http://127.0.0.1:8000`:

```powershell
cd disiai-backend
.\.venv\Scripts\python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

Lalu dari root repo:

```powershell
python evaluation/run_evaluation.py
```

Opsi yang sering dipakai:

```powershell
# Uji cepat 2 skenario pertama
python evaluation/run_evaluation.py --limit 2

# Ekstraksi deterministik heuristics (tanpa LLM untuk context)
python evaluation/run_evaluation.py --use-llm false

# Hanya kategori voice
python evaluation/run_evaluation.py --category voice

# Backend di host lain
python evaluation/run_evaluation.py --base-url http://127.0.0.1:8000
```

`--use-llm server` (default) memakai nilai `extractor_use_llm` dari `.env`.
`true`/`false` mengirim field `use_llm` secara eksplisit di `/recommend`.

## Alur satu skenario

1. `POST /recommend` dengan `text`, `input_modality`, `bandwidth`, opsional `use_llm`.
2. Simpan `message_id`, `recommended_modality`, `confidence`, `scores`, dan flag switch.
3. `POST /confirm` dengan keputusan `accept` atau `reject` dari skenario.
4. `GET /evaluations?conversation_id=...&limit=1` untuk mengambil baris
   `evaluation_log` yang baru ditulis backend.
5. Hitung metrik dan tulis `results/results_<timestamp>.json` serta
   `results/report_<timestamp>.md`. `latest.json` / `latest.md` selalu
   menunjuk ke run terakhir.

## Definisi metrik

| Metrik | Definisi |
|---|---|
| Akurasi rekomendasi | `recommended_modality == expected_modality` pada 15 skenario ber-label |
| Akurasi deteksi switch | `modality_switch_detected == (expected_modality != input_modality)` |
| Akurasi baseline statis | Proporsi label yang cocok bila sistem selalu mempertahankan modalitas input, atau selalu memakai satu modalitas (text/voice/avatar). Pembanding tanpa engine. |
| Akurasi ekstraksi | Per-field: `intent`, `urgency`, `situation`, `bandwidth` vs `expected_context` |
| Tingkat penerimaan | Proporsi skenario dengan `decision = accept` |
| HITL enforced | Semua respons `/recommend` memiliki `requires_user_confirmation = true` |
| Keputusan dipatuhi | `active_modality` sesuai `accept → to_modality`, `reject → from_modality` |
| `stored_switching` | Kolom `switching_latency_ms` dari `evaluation_log` |
| `recommend_client` / `confirm_client` | Latensi yang diukur runner dari sisi klien |

## Eksperimen dan hasil

Tiga konfigurasi dijalankan dengan backend, model, dan 18 skenario yang sama:

| Run | Konfigurasi | Akurasi modality | Akurasi switch | Akurasi intent | Akurasi situation | Catatan |
|---|---|---|---|---|---|---|
| A | Qwen 3B murni, sebelum guardrail | 73,3% | 86,7% | 60,0% | 40,0% | 4 mismatch: 3 voice→text, 1 avatar→text |
| B | Heuristik deterministik (`--use-llm false`) | 100% | 100% | 100% | 100% | Referensi rule engine; recommend rata-rata ~1,4 s |
| C | Qwen 3B + guardrail deterministik (final) | 100% | 100% | 100% | 100% | LLM tetap aktif; sinyal eksplisit menimpa label LLM |

Catatan: angka Run B/C pada tabel ini adalah hasil setelah relabeling
`situation=unknown` v1.1. Run A dipertahankan sebagai pembanding historis
sebelum guardrail dan sebelum relabeling.

Laporan juga menghitung baseline statis pada 15 skenario ber-label yang sama
sebagai pembanding "sistem manual/statis". Sistem yang tidak pernah berpindah
modalitas hanya benar pada 2/15 skenario (13,3%), sedangkan sistem yang selalu
memakai satu modalitas benar pada 5/15 (33,3%) karena label terbagi rata
5 text, 5 voice, dan 5 avatar. Baseline ini tidak memanggil engine, sehingga
hanya dipakai untuk membandingkan akurasi keputusan, bukan latensi.

Run A membuktikan bahwa Qwen 2.5 3B sering mengarang situasi tanpa bukti
tekstual, misalnya menilai `"Jam berapa rapatnya?"` sebagai `public` dan
`"Ayo role play sebagai pewawancara..."` sebagai `technical`. Guardrail di
`extractor.py` membatasi ini: kata kunci eksplisit (`menyetir`,
`tidak bisa mengetik`, `wawancara`, `?`, dll.) harus menang, dan jejak
keputusannya ditulis ke `detected_context.signals` dengan prefix `guardrail:`.

Dua perbaikan engine juga muncul dari evaluasi ini:

1. `PUBLIC_PATTERNS` tidak cocok dengan `"di depan banyak orang"` sehingga
   skenario `T04` salah menjadi avatar. Pola sudah diperluas.
2. `edge_tts.NoAudioReceived` pernah membuat `/confirm` mengembalikan HTTP 500.
   Kini kegagalan TTS diterjemahkan ke `voice_error`, sehingga jawaban teks dan
   `evaluation_log` tetap tersimpan.
3. Negasi modalitas dibatasi satu klausa (`[^,.;!?]{0,30}?`), sehingga
   `"jangan pakai suara, tapi pakai avatar"` tidak lagi menonaktifkan avatar.
   Modalitas yang dinegasikan juga dikeluarkan dari kandidat pemenang sebagai
   batasan keras, bukan hanya diberi penalti skor.

Pada run validasi terakhir setelah relabeling, latensi `recommend_client`
rata-rata 11.964 ms dengan median 11.715 ms, sedangkan Run B (heuristik)
tetap sekitar 1.420 ms. Selisih ini adalah biaya ekstraksi LLM. Latensi
`stored_switching` rata-rata 26.426 ms (median 25.447 ms), sudah termasuk
generasi jawaban dan media. Angka latensi dapat berubah sesuai beban mesin.
Tingkat accept 72,2% memang dirancang: 5 dari 18 skenario adalah uji
penolakan HITL.

Tiga skenario `E01`–`E03` tidak masuk akurasi. Hasilnya dicatat sebagai
temuan kualitatif: kalimat ambigu, pesan netral sangat pendek, dan konflik
antara ruang publik + curhat + bandwidth rendah.

## Relabeling `situation=unknown` (v1.1)

Sebelumnya engine memakai `private` sebagai default saat tidak ada petunjuk
situasi. Default itu tidak bisa diaudit dan memberi bonus avatar `+0.20`
tanpa bukti. Sejak v1.1, `Situation` memiliki nilai `unknown`; bonus privat
hanya diberikan jika ada sinyal `privat:` atau jawaban wizard
`explicit:situation=private`.

Sembilan skenario yang tidak memuat petunjuk situasi eksplisit dilabeli ulang
dari `private` menjadi `unknown`:

`T01_tech_debug`, `T02_report_long`, `T03_low_bandwidth`,
`T05_analytical_reject`, `V04_short_question_reject`, `A01_interview`,
`A03_reflection`, `A04_facetime_reject`, `A05_roleplay`.

Ini adalah **perubahan label**, bukan kegagalan model: teks skenario memang
tidak memberi bukti untuk `private`. Label `private` dipertahankan pada
`A02_consultation` karena teksnya menyebut `"konsultasi privat"`, sedangkan
`T04` tetap `public` dan `V01`–`V03`, `V05` tetap `hands_free` karena ada
petunjuk eksplisit. Metrik akurasi pada tabel di atas dihitung terhadap label
v1.1.

Prompt ekstraksi juga diberi panduan eksplisit: `urgency=low` jika tidak ada
sinyal mendesak/penundaan, dan `situation=unknown` jika tidak ada bukti
situasi. Panduan ini menjaga hasil ekstraksi tetap stabil setelah nilai
`unknown` ditambahkan ke enum.

## Ringkasan skenario

| ID | Sinyal utama | Input → Diharapkan | Keputusan |
|---|---|---|---|
| `T01_tech_debug` | teknis, kode | text → text | accept |
| `T02_report_long` | analitis, panjang | voice → text | accept |
| `T03_low_bandwidth` | bandwidth rendah | avatar → text | accept |
| `T04_public_privacy` | ruang publik | voice → text | accept |
| `T05_analytical_reject` | teknis + HITL reject | text → text | reject |
| `V01_driving_urgent` | menyetir + segera | text → voice | accept |
| `V02_urgent_cannot_type` | urgent + hands-free | text → voice | accept |
| `V03_cooking_low_bw` | masak + bandwidth rendah | avatar → voice | accept |
| `V04_short_question_reject` | pertanyaan singkat + reject | text → voice | reject |
| `V05_private_workout` | olahraga + privat | text → voice | accept |
| `A01_interview` | simulasi wawancara | text → avatar | accept |
| `A02_consultation` | konsultasi privat | voice → avatar | accept |
| `A03_reflection` | refleksi/curhat | text → avatar | accept |
| `A04_facetime_reject` | tatap muka + reject | text → avatar | reject |
| `A05_roleplay` | role play interview | voice → avatar | accept |
| `E01_ambiguous_waiting` | ambigu | text → eksploratif | reject |
| `E02_short_neutral` | netral pendek | text → eksploratif | accept |
| `E03_conflict` | publik + curhat + rendah | text → eksploratif | reject |

## Evaluasi jalur eskalasi otomatis (revisi 3)

`run_escalation.py` menguji inisiatif sistem: setelah **lima respons
berturut-turut dinilai tidak memuaskan**, modalitas naik satu tingkat
(`text → voice → avatar`). Runner hanya memakai API publik dan membangun
percakapan sintetis. Secara default ia memakai fallback leksikon deterministik:

```powershell
python evaluation/run_escalation.py --use-llm false
```

Hasil run 11 Desember 2026:

| Kasus | Skenario | Hasil |
|---|---|---|
| `text_to_voice` | 5 respons tidak memuaskan dari mode text | Switch pada turn 5 ke voice; log tercatat; undo berhasil |
| `satisfied_resets_streak` | 3 tidak puas → 1 puas → 3 tidak puas | Tidak ada switch karena streak direset |
| `negation_skips_voice` | 5 tidak puas + "jangan pakai suara" | Voice dilewati; switch ke avatar |

Ringkasan: **3/3 kasus lulus**, sumber penilaian `heuristic`, ambang **5**.
Output ada di `results/escalation_latest.json` dan
`results/escalation_latest.md` (run timestamp juga disimpan).

Catatan metodologis:

- Sebelum ambang, `requires_user_confirmation` tetap `true` (HITL).
- Pada turn auto-switch, `requires_user_confirmation` bernilai `false` karena
  sistem berinisiatif. Ini eksepsi yang disengaja, dicatat di
  `evaluation_log`, dan dapat diurungkan lewat `/interaction/undo`.
- Uji ini memakai fallback leksikon agar deterministik. Akurasi Qwen sebagai
  classifier kepuasan **belum** diukur pada percakapan nyata.
- Latensi `/recommend` pada run ini tidak dibandingkan dengan run 2 Desember
  karena konfigurasi dan data berbeda.

## Usability testing

Paket usability ada di `evaluation/usability/`: protokol, consent, set tugas,
kuesioner SUS, template CSV, dan `analyze_usability.py` (stdlib). Sesi dengan
responden **belum dijalankan**, sehingga belum ada angka usability.

Setelah data nyata diisi:

```powershell
cd evaluation/usability
python analyze_usability.py --data-dir data --output-dir results
```

Hasilnya `results/latest.md` dan `results/latest.json`. Ringkasan performa
(latensi, akurasi, baseline) dan desain usability ada di
`docs/performa-usability.md`.

## Catatan metodologis

- Setiap skenario memakai `conversation_id` unik agar preferensi historis dari
  skenario lain tidak mencemari hasil.
- Mode avatar memakai video mock. Real-time video call/SadTalker berada di luar
  scope prototipe Tahap 4–5.
- Istilah "switching otomatis" punya dua lapis. Jalur rekomendasi hanya
  mendeteksi dan mengusulkan; eksekusi menunggu `accept` manusia lewat
  `/confirm`. Jalur eskalasi boleh berinisiatif setelah ambang ketidakpuasan,
  tetapi tercatat dan dapat diurungkan. Evaluasi harus melaporkan keduanya
  secara terpisah agar klaim HITL tidak tercampur.
- Kredensial (`OPENAI_API_KEY`, `DATABASE_URL`, dll.) tetap hanya di `.env`
  backend dan tidak pernah ditulis ke file hasil evaluasi.
