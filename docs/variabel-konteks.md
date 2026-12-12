# Variabel Konteks dan Skenario Penggunaan DISIAI

Dokumen ini melengkapi Deliverable 2: daftar variabel konteks dan skenario
penggunaan. Isinya mengikuti implementasi aktual di `disiai-backend/engine.py`,
`disiai-backend/extractor.py`, dan `disiai-backend/main.py`. Model skor formal
dan diagram decision engine ada di `docs/decision-engine.md`.

## 1. Variabel konteks

| Variabel | Tipe / nilai | Sumber | Cara diperoleh | Efek pada skor |
|---|---|---|---|---|
| `intent` | `technical`, `quick_question`, `interpersonal` | Teks pesan | Qwen 2.5 3B, guardrail kata kunci, atau jawaban wizard | `technical` → text +0.65; `quick_question` → voice +0.15; `interpersonal` → avatar +0.75 |
| `urgency` | `low`, `medium`, `high` | Teks pesan | Qwen + guardrail kata kunci mendesak, atau wizard | `high` → voice +0.65; `low`/`medium` tidak menambah skor |
| `situation` | `private`, `public`, `hands_free`, `unknown` | Teks pesan | Qwen + guardrail; `unknown` jika tidak ada bukti | `public` → text +0.55; `hands_free` → voice +0.75; `private` → avatar +0.20 **hanya jika ada bukti eksplisit**; `unknown` → 0 |
| `bandwidth` | `low`, `medium`, `high`, `unknown` | Perangkat klien | `navigator.connection` (`effectiveType`, `saveData`) atau wizard | `low` → text +0.45; `high` → avatar +0.10; `medium`/`unknown` → 0 |
| `historical_preference` | `text`, `voice`, `avatar`, atau `null` | Database | Preferensi percakapan yang tersimpan setelah user menerima rekomendasi | +0.12 ke modalitas yang pernah diterima |
| `typing_comfortable` | `true`, `false`, `null` | Wizard | Jawaban eksplisit "Apakah kamu nyaman mengetik?" | `true` → text +1.00; `false` → voice +0.20 |
| `input_modality` | `text`, `voice`, `avatar` | Klien | Modalitas yang sedang aktif saat pesan dikirim | Tidak menambah skor; dipakai untuk mendeteksi switch |
| `signals` | Daftar string | Ekstraksi | Jejak audit berprefix `llm:`, `teknis:`, `privat:`, `guardrail:`, `explicit:`, dst. | Tidak menambah skor; dipakai untuk bukti privat dan audit |

Catatan penting:

- `situation=private` **tidak** memberi bonus avatar tanpa bukti. Bukti yang
  diterima: prefix sinyal `privat:`, `guardrail:situation=private`, atau
  `explicit:situation=private`.
- `urgency=medium` hanya informatif; bobot suara baru aktif pada `high`.
- `historical_preference` adalah tie-breaker kecil, bukan override.
- `bandwidth` berasal dari perangkat, bukan dari teks. Jika browser tidak
  menyediakan Network Information API, nilainya `unknown`.

## 2. Fitur teks yang ikut menilai

Selain variabel konteks, engine memakai empat fitur permukaan teks. Fitur ini
bukan variabel tersimpan, tetapi memengaruhi skor:

