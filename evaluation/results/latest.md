# DISIAI — Hasil Evaluasi Tahap 5

- Waktu: `2026-12-02T02:17:07+00:00`
- Backend: `http://127.0.0.1:8000`
- Mode ekstraksi: `server`
- Model: `ollama / qwen2.5:3b-instruct`
- Database: `postgres`
- Skenario: 18 (18 selesai, 0 gagal)

## Ringkasan metrik

| Metrik | Nilai |
| --- | --- |
| Akurasi rekomendasi (15 skenario ber-label) | 100.0% |
| Akurasi deteksi switch | 100.0% |
| Akurasi ekstraksi intent | 100.0% |
| Akurasi ekstraksi urgency | 100.0% |
| Akurasi ekstraksi situation | 100.0% |
| Tingkat penerimaan (accept) | 72.2% |
| HITL wajib dipatuhi | Ya |
| Keputusan user sesuai eksekusi | 18/18 |
| Baris evaluation_log tersimpan | 18/18 |

## Latensi (ms)

| Sumber | n | Min | Rata-rata | Median | P95 | Maks |
| --- | --- | --- | --- | --- | --- | --- |
| recommend_client | 18 | 7275 | 10854.8 | 9676.5 | 16886.7 | 23651 |
| confirm_client | 18 | 9888 | 19726.3 | 19145.5 | 34029.3 | 34507 |
| stored_switching | 18 | 10620 | 20180.7 | 19705.5 | 34430.6 | 34842 |

Catatan: `stored_switching` berasal dari kolom `switching_latency_ms` di `evaluation_log`; `recommend_client` dan `confirm_client` diukur dari sisi runner.

## Matriks rekomendasi

| Diharapkan → Aktual | Jumlah |
| --- | --- |
| avatar → avatar | 5 |
| text → text | 5 |
| voice → voice | 5 |

## Detail skenario

| ID | Status | Input | Diharapkan | Aktual | Cocok | Switch | Keputusan | Latensi log |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| T01_tech_debug | ok | text | text | text | Ya | tetap | accept | 12501 |
| T02_report_long | ok | voice | text | text | Ya | voice→text | accept | 20300 |
| T03_low_bandwidth | ok | avatar | text | text | Ya | avatar→text | accept | 22693 |
| T04_public_privacy | ok | voice | text | text | Ya | voice→text | accept | 10620 |
| T05_analytical_reject | ok | text | text | text | Ya | tetap | reject | 32819 |
| V01_driving_urgent | ok | text | voice | voice | Ya | text→voice | accept | 12270 |
| V02_urgent_cannot_type | ok | text | voice | voice | Ya | text→voice | accept | 14498 |
| V03_cooking_low_bw | ok | avatar | voice | voice | Ya | avatar→voice | accept | 18380 |
| V04_short_question_reject | ok | text | voice | voice | Ya | text→voice | reject | 11415 |
| V05_private_workout | ok | text | voice | voice | Ya | text→voice | accept | 13272 |
| A01_interview | ok | text | avatar | avatar | Ya | text→avatar | accept | 34842 |
| A02_consultation | ok | voice | avatar | avatar | Ya | voice→avatar | accept | 22150 |
| A03_reflection | ok | text | avatar | avatar | Ya | text→avatar | accept | 23506 |
| A04_facetime_reject | ok | text | avatar | avatar | Ya | text→avatar | reject | 13926 |
| A05_roleplay | ok | voice | avatar | avatar | Ya | voice→avatar | accept | 34358 |
| E01_ambiguous_waiting | ok | text | eksploratif | voice | — | text→voice | reject | 19111 |
| E02_short_neutral | ok | text | eksploratif | voice | — | text→voice | accept | 23044 |
| E03_conflict | ok | text | eksploratif | avatar | — | text→avatar | reject | 23548 |

## Temuan

- E01_ambiguous_waiting (eksploratif): voice · Diketahui lemah pada Qwen 3B. Dipakai sebagai temuan kualitatif, bukan metrik akurasi.
- E02_short_neutral (eksploratif): voice · Tanpa sinyal kuat; engine jatuh ke default voice karena pesan pendek.
- E03_conflict (eksploratif): avatar · Aturan avatar (curhat) bertabrakan dengan privasi publik dan bandwidth rendah; perlu kebijakan prioritas.

## Media

| Jenis | Jumlah |
| --- | --- |
| audio_count | 9 |
| video_count | 4 |
| fallback_count | 3 |
| voice_error_count | 0 |
