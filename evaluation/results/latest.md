# DISIAI — Hasil Evaluasi Tahap 5

- Waktu: `2026-12-02T14:45:09+00:00`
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

## Perbandingan baseline statis

| Sistem | Akurasi modalitas | Benar/Total |
| --- | --- | --- |
| Statis: pertahankan modalitas input (tanpa switch) | 13.3% | 2/15 |
| Statis: selalu text | 33.3% | 5/15 |
| Statis: selalu voice | 33.3% | 5/15 |
| Statis: selalu avatar | 33.3% | 5/15 |
| Adaptif DISIAI (run ini) | 100.0% | 15/15 |

Catatan: baseline statis tidak memanggil engine dan dihitung dari label skenario ber-label yang sama, sehingga tidak memiliki latensi rekomendasi. Baseline "pertahankan input" tidak pernah mendeteksi switch, sehingga akurasi deteksi switch-nya 13.3%.

## Latensi (ms)

| Sumber | n | Min | Rata-rata | Median | P95 | Maks |
| --- | --- | --- | --- | --- | --- | --- |
| recommend_client | 18 | 7985 | 11963.8 | 11715.0 | 17141.8 | 19963 |
| confirm_client | 18 | 7232 | 26228.3 | 24865.0 | 39586.0 | 51333 |
| stored_switching | 18 | 7971 | 26426.4 | 25447.0 | 40341.5 | 48958 |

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
| T01_tech_debug | ok | text | text | text | Ya | tetap | accept | 16731 |
| T02_report_long | ok | voice | text | text | Ya | voice→text | accept | 38821 |
| T03_low_bandwidth | ok | avatar | text | text | Ya | avatar→text | accept | 25433 |
| T04_public_privacy | ok | voice | text | text | Ya | voice→text | accept | 7971 |
| T05_analytical_reject | ok | text | text | text | Ya | tetap | reject | 33383 |
| V01_driving_urgent | ok | text | voice | voice | Ya | text→voice | accept | 25461 |
| V02_urgent_cannot_type | ok | text | voice | voice | Ya | text→voice | accept | 11981 |
| V03_cooking_low_bw | ok | avatar | voice | voice | Ya | avatar→voice | accept | 29041 |
| V04_short_question_reject | ok | text | voice | voice | Ya | text→voice | reject | 15226 |
| V05_private_workout | ok | text | voice | voice | Ya | text→voice | accept | 22919 |
| A01_interview | ok | text | avatar | avatar | Ya | text→avatar | accept | 36154 |
| A02_consultation | ok | voice | avatar | avatar | Ya | voice→avatar | accept | 25393 |
| A03_reflection | ok | text | avatar | avatar | Ya | text→avatar | accept | 25525 |
| A04_facetime_reject | ok | text | avatar | avatar | Ya | text→avatar | reject | 24390 |
| A05_roleplay | ok | voice | avatar | avatar | Ya | voice→avatar | accept | 48958 |
| E01_ambiguous_waiting | ok | text | eksploratif | voice | — | text→voice | reject | 34567 |
| E02_short_neutral | ok | text | eksploratif | voice | — | text→voice | accept | 21170 |
| E03_conflict | ok | text | eksploratif | avatar | — | text→avatar | reject | 32552 |

## Temuan

- E01_ambiguous_waiting (eksploratif): voice · Diketahui lemah pada Qwen 3B. Dipakai sebagai temuan kualitatif, bukan metrik akurasi.
- E02_short_neutral (eksploratif): voice · Tanpa sinyal kuat; engine jatuh ke default voice karena pesan pendek.
- E03_conflict (eksploratif): avatar · Aturan avatar (curhat) bertabrakan dengan privasi publik dan bandwidth rendah; perlu kebijakan prioritas.

## Media

| Jenis | Jumlah |
| --- | --- |
| audio_count | 9 |
| video_count | 4 |
| fallback_count | 2 |
| voice_error_count | 0 |