| Fitur | Kondisi | Efek |
|---|---|---|
| Pesan panjang | `len(text) > 400` | text +0.15 |
| Marker kode/teknis | Mengandung ` ``` `, `def `, `function `, `debug`, atau `kode` | text +0.20 |
| Pesan singkat | `0 < len(text) <= 80` | voice +0.10 |
| Kata kunci avatar | `wawancara`, `interview`, `konsultasi`, `refleksi`, `curhat`, `tatap muka` | avatar +0.90 |
| Permintaan modalitas eksplisit | Mis. "pindah ke voice", "pakai avatar" | +1.00 lalu hard override; confidence 0.95 |
| Negasi modalitas | Mis. "jangan pakai suara" | Modalitas dinegasikan dikeluarkan dari kandidat |

## 3. Urutan otoritas sinyal

Saat sinyal saling bertentangan, urutannya dari yang paling kuat:

1. **Permintaan modalitas eksplisit** di teks ("pindah ke voice") — hard
   override, tetapi eksekusi tetap lewat HITL.
2. **Jawaban wizard** (`intent`, `urgency`, `situation`, `typing_comfortable`)
   — menimpa hasil ekstraksi dan ditandai `explicit:*`.
3. **Guardrail kata kunci** — sinyal eksplisit di teks mengalahkan label LLM.
4. **Label LLM Qwen 2.5 3B** — dipakai jika tidak ada sinyal yang lebih kuat.
5. **Heuristik deterministik** — fallback saat LLM/Ollama tidak tersedia.

`bandwidth` selalu berasal dari klien (atau wizard), bukan dari LLM.
`historical_preference` berasal dari database dan hanya menambah +0.12.

## 4. Pemetaan wizard lima pertanyaan

| Pertanyaan | Field | Nilai | Peran |
|---|---|---|---|
| Apa yang ingin kamu lakukan? | `intent` | `technical`, `quick_question`, `interpersonal` | Menentukan jenis bantuan |
| Bagaimana situasimu sekarang? | `situation` | `private`, `public`, `hands_free` | Menentukan privasi dan kebebasan tangan |
| Seberapa mendesak kebutuhanmu? | `urgency` | `low`, `medium`, `high` | Menentukan kebutuhan respons cepat |
| Bagaimana koneksi internetmu? | `bandwidth` | `low`, `medium`, `high` | Menentukan modalitas paling ringan |
| Apakah kamu nyaman mengetik? | `typing_comfortable` | `true`, `false` | Menentukan apakah teks masih nyaman |

Jawaban wizard dikirim bersama `/recommend` dan menimpa hasil ekstraksi.
Karena itu, wizard berfungsi sebagai **self-report yang eksplisit**, bukan
tebakan tambahan.

## 5. Skenario penggunaan

Skenario berikut adalah narasi penggunaan sehari-hari, bukan skenario uji.
Tujuannya menunjukkan variabel mana yang bekerja pada situasi nyata.

| ID | Aktor dan tujuan | Kondisi | Variabel dominan | Modalitas diharapkan |
|---|---|---|---|---|
| U1 | Mahasiswa membedah jurnal dan kode | Duduk, koneksi stabil | `intent=technical`, pesan panjang, marker kode | Text |
| U2 | Pengguna minta ringkasan saat menyetir | Tangan tidak bebas, mendesak | `situation=hands_free`, `urgency=high` | Voice |
| U3 | Latihan wawancara kerja | Sendiri, ingin simulasi | `intent=interpersonal`, kata kunci wawancara | Avatar |
| U4 | Curhat di angkutan umum | Ada orang lain, koneksi lambat | `situation=public`, `intent=interpersonal`, `bandwidth=low` | Konflik; HITL memutuskan |
| U5 | Membuka konsultasi privat dari koneksi lemah | Ruang privat, sinyal buruk | `situation=private`, `bandwidth=low` | Text atau voice; avatar ditunda |

## 6. Delapan belas skenario evaluasi

Skenario ini dipakai runner Tahap 5 (`evaluation/scenarios.json`). Kolom
"Input → target" adalah modalitas awal dan modalitas yang diharapkan.

| ID | Kategori | Ringkasan kebutuhan | Input → target | Keputusan | Sinyal dominan |
|---|---|---|---|---|---|
| T01 | text | Analisis kode Python | text → text | accept | `technical`, marker kode, bandwidth tinggi |
| T02 | text | Bandingkan arsitektur dan evaluasi | voice → text | accept | `technical`, pesan panjang |
| T03 | text | HTTP vs HTTPS, koneksi lambat | avatar → text | accept | `bandwidth=low`, `quick_question` |
| T04 | text | Di depan banyak orang, jangan suara | voice → text | accept | `public`, negasi voice |
| T05 | text | Tabel evaluasi arsitektur | text → text | reject | `technical`; uji reject |
| V01 | voice | Menyetir dan butuh jawaban segera | text → voice | accept | `hands_free`, `urgency=high` |
| V02 | voice | Harus sekarang, di kantor, tidak bisa mengetik | text → voice | accept | `hands_free` menang atas `public` |
| V03 | voice | Tangan penuh saat memasak | avatar → voice | accept | `hands_free` menang atas `bandwidth=low` |
| V04 | voice | "Jam berapa rapatnya?" | text → voice | reject | `quick_question`, pesan singkat; uji HITL |
| V05 | voice | Olahraga, tidak bisa mengetik, privat | text → voice | accept | `hands_free` + `private` |
| A01 | avatar | Simulasi wawancara kerja | text → avatar | accept | `interpersonal`, kata kunci wawancara |
| A02 | avatar | Konsultasi privat rencana karier | voice → avatar | accept | `interpersonal`, bukti privat, bandwidth tinggi |
| A03 | avatar | Refleksi dan curhat malam | text → avatar | accept | `interpersonal`, kata kunci curhat |
| A04 | avatar | Tatap muka virtual untuk bimbingan | text → avatar | reject | `interpersonal`; uji HITL avatar |
| A05 | avatar | Role play pewawancara | voice → avatar | accept | `interpersonal`, kata kunci interview |
| E01 | eksploratif | Menunggu percakapan berikutnya | text → eksploratif | reject | Ambigu; temuan kualitatif |
| E02 | eksploratif | "Oke" | text → eksploratif | accept | Tidak ada sinyal kuat; pesan sangat pendek |
| E03 | eksploratif | Publik + curhat + bandwidth rendah | text → eksploratif | reject | Konflik aturan; perlu kebijakan tambahan |

E01–E03 tidak dihitung dalam akurasi karena tidak punya label target. Ketiganya
dipakai sebagai temuan kualitatif tentang batas aturan.

## 6.1 Variabel kualitas interaksi dan eskalasi (revisi 3)

Variabel berikut tidak termasuk konteks awal. Nilainya dihitung dari reaksi
pengguna terhadap jawaban asisten sebelumnya (`interaction.py`) dan disimpan
per percakapan.

| Variabel | Tipe / nilai | Sumber | Efek |
|---|---|---|---|
| `satisfaction_label` | `satisfied`, `neutral`, `dissatisfied` | Qwen classifier; fallback leksikon | `dissatisfied` menambah streak; `satisfied` mereset; `neutral` mempertahankan |
| `satisfaction_score` | 0.00–1.00 | Qwen/leksikon | Informasi keyakinan; bukan gerbang tunggal |
| `dissatisfaction_streak` | Bilangan bulat ≥ 0 | `interaction_state` | Menentukan apakah auto-switch dipicu |
| `escalation_level` | 1 text, 2 voice, 3 avatar | `engine.escalation_level()` | Menunjukkan posisi modalitas di tangga kekayaan |
| `auto_switch` | Objek atau `null` | `interaction.evaluate_interaction()` | Berisi from/to, alasan, ambang, dan trigger streak |
| `interaction_state.modality` | `text`, `voice`, `avatar` | Database | Modalitas aktif menurut sistem |

Ambang default adalah **5** respons `dissatisfied` berturut-turut. Tangga
eskalasi:

```text
text (1) -> voice (2) -> avatar (3) -> text (1, wrap)
```

Aturan tambahan:

- Modalitas yang dinegasikan pada pesan terbaru dilewati.
- `avatar` dilewati saat `bandwidth=low`.
- Turn pertama tidak dinilai karena belum ada jawaban asisten.
- Auto-switch dapat diurungkan lewat `/interaction/undo`.
- Untuk mematikan auto-switch: `INTERACTION_AUTO_SWITCH_ENABLED=false`.
- Untuk memakai fallback leksikon: `INTERACTION_USE_LLM=false`.

## 7. Batasan

- Situasi masih disimpulkan dari teks dan wizard; belum memakai GPS, kalender,
  atau sensor aktivitas.
- `bandwidth` bergantung pada dukungan browser; Firefox/Safari dapat
  mengembalikan `unknown`.
- `typing_comfortable` hanya terisi jika wizard dipakai; tanpa wizard nilainya
  `null`.
- `historical_preference` tersimpan per `conversation_id`, bukan per akun
  pengguna, karena prototipe belum memiliki autentikasi.
- Label LLM dapat bervariasi antar-run; guardrail deterministik menjaga sinyal
  eksplisit tetap stabil.
- Klasifikasi kepuasan Qwen dapat salah membaca sindiran, bahasa daerah, atau
  jawaban yang sangat singkat. Fallback leksikon hanya menangkap frasa umum.
- Streak disimpan per percakapan, bukan per pengguna. Percakapan baru memulai
  dari nol.
- Ambang 5x adalah default demo, belum dioptimasi lewat data responden.
- Auto-switch adalah eksepsi HITL; jika tidak diinginkan, matikan lewat
  environment.

## 8. Rujukan implementasi

- Definisi enum, skenario, bobot, dan tangga eskalasi:
  `disiai-backend/engine.py`
- Ekstraksi dan guardrail: `disiai-backend/extractor.py`
- Klasifikasi kepuasan dan auto-switch: `disiai-backend/interaction.py`
- Penggabungan wizard, deteksi switch, dan endpoint: `disiai-backend/main.py`
- State interaksi: `disiai-backend/memory.py`
- Unit test: `disiai-backend/tests/test_engine_escalation.py`
- Model skor formal dan diagram: `docs/decision-engine.md`
- Kebutuhan produk dan arsitektur: `docs/prd.md`, `docs/arsitektur.md`
- Skenario dan hasil: `evaluation/scenarios.json`, `evaluation/results/latest.md`
