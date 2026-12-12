# DISIAI — Penjelasan Sistem dan Bahan Tanya-Jawab Bimbingan

Dokumen ini menjelaskan **dari mana teks, suara, dan avatar berasal**, bagaimana
alurnya di backend, serta jawaban singkat untuk pertanyaan dosen. Isinya
mengikuti implementasi aktual di repository, bukan deskripsi ideal. Dokumen ini
adalah bahan bimbingan, bukan Deliverable 6 (naskah skripsi).

- Run performa yang dikutip: `2026-12-02T14:45:09+00:00`
- Model yang aktif saat run: `qwen2.5:3b-instruct` melalui Ollama
- Database run: Postgres/Neon schema `disiai`
- Usability testing: **belum dijalankan**; yang tersedia baru protokol dan
  template. Jangan mengisi angka usability dengan rekaan.

Cara pakai: bagian **0** untuk jawaban cepat, bagian **4–5** untuk provenance
input/output, bagian **11** untuk bank pertanyaan, dan bagian **12** untuk
kalimat yang aman/tidak aman.

## Daftar isi

1. [Istilah yang harus disepakati](#1-istilah-yang-harus-disepakati-lebih-dulu)
2. [Arsitektur sistem](#2-arsitektur-sistem)
3. [Alur request](#3-alur-request-dari-klik-sampai-jawaban)
4. [Sumber input](#4-sumber-input-teks-suara-avatar)
5. [Sumber output](#5-sumber-output-teks-suara-avatar)
6. [Model dan komponen](#6-model-dan-komponen-pemrosesan)
7. [API](#7-api-yang-perlu-dijelaskan)
8. [HITL dan log](#8-hitl-dan-pencatatan-keputusan)
9. [Penyimpanan dan privasi](#9-penyimpanan-privasi-dan-batasan-operasional)
10. [Evaluasi](#10-evaluasi-performa-dan-usability)
11. [Bank pertanyaan dosen](#11-bank-pertanyaan-dosen-dan-jawaban-singkat)
12. [Kalimat aman/tidak aman](#12-kalimat-yang-aman-dan-yang-harus-dihindari)
13. [Checklist demo](#13-checklist-demo-saat-bimbingan)
14. [Peta file](#14-peta-file-untuk-menjawab-mana-buktinya)
15. [Paragraf penutup](#15-satu-paragraf-penutup-untuk-bimbingan)

---

## 0. Jawaban singkat jika ditanya mendadak

| Pertanyaan | Jawaban singkat |
|---|---|
| Teks input diambil dari apa? | Dari yang diketik pengguna di textarea, dari jawaban wizard, dari contoh prompt, atau dari `evaluation/scenarios.json` saat evaluasi. Tidak ada corpus eksternal dan tidak ada RAG. |
| Suara input diambil dari apa? | Dari mikrofon pengguna melalui **Web Speech API** browser (Chrome/Edge, `lang=id-ID`). Hasilnya berupa transkrip teks yang masuk ke textarea; backend menerima teks, bukan audio mentah. |
| Suara output diambil dari apa? | Dari **Edge-TTS** (`edge_tts`) dengan voice `id-ID-GadisNeural`. Itu suara sintetis, bukan rekaman manusia. |
| Avatar diambil dari apa? | Avatar demo adalah **placeholder CSS** yang mulutnya dianimasikan dari envelope audio TTS. Video `avatar.mp4` disalin sebagai artefak, tetapi UI menampilkan placeholder CSS saat `mock=true`; SadTalker hanya jalur opsional. Bukan wajah manusia asli dan bukan real-time. |
| Apakah model dilatih dengan 18 skenario? | Tidak. 18 skenario adalah data evaluasi, bukan data latih. Tidak ada fine-tuning dalam penelitian ini. |
| Apakah “switching otomatis” berarti sistem memindahkan sendiri? | Dua lapis. Jalur rekomendasi hanya mendeteksi dan mengusulkan; perpindahan menunggu `accept`/`reject`. Jalur eskalasi boleh berinisiatif setelah **5 respons berturut-turut tidak memuaskan**, tetapi dicatat di `evaluation_log` dan dapat diurungkan. |
| Kenapa akurasi 100%? | Karena 15 skenario berlabel masih **in-sample** dan aturan disetel terhadap skenario itu. Ini bukan bukti generalisasi. |
| Kenapa latensi ~12–26 detik? | Karena ekstraksi konteks Qwen, generasi jawaban, dan sintesis TTS dijalankan berurutan di mesin lokal. Ini bukan angka produksi. |

---

## 1. Istilah yang harus disepakati lebih dulu

### 1.1 “Multimodal” dalam penelitian ini

DISIAI memakai tiga **modalitas interaksi**:

- **Text** — pengguna membaca dan mengetik.
- **Voice** — pengguna berbicara, sistem menjawab dengan audio.
- **Avatar** — sistem menjawab dengan audio plus figur visual.

Penting: pada prototipe ini, **semua input konten pesan dinormalisasi menjadi
teks** sebelum masuk ke engine; sinyal perangkat seperti `bandwidth` tetap
berupa metadata. Tidak ada pemahaman gambar, video, atau audio mentah di jalur
utama. Jadi “multimodal” di sini berarti **cara interaksi dan presentasi
jawaban**, bukan fusi beberapa sensor seperti pada penelitian multimodal
learning.

Konsekuensi yang harus dikatakan jujur:

- Mode `voice` bukan berarti backend mendengar audio pengguna. UI mengubah
  suara menjadi transkrip, lalu mengirim transkrip itu sebagai `text`.
- Mode `avatar` bukan berarti pengguna mengirim video. Pengguna tetap mengetik
  atau bertranskrip; `avatar` adalah cara jawaban ditampilkan.
- Yang berbeda antar-modalitas adalah **presentasi output** dan **hint gaya
  jawaban** ke LLM, bukan sumber pengetahuan yang berbeda.

### 1.2 “Switching otomatis”

Sejak revisi bimbingan, istilah ini harus dijelaskan dalam **dua lapis**:

1. **Rekomendasi otomatis** — engine mendeteksi konteks dan mengusulkan
   modalitas. Eksekusi menunggu persetujuan manusia lewat `/confirm`.
2. **Eskalasi otomatis** — setelah **5 respons berturut-turut** dinilai tidak
   memuaskan pada modalitas aktif, sistem berinisiatif naik satu tingkat
   (`text → voice → avatar`), memberi notifikasi, mencatat alasannya, dan
   menyediakan tombol undo. Ini eksepsi terbatas, bukan jalur default.

Bukan:

> sistem bebas memindahkan modalitas kapan saja tanpa batas dan tanpa catatan.

### 1.3 HITL

HITL = *human-in-the-loop*. Titik keputusan normal ada di dua tempat:

1. `/recommend` menghasilkan rekomendasi. Tidak ada dispatch jawaban pada
   jalur normal.
2. `/confirm` adalah jalur eksekusi jawaban dan pencatatan keputusan
   `accept`/`reject`.

Untuk perpindahan manual di tengah percakapan, polanya sama:

1. `/switch/request` membuat permintaan tertunda.
2. `/switch/confirm` baru mengaktifkan atau membatalkan perpindahan.

Eksepsi yang disengaja: bila `interaction_state.dissatisfaction_streak`
mencapai ambang (default 5), auto-switch terjadi sebelum `/confirm`. Sistem
tetap mencatat `from_modality`, `to_modality`, `trigger_streak`, dan alasan di
`evaluation_log`; pengguna dapat membatalkannya lewat `/interaction/undo`.
Karena itu klaim “HITL 18/18” hanya berlaku untuk **jalur rekomendasi awal**,
bukan seluruh jalur eskalasi.

### 1.4 Mock dan in-sample

- **Mock** berarti placeholder yang meniru bentuk luar, bukan kualitas penuh.
  Avatar mock bukan lip-sync SadTalker dan bukan video call.
- **In-sample** berarti data evaluasi masih sama dengan data yang dipakai
  untuk menyetel aturan. Angka 100% pada 15 skenario karena itu tidak boleh
  disebut sebagai bukti generalisasi.

---

## 2. Arsitektur sistem

### 2.1 Gambar besar

```mermaid
flowchart LR
    U["Pengguna<br/>mengetik / bicara / memilih mode"] --> FE["Frontend Next.js<br/>/disiai"]
    FE -->|"fetch same-origin"| PX["Proxy /api/disiai/*"]
    PX --> API["Backend FastAPI"]

    API --> EXT["extract_context()<br/>Qwen 2.5 3B + guardrail"]
    EXT --> ENG["engine.recommend()<br/>skor deterministik"]
    ENG --> MSG["simpan pesan + metadata<br/>rekomendasi, from/to, waktu"]
    MSG --> DB[("SQLite / Postgres")]

    ENG -->|"rekomendasi saja<br/>requires_user_confirmation=true"| FE

    FE -->|"accept / reject"| API
    API --> DIS["_dispatch()"]
    DIS --> LLM["Qwen 2.5 3B<br/>generasi jawaban"]
    DIS --> TTS["Edge-TTS<br/>MP3"]
    DIS --> AV["Avatar mock / SadTalker<br/>opsional"]
    TTS --> MED["static/mock/out"]
    AV --> MED
    API --> LOG[("evaluation_log")]
    MED -->|"/media -> proxy"| FE
```

Diagram tambahan yang sudah ada:

- `docs/system-flow.svg` — alur sistem end-to-end.
- `docs/switch-mechanism.svg` — mekanisme deteksi dan eksekusi switch.
- `docs/decision-engine.md` — model skor dan pseudocode.

### 2.2 Komponen dan file

| Komponen | Peran | File |
|---|---|---|
| Halaman demo | Input teks, mikrofon, wizard, kartu rekomendasi, audio/avatar player | `disiai-frontend/components/disiai/routing-demo.tsx` |
| Proxy same-origin | Meneruskan `/api/disiai/*` ke backend tanpa membocorkan URL/kredensial ke browser | `disiai-frontend/app/api/disiai/*`, `disiai-frontend/lib/disiai/config.ts` |
| Endpoint rekomendasi | Menerima teks + sinyal, mengembalikan rekomendasi | `disiai-backend/main.py` (`/recommend`) |
| Ekstraksi konteks | Qwen 2.5 3B + heuristik + guardrail | `disiai-backend/extractor.py` |
| Decision engine | Skor per skenario, negasi, hard override, confidence, tangga eskalasi | `disiai-backend/engine.py` |
| Klasifikasi kepuasan | Qwen classifier + fallback leksikon, streak, auto-switch | `disiai-backend/interaction.py` |
| Eksekusi HITL | `accept`/`reject`, dispatch jawaban, log | `disiai-backend/main.py` (`/confirm`) |
| Handler teks | Chat completion ke Ollama/OpenAI-compatible | `disiai-backend/handlers/text_qwen.py` |
| Handler suara | Edge-TTS; Faster-Whisper untuk endpoint STT opsional | `disiai-backend/handlers/voice_whisper.py` |
| Handler avatar | SadTalker opsional + mock video | `disiai-backend/handlers/avatar_sadtalker.py` |
| Penyimpanan | Percakapan, pesan, preferensi, `interaction_state`, evaluation log | `disiai-backend/memory.py`, `db.py`, `logger.py` |
| Evaluasi | 18 skenario, runner eskalasi, laporan | `evaluation/` |

---

## 3. Alur request dari klik sampai jawaban

### 3.1 Chat normal (pengguna sudah memilih mode)

1. Pengguna memilih mode di dock: `Text`, `Voice`, atau `Avatar`.
2. Pengguna mengetik pesan, atau menekan mikrofon dan berbicara.
3. FE mengirim `POST /recommend` berisi `conversation_id`, `text`,
   `input_modality`, dan `bandwidth`.
4. Backend mengekstrak konteks, menghitung skor, menyimpan pesan pengguna
   beserta metadata rekomendasi, lalu mengembalikan rekomendasi.
5. Karena pengguna sudah memilih mode dan tidak ada permintaan pindah,
   FE langsung memanggil `POST /confirm` dengan `decision=accept` dan
   `target_modality` sama dengan mode yang sedang dipakai. Ini **bukan**
   perpindahan otomatis; ini eksekusi jawaban pada mode yang sudah dipilih
   pengguna.
6. `/confirm` menghasilkan jawaban Qwen, lalu media bila perlu, dan menulis
   `evaluation_log`.

Catatan penting untuk dosen: pada chat normal, kartu rekomendasi tidak muncul.
Kartu hanya muncul saat wizard atau saat pengguna secara eksplisit meminta
pindah modalitas. Ini menghindari gangguan UI, tetapi jalur eksekusinya tetap
`/confirm`, bukan dispatch langsung dari `/recommend`.

Nuansa yang harus disebut jujur: pada chat normal, FE tetap memanggil
`/recommend` dan metadata rekomendasi tetap tersimpan, tetapi FE langsung
memanggil `/confirm` pada mode yang sudah dipilih pengguna. Artinya, untuk chat
biasa, pemilihan mode tetap manual; rekomendasi otomatis tidak dipaksakan ke
layar. Adaptasi yang terlihat sebagai kartu terjadi pada wizard dan permintaan
pindah eksplisit. Evaluasi performa tetap menguji rekomendasi engine karena
runner membaca `recommended_modality` dari `/recommend`, terlepas dari apakah
UI menampilkan kartu atau tidak.

Konsekuensi yang perlu diakui: chat normal tetap membayar latensi ekstraksi
Qwen meskipun rekomendasinya tidak ditampilkan. Ini salah satu sumber latensi
`/recommend` dan menjadi ruang optimasi berikutnya (misalnya caching atau
melewati ekstraksi saat mode sudah dipilih). Pada prototipe ini, ekstraksi tetap
dijalankan agar `detected_context` dan `modality_switch_detected` tercatat untuk
evaluasi.

### 3.2 Wizard “bantu pilih mode”

1. Pengguna menjawab lima pertanyaan: tujuan, situasi, urgensi, bandwidth, dan
   kenyamanan mengetik.
2. FE menyusun `wizardText`, yaitu kalimat ringkas dari jawaban, misalnya:
   “Mengerjakan tugas. Sendiri di ruang privat. Santai, tidak terburu-buru.
   Koneksi cepat. Ya, nyaman mengetik.”
3. FE mengirim `wizardText` **plus** field eksplisit `intent`, `situation`,
   `urgency`, `typing_comfortable`, dan `bandwidth` ke `/recommend`.
4. Backend memakai field eksplisit itu untuk menimpa hasil ekstraksi dan
   menandainya di `signals` sebagai `explicit:*`.
5. Kartu rekomendasi muncul. Pengguna memilih `accept` atau `reject`.
6. Wizard hanya memilih modalitas awal; setelah itu state dibersihkan dan
   percakapan berjalan di mode terpilih.

### 3.3 Permintaan pindah lewat teks

Contoh: “pindah ke voice” atau “pakai avatar saja”.

1. `engine._explicit_modality_request()` mendeteksi permintaan eksplisit.
2. Engine memberi bobot +1.00 dan **hard override** agar permintaan itu tidak
   kalah oleh akumulasi konteks lain.
3. Rekomendasi tetap dikembalikan dengan `requires_user_confirmation=true`.
4. FE menampilkan kartu; pengguna harus menekan setuju.
5. Baru setelah `/confirm` modalitas aktif berubah.

### 3.4 Pindah lewat tombol mode di tengah percakapan

1. FE memanggil `POST /switch/request` dengan `from_modality` dan
   `to_modality`.
2. Backend menyimpan pesan `switch_request` dan mengembalikan `switch_id`.
   Modalitas aktif **belum berubah**.
3. FE menampilkan konfirmasi.
4. `POST /switch/confirm` dengan `accept` mengaktifkan mode baru; `reject`
   mempertahankan mode lama. Keduanya dicatat di `evaluation_log`.
5. Permintaan yang sudah diputuskan tidak bisa diputuskan ulang (HTTP 409).

### 3.5 Alur evaluasi Tahap 5

1. Runner membaca `evaluation/scenarios.json`.
2. `POST /recommend` dengan teks skenario, `input_modality`, dan `bandwidth`.
3. Runner menyimpan `message_id`, rekomendasi, confidence, dan flag switch.
4. `POST /confirm` dengan keputusan yang sudah ditentukan skenario
   (`accept`/`reject`).
5. `GET /evaluations` mengambil baris log terbaru.
6. Runner menghitung metrik dan menulis `evaluation/results/latest.json` serta
   `latest.md`.

### 3.6 Sequence diagram ringkas

```mermaid
sequenceDiagram
    participant U as Pengguna
    participant FE as Frontend
    participant BE as Backend
    participant Q as Qwen/Ollama
    participant DB as Database

    U->>FE: teks / transkrip suara
    FE->>BE: POST /recommend
    BE->>Q: ekstraksi intent, urgency, situation
    Q-->>BE: label konteks
    BE->>BE: guardrail + skor engine
    BE->>DB: simpan pesan + metadata rekomendasi
    BE-->>FE: rekomendasi (belum eksekusi)
    alt pengguna menerima
        FE->>BE: POST /confirm accept
        BE->>Q: generate jawaban
        BE->>BE: TTS / avatar
        BE->>DB: evaluation_log
        BE-->>FE: jawaban + media
    else pengguna menolak
        FE->>BE: POST /confirm reject
        BE->>Q: generate jawaban di modalitas lama
        BE->>DB: evaluation_log
        BE-->>FE: jawaban + media
    end
```

---

## 4. Sumber input: teks, suara, avatar

### 4.1 Tabel provenance input

| Modalitas | Yang dilakukan pengguna | Ditangkap di | Yang dikirim ke backend | Arti `input_modality` |
|---|---|---|---|---|
| Text | Mengetik di textarea | `routing-demo.tsx` | `text` + `input_modality=text` | Mode aktif adalah teks |
| Voice | Berbicara ke mikrofon | Web Speech API browser | Transkrip teks + `input_modality=voice` | Mode aktif adalah suara |
| Avatar | Mengetik/bertranskrip seperti biasa | Textarea | Teks + `input_modality=avatar` | Mode aktif adalah avatar |
| Wizard | Menjawab lima pertanyaan | `routing-demo.tsx` | `wizardText` + field eksplisit | Mode awal dipilih dari rekomendasi |
| Evaluasi | Tidak ada pengguna manusia | `scenarios.json` | Teks skenario + label | Modalitas awal skenario |

### 4.2 Teks

Sumber teks yang benar-benar dipakai:

1. **Ketik manual** di textarea chat.
2. **Tombol contoh** (“Ringkas riset”, “Debug kode”, “Tanya cepat”,
   “Refleksi”) yang mengisi textarea.
3. **Wizard** yang menghasilkan `wizardText` dari label jawaban.
4. **Transkrip suara** dari Web Speech API, yang setelah masuk textarea
   diperlakukan sebagai teks biasa.
5. **`evaluation/scenarios.json`** saat runner evaluasi dijalankan.

Yang **tidak** menjadi sumber teks:

- Tidak ada upload PDF/dokumen.
- Tidak ada web scraping atau pencarian internet.
- Tidak ada vector database/RAG.
- Tidak ada corpus skripsi yang di-embed.
- Tidak ada fine-tuning dengan data pengguna.

Jadi jawaban teks dihasilkan oleh Qwen dari pengetahuan parametriknya sendiri,
ditambah ringkasan percakapan sebelumnya. Jika ditanya “sumber jawabannya dari
mana”, jawab: **generasi LLM + konteks percakapan**, bukan pengambilan dokumen.

### 4.3 Suara input

Jangan campur dua hal: `voice` sebagai **input** adalah STT (Web Speech API),
sedangkan `voice` sebagai **output** adalah TTS (Edge-TTS). Keduanya jalur dan
teknologi yang berbeda.

Jalur yang **aktif di UI**:

1. Pengguna menekan tombol mikrofon.
2. Browser membuat `SpeechRecognition`/`webkitSpeechRecognition` dengan
   `lang="id-ID"`, `continuous=true`, dan `interimResults=true`.
3. Browser mengirim audio ke layanan pengenalan suara browser/vendor.
4. Hasil transkrip dimasukkan ke textarea, menggantikan atau melanjutkan draft.
5. Saat pesan dikirim, yang dikirim ke backend adalah **teks transkrip** dengan
   `input_modality=voice`.

Konsekuensi:

- Tidak ada audio mentah yang dikirim ke backend pada jalur UI ini.
- Kualitas transkrip bergantung pada browser, mikrofon, dan koneksi.
- Chrome/Edge direkomendasikan; jika tidak didukung, pengguna dapat mengetik
  transkrip manual.
- Jika izin mikrofon ditolak atau tidak ada suara, UI menampilkan pesan error
  spesifik dan tetap membolehkan transkrip manual.

Jalur **opsional yang tersedia di backend tetapi belum dipanggil UI**:

- `POST /voice/transcribe` menerima upload audio.
- Backend memakai Faster-Whisper model `small`, device `cpu`,
  `compute_type=int8`, `beam_size=5`.
- Hasilnya `{text, language, duration}`.
- Endpoint ini bisa dipakai untuk jalur server-side, tetapi **bukan** jalur
  yang dipakai tombol mikrofon di demo saat ini.

Jawaban aman untuk dosen:

> “Pada demo, suara pengguna diubah menjadi teks oleh Web Speech API di browser.
> Backend menerima transkrip teks. Kami juga menyediakan endpoint Whisper
> server-side, tetapi UI demo belum memakainya.”

### 4.4 Avatar input

Tidak ada kamera, video, atau face tracking sebagai input. Pada mode avatar,
pengguna tetap mengetik atau bertranskrip. Yang berubah adalah cara jawaban
ditampilkan. Jadi jangan mengatakan “pengguna mengirim video ke sistem” —
itu tidak benar untuk prototipe ini.

### 4.5 Sinyal non-teks yang tetap dipakai

Selain teks, engine memakai:

| Sinyal | Sumber | Catatan |
|---|---|---|
| `bandwidth` | `navigator.connection` atau wizard | Bukan dari teks; bisa `unknown` |
| `input_modality` | Mode yang dipilih di UI | Dipakai untuk mendeteksi switch |
| `historical_preference` | Database preferensi percakapan | Hanya tie-breaker +0.12 |
| `typing_comfortable` | Wizard | Eksplisit, bukan tebakan |
| `intent/urgency/situation` | Teks + Qwen + guardrail, atau wizard | Bisa dikoreksi guardrail |
| `signals` | Jejak audit | Prefix `llm:`, `teknis:`, `guardrail:`, `explicit:` |

---

## 5. Sumber output: teks, suara, avatar

### 5.1 Tabel provenance output

| Mode | Isi jawaban | Media yang dibuat | Yang terlihat/didengar pengguna |
|---|---|---|---|
| Text | Qwen | Tidak ada | Teks di bubble jawaban |
| Voice | Qwen | MP3 dari Edge-TTS | Audio player + teks jawaban |
| Avatar | Qwen | MP3 dari Edge-TTS + renderer avatar | Audio + figur avatar + teks jawaban |

### 5.2 Teks jawaban

`_answer_with_context()` memanggil `text_qwen.chat_completion()` dengan:

- system prompt yang menjelaskan peran DISIAI,
- penegasan bahwa “routing multimodal” berarti text/voice/avatar, bukan
  transportasi,
- instruksi agar tidak mengarang situasi pengguna,
- modalitas aktif dan hint gaya jawaban,
- ringkasan percakapan sebelumnya.

Ringkasan konteks diambil dari maksimal 12 pesan terakhir, masing-masing
dipotong sekitar 300 karakter. Pesan yang sedang dijawab dikirim terpisah
sebagai `user_text` dan dikecualikan dari ringkasan agar tidak terduplikasi.
Tidak ada retrieval dokumen eksternal.

Hint gaya jawaban per modalitas:

| Mode | Hint ke LLM |
|---|---|
| Text | “Jawab dengan teks yang jelas dan terstruktur.” |
| Voice | “Jawab singkat, natural, dan enak didengar saat diucapkan.” |
| Avatar | “Jawab ramah, ekspresif, dan natural seperti percakapan tatap muka.” |

Karena hint berbeda, isi jawaban antar-modalitas bisa sedikit berbeda meskipun
konteksnya sama. Yang berbeda adalah gaya, bukan sumber pengetahuan.

Jika Qwen/Ollama tidak tersedia, `_answer_with_context()` mengembalikan pesan
fallback “(Mode demo: Qwen belum tersedia) ...”. Jawaban teks dan log tetap
tersimpan; ini disengaja agar demo tidak mati total.

### 5.3 Suara output

- Library: `edge_tts`.
- Voice default: `id-ID-GadisNeural`.
- Rate: `+0%`.
- Format: MP3.
- Lokasi: `disiai-backend/static/mock/out/<uuid>.mp3`.
- URL backend: `/media/mock/out/<uuid>.mp3`.
- URL frontend: `/api/disiai/media/mock/out/<uuid>.mp3` (proxy same-origin).

Edge-TTS adalah layanan sintesis suara online. Jika gagal (misalnya
`NoAudioReceived` atau WebSocket error), backend tidak menggagalkan seluruh
`/confirm`: error dicatat sebagai `voice_error`, jawaban teks tetap kembali, dan
pengguna bisa membaca jawaban. Perilaku fallback ini sudah diuji saat
pengembangan; pada run final, `voice_error_count=0`.

Yang harus dikatakan: **suara output adalah suara sintetis**, bukan rekaman
peneliti, bukan suara responden, dan bukan clone suara manusia.

### 5.4 Avatar output

Ada dua jalur:

#### Jalur A — mock (yang dipakai demo)

- `avatar_sadtalker.generate()` menyalin `static/mock/avatar.mp4` ke
  `static/mock/out/<uuid>.mp4`.
- Respons berisi `video_url`, `audio_url`, `mock=true`, dan `text`.
- Di frontend, `AvatarPlayer` menghitung:
  `useVideo = Boolean(videoSrc && !mock)`.
- Karena `mock=true`, video **tidak diputar** sebagai visual utama. Yang tampil
  adalah avatar CSS: kepala, badan, dan mulut yang diskalakan dari envelope
  audio TTS.
- Envelope dihitung dari RMS audio pada sekitar 40 fps, lalu mulut avatar
  bergerak mengikuti volume suara.

Jadi avatar yang terlihat di demo adalah **animasi placeholder yang sinkron
dengan audio**, bukan video lip-sync. File MP4 mock tetap tersedia sebagai
artefak/fallback, tetapi bukan tampilan utama saat `mock=true`.

#### Jalur B — SadTalker (opsional, tidak aktif pada run ini)

- `SADTALKER_ENABLED=false` pada konfigurasi run.
- Jika diaktifkan dan `SADTALKER_BIN` diisi, backend menjalankan SadTalker
  dengan `--driven_audio`, `--source_image`, `--result_dir`, dan `--still`.
- Hasilnya video lip-sync, `mock=false`.
- Di frontend, `useVideo` menjadi true dan video diputar loop, muted, dengan
  audio TTS sebagai sumber suara.

Batasan yang harus disebut:

- Tidak ada real-time video call.
- Tidak ada face cloning atau wajah manusia tertentu.
- Kualitas lip-sync SadTalker tidak dievaluasi karena tidak aktif.
- Avatar mock sengaja dipakai agar fokus penelitian tetap pada routing dan HITL,
  bukan pada kualitas rendering avatar.

### 5.5 Penyimpanan media

- MP3/MP4 ditulis ke `disiai-backend/static/mock/out/`.
- Backend menyajikan lewat mount `/media`.
- Frontend tidak mengakses backend langsung; proxy `/api/disiai/media/...`
  meneruskan byte dengan `Cache-Control: no-store`.
- File media tidak otomatis dibersihkan; pada prototipe ini peneliti bisa
  membersihkan folder `out/` secara manual.

---

## 6. Model dan komponen pemrosesan

| Komponen | Model/teknologi | Peran | Aktif pada run? |
|---|---|---|---|
| Ekstraksi konteks | Qwen 2.5 3B via Ollama (`qwen2.5:3b-instruct`) | Menghasilkan `intent`, `urgency`, `situation` dari teks | Ya |
| Guardrail | Aturan regex deterministik | Menimpa label LLM jika ada bukti kata kunci | Ya |
| Decision engine | Aturan bobot deterministik | Menghitung skor dan modalitas pemenang | Ya |
| Generasi jawaban | Qwen 2.5 3B via Ollama | Menghasilkan teks jawaban | Ya |
| TTS | Edge-TTS | Menghasilkan MP3 | Ya |
| STT server-side | Faster-Whisper `small` | Transkripsi audio lewat `/voice/transcribe` | Tersedia, tidak dipanggil UI |
| Avatar | Mock CSS + MP4 | Menampilkan figur dan audio | Ya, mode mock |
| Avatar lip-sync | SadTalker | Video lip-sync | Tidak (`SADTALKER_ENABLED=false`) |
| Database | SQLite default; Postgres/Neon saat `DATABASE_URL` diisi | Menyimpan pesan, preferensi, log | Ya, Postgres |
| Frontend | Next.js | Test client dan presentasi | Ya |

Catatan konfigurasi:

- Kode memiliki default `ollama_model=qwen2.5:7b-instruct`, tetapi `.env` yang
  dipakai run evaluasi menyetel `OLLAMA_MODEL=qwen2.5:3b-instruct`. Karena itu
  `/health` pada run melaporkan 3B untuk chat dan ekstraksi.
- Tidak ada training atau fine-tuning. Qwen sudah dilatih sebelumnya; penelitian
  ini memakai inferensi dan aturan.
- Jika Ollama tidak tersedia, `extract_context()` jatuh ke heuristik
  deterministik; jika Qwen gagal saat menjawab, `_dispatch` memakai jawaban
  fallback teks. Jadi sistem tetap bisa demo, tetapi kualitasnya lebih rendah.
- Provider bisa diganti ke endpoint OpenAI-compatible jika `OPENAI_BASE_URL`
  dan `OPENAI_API_KEY` diisi. Pada run ini keduanya kosong, jadi Ollama yang
  aktif.

---

## 7. API yang perlu dijelaskan

| Endpoint | Fungsi | Mengeksekusi jawaban? | HITL? |
|---|---|---|---|
| `POST /recommend` | Analisis konteks, skor skenario, klasifikasi kepuasan, rekomendasi | Tidak | Ya, kecuali auto-switch |
| `POST /confirm` | Terapkan `accept`/`reject`, hasilkan jawaban + media, tulis log | Ya | Ya |
| `POST /switch/request` | Buat permintaan pindah tertunda | Tidak | Ya |
| `POST /switch/confirm` | Aktifkan/batalkan permintaan pindah | Tidak menghasilkan jawaban baru | Ya |
| `GET /interaction/state` | Baca streak dan konfigurasi eskalasi | Tidak | Tidak |
| `POST /interaction/undo` | Batalkan auto-switch terakhir | Tidak | Tidak |
| `POST /voice/transcribe` | Upload audio ke Faster-Whisper | Tidak | Tidak relevan |
| `GET /health` | Status model, DB, media, konfigurasi eskalasi | Tidak | Tidak |
| `GET /conversations` | Daftar percakapan | Tidak | Tidak |
| `GET /conversations/{id}/messages` | Riwayat pesan | Tidak | Tidak |
| `GET /evaluations` | Baca `evaluation_log` | Tidak | Tidak |
| `GET /media/...` | Sajikan MP3/MP4 | Tidak | Tidak |

### 7.1 `POST /recommend`

Request utama:

```json
{
  "conversation_id": "disiai-...",
  "text": "Saya sedang menyetir, butuh jawaban cepat",
  "input_modality": "text",
  "bandwidth": "high",
  "use_llm": true,
  "intent": null,
  "urgency": null,
  "situation": null,
  "typing_comfortable": null
}
```

Field `intent`, `urgency`, `situation`, dan `typing_comfortable` diisi hanya
oleh wizard. Jika diisi, nilainya menimpa hasil ekstraksi dan ditandai
`explicit:*` pada `signals`.

Response utama:

```json
{
  "conversation_id": "disiai-...",
  "message_id": 123,
  "current_modality": "text",
  "detected_context": {
    "intent": "quick_question",
    "urgency": "high",
    "situation": "hands_free",
    "bandwidth": "high",
    "historical_preference": null,
    "typing_comfortable": null,
    "signals": ["hands_free:menyetir", "urgent:cepat"]
  },
  "recommended_modality": "voice",
  "modality_switch_detected": true,
  "from_modality": "text",
  "to_modality": "voice",
  "reason": "Rekomendasi Voice: ... Skor: text=0.00, voice=1.50, avatar=0.10.",
  "confidence": 0.95,
  "scores": {"text": 0.0, "voice": 1.5, "avatar": 0.1},
  "scenario_scores": {
    "hands_free": {"text": 0.0, "voice": 0.75, "avatar": 0.0},
    "mendesak_singkat": {"text": 0.0, "voice": 0.75, "avatar": 0.0},
    "bandwidth_tinggi": {"text": 0.0, "voice": 0.0, "avatar": 0.1}
  },
  "active_scenarios": ["hands_free", "mendesak_singkat", "bandwidth_tinggi"],
  "escalation_level": 2,
  "interaction": {
    "assessed": true,
    "satisfaction": {"label": "dissatisfied", "score": 0.14, "source": "llm"},
    "dissatisfaction_streak": 4,
    "threshold": 5,
    "auto_switch": null
  },
  "auto_switch": null,
  "requires_user_confirmation": true
}
```

Yang perlu ditekankan:

- `recommended_modality` bukan modalitas aktif. Modalitas aktif masih
  `current_modality`.
- `scenario_scores` hanya merinci asal skor; jumlahnya sama dengan `scores`
  dan tidak mengubah pemenang.
- `requires_user_confirmation` bernilai `true` pada jalur normal. Nilainya
  `false` hanya pada respons yang memuat `auto_switch.applied=true`.
- Backend menyimpan pesan pengguna dan metadata rekomendasi, tetapi belum
  menghasilkan jawaban.

### 7.2 `POST /confirm`

Request:

```json
{
  "conversation_id": "disiai-...",
  "message_id": 123,
  "decision": "accept",
  "target_modality": null
}
```

Perilaku:

- `accept` → target = `target_modality` jika diisi; jika tidak, rekomendasi.
- `reject` → target = modalitas input asli.
- Backend tetap menghasilkan jawaban pada target tersebut. Jadi `reject`
  bukan “tidak menjawab”; artinya “tetap di modalitas lama, lalu jawab di sana”.
- `accept` merekam preferensi percakapan.
- `evaluation_log` selalu ditulis, baik `accept` maupun `reject`.

Response:

```json
{
  "decision": "accept",
  "active_modality": "voice",
  "answer": "...",
  "media": {
    "audio_url": "/media/mock/out/....mp3",
    "voice": "id-ID-GadisNeural",
    "fallback": false
  },
  "context_summary": "...",
  "evaluation_id": 45,
  "switching_latency_ms": 25088
}
```

### 7.3 `POST /switch/request` dan `/switch/confirm`

`/switch/request` tidak mengubah mode aktif. Ia hanya menyimpan
`switch_request` dan mengembalikan `switch_id`. `/switch/confirm` menerapkan
keputusan. Jika `switch_id` sudah pernah diputuskan, backend mengembalikan
HTTP 409.

### 7.4 `POST /voice/transcribe`

Endpoint multipart untuk audio. Mengembalikan transkrip, bahasa, dan durasi.
Endpoint ini **tidak** dipanggil oleh tombol mikrofon di UI demo; UI memakai
Web Speech API. Jelaskan ini jika dosen menemukan endpoint tersebut di kode.

### 7.5 `GET /evaluations`

Mengembalikan baris `evaluation_log`, termasuk `detected_context`,
`recommended_modality`, `user_decision`, `switching_latency_ms`,
`target_modality`, `reason`, `confidence`, `modality_switch_detected`,
`from_modality`, dan `to_modality`.

### 7.6 `GET /interaction/state` dan `POST /interaction/undo`

`/interaction/state?conversation_id=...` mengembalikan `modality`,
`dissatisfaction_streak`, `last_label`, `last_score`, `last_reason`, ambang,
dan status auto-switch.

`/interaction/undo` menerima:

```json
{
  "conversation_id": "disiai-...",
  "to_modality": "text"
}
```

Endpoint ini mengembalikan modalitas ke nilai sebelumnya dan mereset streak.
Tindakan undo dicatat di `evaluation_log` dengan `user_decision="undo"`, dan
baris auto-switch sebelumnya tidak dihapus; keduanya tetap menjadi riwayat.

---

## 8. HITL dan pencatatan keputusan

### 8.1 Matriks keputusan

| Rekomendasi | Keputusan | Modalitas aktif setelahnya | Jawaban dihasilkan? |
|---|---|---|---|
| Voice | `accept` | Voice | Ya, audio |
| Voice | `reject` | Text (input asli) | Ya, teks |
| Avatar | `accept` | Avatar | Ya, audio + avatar |
| Avatar | `reject` | Text (input asli) | Ya, teks |
| Text | `accept` | Text | Ya, teks |
| Text | `reject` | Text (input asli) | Ya, teks |
| Auto-switch (streak ≥ 5) | Tanpa kartu HITL | Target eskalasi | Ya, di target baru; dapat diurungkan |

### 8.2 Mengapa accept rate hanya 72,2%?

Karena 5 dari 18 skenario memang dirancang untuk menolak:

- `T05_analytical_reject`
- `V04_short_question_reject`
- `A04_facetime_reject`
- `E01_ambiguous_waiting`
- `E03_conflict`

Penolakan tetap dicatat. Jadi 72,2% bukan kegagalan, melainkan bukti bahwa
HITL benar-benar bisa menolak rekomendasi.

### 8.3 Contoh HITL yang kuat

`E03_conflict` adalah kasus konflik: pengguna sedang di ruang publik, ingin
curhat, dan bandwidth rendah. Engine merekomendasikan avatar, tetapi pengguna
menolak. Target eksekusi tetap text. Ini menunjukkan bahwa rekomendasi engine
bukan perintah dan keputusan manusia benar-benar mengubah hasil.

### 8.4 Field `evaluation_log`

| Field | Isi |
|---|---|
| `timestamp` | Waktu UTC |
| `conversation_id` | ID percakapan |
| `detected_context` | JSON konteks + signals |
| `recommended_modality` | Rekomendasi engine |
| `user_decision` | `accept`/`reject` |
| `switching_latency_ms` | Waktu dari rekomendasi sampai keputusan |
| `target_modality` | Modalitas yang benar-benar dieksekusi |
| `reason` | Alasan rekomendasi |
| `confidence` | Confidence engine |
| `modality_switch_detected` | Apakah from ≠ to, termasuk auto-switch |
| `from_modality` / `to_modality` | Arah switch; pada auto-switch diambil dari `auto_switch` |

`messages.metadata` menyimpan tambahan `scenario_scores`, `active_scenarios`,
`interaction` (label kepuasan, streak), dan `auto_switch` untuk audit per turn.

Yang tidak disimpan di `evaluation_log`: isi lengkap pesan pengguna. Isi pesan
disimpan di tabel `messages`; `evaluation_log` menyimpan konteks dan keputusan
untuk analisis.

---

## 9. Penyimpanan, privasi, dan batasan operasional

### 9.1 Database

`conversation_id` dibuat oleh frontend saat percakapan baru dimulai
(`disiai-<uuid>`); backend tidak menerbitkan token sesi terpisah.

Default: SQLite `disiai-backend/disiai.db`.

Jika `DATABASE_URL` diisi: Postgres/Neon dengan schema `disiai` (bukan schema
`public`), agar tidak bertabrakan dengan tabel frontend.

Tabel:

| Tabel | Isi |
|---|---|
| `conversations` | ID, waktu dibuat, waktu diperbarui |
| `messages` | Role, modalitas, konten, metadata JSON, waktu |
| `preferences` | Preferensi modalitas per percakapan + count |
| `interaction_state` | Modalitas aktif, streak ketidakpuasan, label terakhir |
| `evaluation_log` | Keputusan, konteks, latensi, switch |

### 9.2 Privasi

- Kredensial (`OPENAI_API_KEY`, `DATABASE_URL`, dll.) hanya dibaca backend dari
  `.env`; tidak dikirim ke browser.
- Frontend memanggil proxy same-origin `/api/disiai/*`; browser tidak tahu URL
  backend internal.
- Tidak ada autentikasi pada API prototipe ini. Akses tidak dibatasi per
  pengguna, sehingga siapa pun yang bisa menjangkau API dapat membaca daftar
  percakapan. Ini batasan prototipe, bukan klaim sistem produksi.
- Data usability mentah (CSV responden) tidak boleh di-commit. Folder
  `evaluation/usability/data/` sudah memiliki `.gitignore` untuk `*.csv`.
- Hasil dummy usability yang pernah dibuat untuk uji pipeline berada di temp
  dan **tidak boleh dikutip** sebagai hasil penelitian.

### 9.3 Batasan operasional

- Backend menjalankan model lokal; latensi tergantung CPU/GPU dan cache model.
- TTS membutuhkan koneksi ke layanan Edge-TTS.
- Web Speech API membutuhkan browser yang mendukung dan umumnya koneksi
  internet.
- Media tidak di-stream; file dibuat dulu, baru dikirim.
- Tidak ada mekanisme retry otomatis untuk TTS; kegagalan dikembalikan sebagai
  `voice_error`.

---

## 10. Evaluasi performa dan usability

### 10.1 Desain performa

- 18 skenario di `evaluation/scenarios.json`.
- Skenario ditulis peneliti untuk menguji aturan, bukan diambil dari log
  pengguna nyata.
- 15 skenario berlabel masuk metrik akurasi: 5 target text, 5 voice, 5 avatar.
- 3 skenario eksploratif (`E01`–`E03`) tidak masuk akurasi; dipakai sebagai
  temuan kualitatif.
- Setiap skenario memakai `conversation_id` unik agar preferensi historis tidak
  mencemari skenario lain.
- Runner hanya memanggil API publik; tidak mengubah engine.
- Baseline statis dihitung dari label yang sama, tanpa memanggil engine.
- Angka pada 10.2–10.5 berasal dari run **2 Desember 2026**, sebelum classifier
  kepuasan dan auto-switch revisi 3 aktif penuh. Angka ini adalah hasil jalur
  rekomendasi, bukan hasil akhir revisi.
- Jalur eskalasi diuji terpisah dengan `evaluation/run_escalation.py`.

### 10.2 Hasil utama

| Metrik | Nilai |
|---|---|
| Akurasi rekomendasi (15 skenario) | 100,0% (15/15) |
| Akurasi deteksi switch | 100,0% (15/15) |
| Akurasi ekstraksi intent | 100,0% |
| Akurasi ekstraksi urgency | 100,0% |
| Akurasi ekstraksi situation | 100,0% |
| Tingkat penerimaan (`accept`) | 72,2% (13/18) |
| HITL dipatuhi (jalur rekomendasi awal) | 18/18 |
| Keputusan user sesuai eksekusi | 18/18 |
| `evaluation_log` tersimpan | 18/18 |

Klaim HITL 18/18 **tidak** mencakup jalur eskalasi otomatis. Jalur itu diuji
terpisah dan hasilnya dilaporkan di 10.5.1.

### 10.3 Baseline

| Sistem | Akurasi modalitas | Benar/total |
|---|---|---|
| Statis: pertahankan modalitas input | 13,3% | 2/15 |
| Statis: selalu text | 33,3% | 5/15 |
| Statis: selalu voice | 33,3% | 5/15 |
| Statis: selalu avatar | 33,3% | 5/15 |
| Adaptif DISIAI | 100,0% | 15/15 |

Baseline statis tidak punya latensi rekomendasi karena tidak memanggil engine.
Angka 33,3% adalah chance level karena label terbagi rata 5/5/5.

### 10.4 Latensi

Satuan milidetik.

| Sumber | n | Min | Rata-rata | Median | P95 | Maks |
|---|---|---|---|---|---|---|
| `recommend_client` | 18 | 7.985 | 11.963,8 | 11.715,0 | 17.141,8 | 19.963 |
| `confirm_client` | 18 | 7.232 | 26.228,3 | 24.865,0 | 39.586,0 | 51.333 |
| `stored_switching` | 18 | 7.971 | 26.426,4 | 25.447,0 | 40.341,5 | 48.958 |

Interpretasi:

- `/recommend` 8–20 detik karena ekstraksi Qwen 3B.
- `/confirm` lebih lama karena generasi jawaban + TTS + pembuatan media.
- Avatar paling mahal: rata-rata `confirm` 31,6 detik, maksimum 51,3 detik.
- Ini mesin lokal saat evaluasi, bukan lingkungan produksi.
- Sejak revisi, `/recommend` dapat memanggil Qwen dua kali (ekstraksi +
  klasifikasi kepuasan) pada turn setelah jawaban pertama. Latensi pasca-revisi
  **belum diukur**; angka di tabel adalah batas bawah, bukan hasil akhir.

### 10.5 Ablation tiga run

| Run | Konfigurasi | Akurasi modality | Akurasi switch | Catatan |
|---|---|---|---|---|
| A | Qwen 3B murni, sebelum guardrail | 73,3% | 86,7% | 4 mismatch; LLM mengarang situasi |
| B | Heuristik deterministik (`--use-llm false`) | 100% | 100% | Rule engine; `recommend` ~1,4 detik |
| C | Qwen 3B + guardrail (final) | 100% | 100% | LLM aktif; sinyal eksplisit menimpa label LLM |

Run A adalah pembanding historis sebelum guardrail dan sebelum relabeling
`situation=unknown`. Jangan membandingkan Run A seolah-olah konfigurasinya sama
persis dengan Run C.

### 10.5.1 Validasi jalur eskalasi otomatis

`evaluation/run_escalation.py` membangun percakapan sintetis dan memakai
fallback leksikon deterministik (`--use-llm false`). Hasil run 11 Desember 2026:

| Kasus | Yang diuji | Hasil |
|---|---|---|
| `text_to_voice` | 5 respons tidak memuaskan | Switch pada turn 5 ke voice; log tercatat; undo berhasil |
| `satisfied_resets_streak` | 3 tidak puas → puas → 3 tidak puas | Tidak ada switch; streak direset |
| `negation_skips_voice` | 5 tidak puas + "jangan pakai suara" | Voice dilewati; switch ke avatar |

Ringkasan: **3/3 kasus lulus**, ambang **5**, sumber penilaian `heuristic`.
Rincian: `evaluation/results/escalation_latest.md`. Uji ini membuktikan
mekanisme, bukan akurasi Qwen atau penerimaan pengguna.

### 10.6 Mengapa 100% belum membuktikan generalisasi

Alasannya:

1. 15 skenario masih kecil.
2. Skenario dan aturan disetel oleh peneliti yang sama.
3. Tidak ada train/test split yang ketat; ini **in-sample**.
4. Tidak ada run berulang untuk mengukur stabilitas.
5. Label skenario ditentukan peneliti; belum ada second coder atau
   inter-annotator agreement.
6. Tidak ada pembanding manusia yang memilih modalitas secara manual pada
   evaluasi performa.
7. Tiga skenario eksploratif justru menunjukkan kelemahan: kalimat ambigu,
   pesan netral sangat pendek, dan konflik prioritas.
8. Kualitas faktual jawaban Qwen tidak dinilai; evaluasi fokus pada routing,
   HITL, dan pencatatan keputusan, bukan pada kebenaran isi jawaban.

Kalimat aman:

> “Angka 100% menunjukkan kecocokan terhadap 15 label skenario yang dipakai
> untuk menyetel aturan. Ini belum bukti generalisasi. Evaluasi berikutnya
> perlu skenario baru dan responden nyata.”

### 10.7 Usability

Status: **belum dijalankan**. Yang tersedia:

- `evaluation/usability/README.md` — SOP dan aturan data.
- `evaluation/usability/instrumen.md` — consent, tugas, SUS, observasi.
- Template CSV `data/tasks.csv` dan `data/sus.csv` (hanya header).
- `analyze_usability.py` — analisis success, waktu, SUS, Wilcoxon.

Rencana: 5–8 responden (ideal 8), within-subject, kondisi manual vs adaptif,
tiga tugas per kondisi, System Usability Scale (SUS), dan wawancara singkat.
Karena belum ada data, tidak boleh ada klaim “pengguna lebih suka” atau
“SUS tinggi”.

---

## 11. Bank pertanyaan dosen dan jawaban singkat

### A. Sumber data dan model

**1. “Teks ini ambil dari mana?”**

> Dari input pengguna di textarea, dari jawaban wizard, dari contoh prompt, dan
> dari `scenarios.json` saat evaluasi. Tidak ada corpus eksternal, tidak ada
> RAG, dan tidak ada scraping. Jawaban dihasilkan Qwen dari pengetahuan
> parametrik plus ringkasan percakapan.

**2. “Suara ini ambil dari mana? Apakah merekam suara responden?”**

> Tidak. Suara input berasal dari mikrofon yang diubah menjadi transkrip oleh
> Web Speech API browser. Suara output berasal dari Edge-TTS dengan voice
> `id-ID-GadisNeural`. Tidak ada rekaman manusia atau clone suara.

**3. “Avatar ini dari mana? Apakah wajah asli?”**

> Avatar demo adalah placeholder CSS yang mulutnya dianimasikan dari envelope
> audio. File `avatar.mp4` disalin sebagai artefak, tetapi tidak diputar saat
> `mock=true`; SadTalker adalah jalur opsional yang tidak aktif. Tidak ada wajah
> manusia asli, tidak ada face cloning, dan tidak ada real-time video call.

**4. “Apakah model dilatih dengan data Anda?”**

> Tidak. Tidak ada fine-tuning. Qwen 2.5 3B sudah dilatih sebelumnya; penelitian
> ini memakai inferensi, aturan deterministik, dan guardrail. 18 skenario adalah
> data evaluasi, bukan data latih.

**5. “Kenapa pakai Qwen 2.5 3B?”**

> Karena cukup kecil untuk berjalan lokal lewat Ollama, mendukung Bahasa
> Indonesia dengan baik, dan bisa dipakai untuk ekstraksi konteks serta generasi
> jawaban tanpa biaya API. Kelemahannya, model 3B kadang mengarang situasi;
> karena itu ada guardrail deterministik.

**6. “Apakah bisa diganti ke GPT/Claude?”**

> Bisa. `text_qwen.py` mendukung endpoint OpenAI-compatible. Jika
> `OPENAI_BASE_URL` dan `OPENAI_API_KEY` diisi, adapter itu menggantikan Ollama.
> Pada run evaluasi, yang aktif adalah Ollama.

**7. “Apakah sistem punya RAG atau database dokumen?”**

> Tidak. Yang disimpan adalah percakapan, preferensi, dan evaluation log. Tidak
> ada vector database atau retrieval dokumen. Konteks yang dikirim ke LLM adalah
> ringkasan maksimal 12 pesan terakhir.

### B. Arsitektur dan HITL

**8. “Apa yang otomatis dan apa yang manual?”**

> Otomatis: ekstraksi konteks, skor per skenario, rekomendasi, deteksi switch,
> klasifikasi kepuasan, pembuatan jawaban dan media. Manual: keputusan menerima
> atau menolak rekomendasi lewat `/confirm`. Eksepsinya adalah eskalasi
> otomatis setelah 5 respons tidak memuaskan; keputusan itu dicatat dan dapat
> diurungkan.

**9. “Di mana HITL-nya?”**

> Di `/recommend` vs `/confirm`, dan di `/switch/request` vs `/switch/confirm`.
> `/recommend` hanya menyimpan rekomendasi; `/confirm` yang mengeksekusi dan
> menulis log. Jalur eskalasi otomatis adalah eksepsi terbatas yang diuji
> terpisah, bukan bagian dari klaim HITL 18/18.

**9b. “Kalau sistem menilai interaksi kurang memuaskan, apa yang terjadi?”**

> Pesan pengguna berikutnya dinilai terhadap jawaban asisten sebelumnya.
> `dissatisfied` menambah streak, `satisfied` mereset, `neutral` mempertahankan.
> Setelah streak mencapai 5, sistem naik satu tingkat (`text → voice →
> avatar`), memberi notifikasi, mencatat alasan di `evaluation_log`, dan
> menyediakan tombol kembali. Ini yang dimaksud inisiatif sistem pada revisi
> bimbingan, bukan user meminta pindah.

**10. “Kalau user menolak, apakah sistem tetap menjawab?”**

> Ya. `reject` berarti tetap di modalitas lama, lalu jawaban dihasilkan di
> modalitas itu. Penolakan tetap dicatat di `evaluation_log`.

**11. “Apa arti `modality_switch_detected`?”**

> Itu penanda bahwa rekomendasi berbeda dari modalitas input. Pada jalur normal
> perpindahan baru terjadi setelah `accept`; pada auto-switch, nilainya juga
> `true` dan perpindahan sudah dieksekusi sistem (dengan log dan undo).

**12. “Apa itu confidence dan apakah dipakai sebagai ambang?”**

> Confidence adalah skor pemenang dibagi total skor, di-clamp 0,55–0,95; untuk
> permintaan eksplisit nilainya 0,95. Confidence tidak dipakai sebagai ambang
> switch. Selama from ≠ to, flag switch true.

**12b. “Bagaimana skor per skenario dihitung?”**

> Setiap aturan dimasukkan ke satu skenario/tugas (mis. `teknis_analitis`,
> `hands_free`, `interpersonal`). `scenario_scores[s][m]` adalah jumlah bobot
> modalitas `m` pada skenario `s`. Total `scores[m]` adalah jumlah seluruh
> skenario. Implementasinya menjaga `sum(scenario_scores) == scores`, sehingga
> rincian ini tidak mengubah pemenang dan bisa diaudit.

**13. “Bagaimana jika semua modalitas dinegasikan?”**

> Engine mengembalikan ke himpunan penuh karena tidak ada batasan yang bisa
> dipenuhi. Ini keputusan desain agar sistem tidak error; pengguna tetap bisa
> menolak rekomendasi lewat HITL.

**14. “Bagaimana kalau Qwen salah menebak situasi?”**

> Guardrail deterministik menimpa label LLM jika ada bukti kata kunci. Jika tidak
> ada bukti, `situation=unknown`, bukan `private`. Ini mencegah bonus avatar
> tanpa dasar. Jejaknya terlihat di `signals` dengan prefix `guardrail:`.

### C. Evaluasi dan angka

**15. “Kenapa akurasi 100%? Apakah terlalu bagus?”**

> Karena 15 skenario masih in-sample dan aturan disetel terhadap skenario itu.
> Ini bukan bukti generalisasi. Kami justru melaporkan Run A sebelum guardrail
> (73,3%) dan tiga skenario eksploratif yang menunjukkan kelemahan.

**16. “Apa bedanya 18 skenario dan 15 skenario berlabel?”**

> 15 skenario punya label target dan masuk akurasi. 3 skenario eksploratif
> (`E01`–`E03`) sengaja tidak diberi label target; hasilnya dipakai sebagai
> temuan kualitatif, bukan metrik akurasi.

**17. “Kenapa accept rate hanya 72,2%?”**

> Karena 5 dari 18 skenario memang dirancang untuk menolak. Penolakan adalah
> bukti HITL bekerja, bukan kegagalan sistem.

**18. “Kenapa latensinya 12–26 detik?”**

> `/recommend` memanggil Qwen 3B untuk ekstraksi (8–20 detik). `/confirm`
> menambahkan generasi jawaban, TTS, dan media (rata-rata 26 detik). Ini mesin
> lokal, bukan produksi. Mode heuristik tanpa LLM bisa ~1,4 detik untuk
> rekomendasi, tetapi kualitas ekstraksi lebih rendah pada kasus ambigu.
> Setelah revisi, turn lanjutan dapat memanggil Qwen sekali lagi untuk
> klasifikasi kepuasan, sehingga latensi pasca-revisi belum diukur dan angka
> lama adalah batas bawah.

**19. “Apakah 100% berarti lebih baik dari manusia?”**

> Tidak. Baseline manusia yang memilih modalitas manual belum diuji pada
> evaluasi performa. Baseline yang ada hanya sistem statis. Perbandingan dengan
> manusia akan masuk usability testing, yang belum dijalankan.

**20. “Apa kontribusi penelitian ini, bukan sekadar memakai LLM?”**

> Kontribusinya adalah middleware routing yang menggabungkan ekstraksi konteks,
> guardrail yang auditable, decision engine deterministik, protokol HITL untuk
> switch, dan evaluation harness yang mencatat keputusan serta latensi. Ini bukan
> klaim model baru.

### D. Scope dan batasan

**21. “Kenapa avatar-nya mock?”**

> Karena fokus penelitian ada pada routing dan HITL, bukan kualitas lip-sync.
> SadTalker berat dan tidak stabil untuk demo lokal. Mock memisahkan kualitas
> rendering avatar dari logika routing, sehingga eksperimen tetap terkontrol.
> Ini dijelaskan sebagai batasan.

**22. “Apakah ini real-time?”**

> Tidak. Request bersifat sinkron: rekomendasi, generasi jawaban, TTS, dan media
> dibuat dulu, baru dikirim. Tidak ada streaming token atau real-time video.

**23. “Apakah sistem aman untuk data sensitif?”**

> Belum. Ini prototipe tanpa autentikasi; percakapan disimpan di database lokal
> atau Neon. Kredensial hanya di server, tetapi ini bukan klaim sistem produksi.
> Untuk data sensitif perlu auth, enkripsi, retensi, dan audit tambahan.

**24. “Apakah bisa dipakai offline?”**

> Tidak sepenuhnya. Qwen/Ollama bisa lokal, tetapi Edge-TTS dan Web Speech API
> membutuhkan koneksi. Jika TTS gagal, jawaban teks tetap tampil; jika Web
> Speech API tidak tersedia, pengguna bisa mengetik transkrip manual.

**25. “Apakah pengguna bisa memakai bahasa selain Indonesia?”**

> Secara teknis Qwen multibahasa, tetapi evaluasi, prompt, Web Speech API
> (`id-ID`), dan TTS disetel untuk Bahasa Indonesia. Belum ada evaluasi untuk
> bahasa lain.

### E. Demo dan implementasi

**26. “Di mana saya bisa melihat buktinya di kode?”**

> Mulai dari `disiai-backend/main.py` untuk endpoint, `extractor.py` untuk
> ekstraksi, `engine.py` untuk skor dan tangga eskalasi, `interaction.py` untuk
> klasifikasi kepuasan dan auto-switch, `handlers/` untuk teks/TTS/avatar, dan
> `routing-demo.tsx` untuk UI serta Web Speech API. Bukti uji ada di
> `disiai-backend/tests/` dan `evaluation/results/escalation_latest.md`.

**27. “Kenapa ada endpoint Whisper kalau UI tidak memakainya?”**

> Endpoint itu disediakan untuk jalur STT server-side, tetapi tombol mikrofon
> demo memakai Web Speech API agar transkrip langsung masuk ke textarea. Ini
> perbedaan antara komponen yang tersedia dan jalur yang aktif di UI.

**28. “Apakah video demo itu rekaman interaksi asli?”**

> Video `docs/demo/demo-disiai-slideshow.mp4` adalah slideshow dari screenshot
> asli, bukan rekaman layar kontinu dan bukan video AI. Untuk bukti interaksi
> langsung, jalankan backend + frontend dan demo alurnya.

**29. “Bagaimana cara mereproduksi hasil evaluasi?”**

> Jalankan backend di `127.0.0.1:8000`, lalu dari root repo:
> `python evaluation/run_evaluation.py` untuk 18 skenario rekomendasi, dan
> `python evaluation/run_escalation.py --use-llm false` untuk jalur eskalasi.
> Hasil rekomendasi menimpa `evaluation/results/latest.json`/`latest.md`;
> hasil eskalasi menimpa `escalation_latest.json`/`escalation_latest.md`.
> Untuk mode deterministik rekomendasi:
> `python evaluation/run_evaluation.py --use-llm false`.

**30. “Apa yang belum selesai?”**

> Usability testing dengan responden nyata dan Deliverable 6 (naskah) masih
> menunggu data/format kampus. Performa sudah diukur, tetapi belum ada bukti
> generalisasi dan belum ada perbandingan langsung dengan manusia.

**31. “Apakah jawaban Qwen dinilai benar?”**

> Tidak pada evaluasi ini. Yang diukur adalah akurasi routing, deteksi switch,
> kepatuhan HITL, dan pencatatan log. Kualitas faktual jawaban Qwen adalah
> batasan terpisah dan belum dievaluasi.

---

## 12. Kalimat yang aman dan yang harus dihindari

| Jangan mengatakan | Katakan |
|---|---|
| “Sistem mengambil jawaban dari internet.” | “Jawaban dihasilkan Qwen dari pengetahuan parametrik + ringkasan percakapan; tidak ada RAG.” |
| “Model dilatih dengan 18 skenario.” | “18 skenario adalah data evaluasi; tidak ada fine-tuning.” |
| “Suara pengguna dikirim ke Whisper.” | “UI memakai Web Speech API; endpoint Whisper tersedia tetapi belum dipakai UI.” |
| “Avatar-nya real-time lip-sync.” | “Avatar demo adalah placeholder CSS yang sinkron dengan audio; SadTalker opsional dan tidak aktif.” |
| “Akurasi 100% membuktikan sistem general.” | “100% masih in-sample pada 15 skenario; belum bukti generalisasi.” |
| “Usability sudah terbukti.” | “Usability belum dijalankan; yang ada baru protokol dan template.” |
| “Sistem otomatis memindahkan modalitas.” | “Jalur normal hanya mendeteksi dan merekomendasikan. Auto-switch hanya terjadi setelah 5 respons tidak memuaskan, tercatat, dan dapat diurungkan.” |
| “Pengguna mengirim video untuk mode avatar.” | “Mode avatar adalah presentasi output; input pengguna tetap teks/transkrip.” |

---

## 13. Checklist demo saat bimbingan

1. Jalankan backend:

   ```powershell
   cd disiai-backend
   .\.venv\Scripts\python -m uvicorn main:app --host 127.0.0.1 --port 8000
   ```

2. Jalankan frontend:

   ```powershell
   cd disiai-frontend
   corepack pnpm dev
   ```

3. Buka `http://localhost:3000/disiai`.

4. Cek `GET /health` atau indikator topbar:
   - `llm_provider=ollama`
   - `llm_model=qwen2.5:3b-instruct`
   - `database_ready=true`
   - `mock_video_ready=true`

5. Demo yang disarankan:
   - Wizard → jawab lima pertanyaan → tunjukkan kartu rekomendasi dan skor.
   - Tekan `reject` pada satu kasus, lalu tunjukkan log tetap tercatat.
   - Ketik “pindah ke voice” → tunjukkan hard override tetap lewat HITL.
   - Pindah mode lewat tombol → tunjukkan `/switch/request` belum mengubah mode.
   - Mode voice → tunjukkan audio player dan transkrip.
   - Mode avatar → jelaskan bahwa figur adalah placeholder CSS yang bergerak
     mengikuti audio, bukan lip-sync video.

6. Jika Qwen/Ollama mati:
   - Jangan panik; jawaban fallback akan muncul.
   - Jelaskan bahwa arsitektur punya fallback, tetapi kualitas jawaban turun.
   - Untuk demo performa, pastikan Ollama aktif sebelum sesi.

---

## 14. Peta file untuk menjawab “mana buktinya?”

| Pertanyaan | File |
|---|---|
| Endpoint dan HITL | `disiai-backend/main.py` |
| Ekstraksi konteks + guardrail | `disiai-backend/extractor.py` |
| Skor dan aturan | `disiai-backend/engine.py` |
| Klasifikasi kepuasan + auto-switch | `disiai-backend/interaction.py` |
| Unit test eskalasi | `disiai-backend/tests/test_engine_escalation.py` |
| Prompt jawaban | `disiai-backend/handlers/text_qwen.py` |
| TTS dan STT | `disiai-backend/handlers/voice_whisper.py` |
| Avatar mock/SadTalker | `disiai-backend/handlers/avatar_sadtalker.py` |
| Penyimpanan dan log | `disiai-backend/memory.py`, `db.py`, `logger.py` |
| UI, Web Speech API, player | `disiai-frontend/components/disiai/routing-demo.tsx` |
| Proxy same-origin | `disiai-frontend/app/api/disiai/*` |
| Skenario evaluasi | `evaluation/scenarios.json` |
| Runner dan metrik | `evaluation/run_evaluation.py`, `evaluation/README.md` |
| Runner jalur eskalasi | `evaluation/run_escalation.py`, `evaluation/results/escalation_latest.md` |
| Hasil performa | `evaluation/results/latest.md`, `latest.json` |
| Ringkasan performa + usability | `docs/performa-usability.md` |
| Variabel konteks | `docs/variabel-konteks.md` |
| Model decision engine | `docs/decision-engine.md` |
| Diagram | `DIAGRAMS.md`, `docs/system-flow.svg`, `docs/switch-mechanism.svg` |

---

## 15. Satu paragraf penutup untuk bimbingan

DISIAI adalah prototipe middleware yang memilih modalitas interaksi
Text/Voice/Avatar berdasarkan konteks yang diekstrak dari teks dan sinyal
perangkat. Teks input berasal dari pengguna, wizard, atau skenario evaluasi;
suara input berasal dari mikrofon yang ditranskrip oleh Web Speech API; suara
output berasal dari Edge-TTS; dan avatar demo adalah placeholder yang
dianimasikan dari audio. Qwen 2.5 3B dipakai untuk ekstraksi konteks dan
generasi jawaban, sedangkan keputusan modalitas memakai rule engine
deterministik dengan guardrail. Pada jalur normal, semua perpindahan modalitas
melewati HITL: engine hanya merekomendasikan, pengguna yang menerima atau
menolak. Revisi menambahkan satu eksepsi terbatas: setelah lima respons
berturut-turut tidak memuaskan, sistem berinisiatif naik satu tingkat, mencatat
alasannya, dan menyediakan undo. Pada 15 skenario berlabel, sistem mencapai
100% akurasi in-sample, tetapi angka itu belum membuktikan generalisasi;
usability testing dengan responden nyata masih merupakan pekerjaan berikutnya.
