# Arsitektur Sistem DISIAI

- **Versi:** 2.0 (revisi pasca-bimbingan)
- **Status:** prototipe penelitian
- **Dokumen terkait:** `docs/prd.md`, `docs/decision-engine.md`,
  `docs/variabel-konteks.md`, `docs/sistem-detail.md`

Dokumen ini menjelaskan arsitektur yang **benar-benar berjalan** di repository,
alasan pemilihan tools, dan batasannya. Fokus penelitian ada di backend:
ekstraksi konteks, decision engine, klasifikasi kepuasan, eskalasi, dan
`evaluation_log`. Frontend adalah test client.

## 1. Prinsip arsitektur

1. **Server-side decision.** Rekomendasi dan auto-switch dihitung di backend,
   bukan di browser.
2. **Auditable by default.** Setiap keputusan menyimpan alasan, skor, sinyal,
   dan waktu.
3. **HITL untuk keputusan awal.** Rekomendasi tidak dieksekusi tanpa
   `accept`/`reject`. Satu-satunya eksepsi adalah auto-switch setelah ambang
   ketidakpuasan, yang tercatat dan dapat diurungkan.
4. **Graceful degradation.** LLM, TTS, atau avatar yang gagal tidak boleh
   menghilangkan jawaban teks dan log.
5. **Same-origin proxy.** Browser hanya memanggil `/api/disiai/*`; URL dan
   kredensial backend tidak bocor ke klien.
6. **Portable state.** SQLite untuk demo lokal, Postgres/Neon untuk deployment;
   kode pemanggil memakai satu dialek SQL.

## 2. Gambaran besar

```mermaid
flowchart LR
    U["Pengguna<br/>teks / suara / tombol mode"] --> FE["Next.js 16<br/>/disiai"]
    FE -->|"fetch same-origin"| PX["Route handler<br/>/api/disiai/*"]
    PX -->|"HTTP"| API["FastAPI"]

    API --> EXT["extract_context()<br/>Qwen 2.5 3B + guardrail"]
    API --> SAT["assess_satisfaction()<br/>Qwen classifier + fallback"]
    EXT --> ENG["engine.recommend()<br/>skenario + bobot"]
    SAT --> ESC["evaluate_interaction()<br/>streak + auto-switch"]
    ENG --> REC["response rekomendasi<br/>requires_user_confirmation"]
    ESC --> REC

    REC -->|"accept / reject"| API
    API --> DIS["_dispatch()"]
    DIS --> LLM["Qwen<br/>generasi jawaban"]
    DIS --> TTS["Edge-TTS<br/>MP3"]
    DIS --> AV["Avatar mock / SadTalker"]
    TTS --> MED["static/mock/out"]
    AV --> MED
    API --> DB[("SQLite / Postgres<br/>messages · preferences<br/>interaction_state · evaluation_log")]
    MED -->|"/media via proxy"| FE
```

### 2.1 Komponen runtime

| Komponen | Teknologi | Tanggung jawab | File utama |
|---|---|---|---|
| Halaman demo | Next.js 16.2.10, React 19.2.7, TypeScript, Tailwind 4 | Input, wizard, kartu rekomendasi, audio/avatar, notifikasi eskalasi | `disiai-frontend/components/disiai/routing-demo.tsx` |
| Proxy same-origin | Next.js route handlers | Meneruskan `/api/disiai/*` ke backend | `disiai-frontend/app/api/disiai/**`, `disiai-frontend/lib/disiai/config.ts` |
| API | FastAPI + Pydantic | Validasi request, endpoint, orkestrasi | `disiai-backend/main.py` |
| Ekstraksi konteks | Qwen 2.5 via Ollama (3B pada mesin demo) + heuristik/guardrail | `intent`, `urgency`, `situation`, `bandwidth` | `disiai-backend/extractor.py` |
| Decision engine | Python deterministik | Skor per skenario, negasi, hard override, confidence | `disiai-backend/engine.py` |
| Klasifikasi kepuasan | Qwen + fallback leksikon | Label `satisfied/neutral/dissatisfied` | `disiai-backend/interaction.py` |
| Eskalasi | Python deterministik | Streak 5x, tangga modalitas, undo | `interaction.py`, `memory.py` |
| Handler teks | Ollama/OpenAI-compatible | Generasi jawaban | `disiai-backend/handlers/text_qwen.py` |
| TTS | Edge-TTS `id-ID-GadisNeural` | MP3 jawaban | `disiai-backend/handlers/voice_whisper.py` |
| STT opsional | Faster-Whisper `small` | Transkripsi audio upload | `voice_whisper.py` (`/voice/transcribe`) |
| Avatar | Mock CSS/audio envelope; SadTalker opsional | Figur visual | `disiai-backend/handlers/avatar_sadtalker.py` |
| Database | SQLite default; Postgres/Neon via `DATABASE_URL` | Pesan, preferensi, state, log | `disiai-backend/db.py`, `memory.py`, `logger.py` |
| Evaluasi | Python stdlib runner | 18 skenario end-to-end + metrik | `evaluation/run_evaluation.py` |

## 3. Alur request

### 3.1 Rekomendasi awal (HITL)

```mermaid
sequenceDiagram
    participant U as Pengguna
    participant FE as Next.js
    participant API as FastAPI
    participant EX as Extractor
    participant EN as Engine
    participant DB as Database

    U->>FE: Kirim pesan
    FE->>API: POST /recommend
    API->>EX: extract_context(text, bandwidth)
    EX-->>API: intent, urgency, situation, signals
    API->>EN: recommend(context, text)
    EN-->>API: winner, scores, scenario_scores
    API->>DB: simpan pesan + metadata
    API-->>FE: rekomendasi + requires_user_confirmation=true
    FE-->>U: Kartu "Pindah ke ...?"
    U->>FE: accept / reject
    FE->>API: POST /confirm
    API->>API: _dispatch(modalitas)
    API->>DB: simpan jawaban + evaluation_log
    API-->>FE: jawaban + media
```

### 3.2 Klasifikasi kepuasan dan eskalasi

```mermaid
sequenceDiagram
    participant FE as Next.js
    participant API as FastAPI
    participant SAT as Interaction
    participant DB as Database

    FE->>API: POST /recommend (pesan baru)
    API->>DB: ambil jawaban asisten terakhir
    API->>SAT: assess_satisfaction(pesan, jawaban, modalitas)
    SAT-->>API: label + score + alasan
    API->>SAT: evaluate_interaction(streak)
    alt streak >= 5
        SAT->>SAT: next_escalation_modality()
        SAT->>DB: simpan modality baru, streak=0
        API-->>FE: auto_switch.applied=true
        FE-->>FE: ganti mode + notifikasi + tombol undo
    else belum
        API-->>FE: auto_switch=null
    end
    FE->>API: POST /confirm (target modalitas baru)
    API->>DB: evaluation_log + alasan auto-switch
```

### 3.3 Perpindahan manual

`POST /switch/request` hanya membuat record `switch_request`. Modalitas aktif
baru berubah setelah `POST /switch/confirm` dengan `accept`. Jika ditolak,
sistem tetap di modalitas lama. Keduanya menulis `evaluation_log`.

## 4. Model data

```mermaid
erDiagram
    conversations ||--o{ messages : has
    conversations ||--o{ preferences : has
    conversations ||--|| interaction_state : tracks
    conversations ||--o{ evaluation_log : logs

    conversations {
        text id PK
        text created_at
        text updated_at
    }
    messages {
        int id PK
        text conversation_id
        text role
        text modality
        text content
        text metadata
        text created_at
    }
    preferences {
        text conversation_id
        text modality
        int count
        text updated_at
    }
    interaction_state {
        text conversation_id PK
        text modality
        int dissatisfaction_streak
        text last_label
        real last_score
        text last_reason
        text updated_at
    }
    evaluation_log {
        int id PK
        text conversation_id
        text detected_context
        text recommended_modality
        text user_decision
        int switching_latency_ms
        text target_modality
        text reason
        real confidence
        bool modality_switch_detected
        text from_modality
        text to_modality
    }
```

Catatan:

- `messages.metadata` menyimpan JSON: konteks, rekomendasi, `scenario_scores`,
  `interaction`, dan `auto_switch`.
- `interaction_state` menyimpan streak per percakapan, bukan per akun, karena
  prototipe belum punya autentikasi.
- `evaluation_log` tetap menjadi sumber metrik utama.

## 5. Kontrak API

| Method | Path | Fungsi | HITL |
|---|---|---|---|
| GET | `/health` | Status LLM, DB, avatar, konfigurasi eskalasi | — |
| POST | `/context/extract` | Debug ekstraksi konteks | — |
| POST | `/recommend` | Rekomendasi + skor + kepuasan + auto-switch | Ya, kecuali auto-switch |
| POST | `/confirm` | Eksekusi jawaban + log | Ya |
| POST | `/switch/request` | Buat permintaan pindah manual | Ya |
| POST | `/switch/confirm` | Terapkan/batalkan pindah manual | Ya |
| GET | `/interaction/state` | Streak & konfigurasi eskalasi | — |
| POST | `/interaction/undo` | Kembalikan modalitas sebelum auto-switch + log undo | — |
| POST | `/voice/transcribe` | STT opsional (Faster-Whisper) | — |
| GET | `/conversations` | Daftar percakapan | — |
| GET | `/conversations/{id}/messages` | Riwayat pesan | — |
| GET | `/evaluations` | Log evaluasi | — |

`/recommend` mengembalikan `scores`, `scenario_scores`, `active_scenarios`,
`interaction`, dan `auto_switch`. `auto_switch` berisi `applied`, `from_modality`,
`to_modality`, `reason`, `threshold`, `trigger_streak`, dan `undo_available`.

## 6. Deployment dan konfigurasi

### 6.1 Topologi lokal

```text
Browser (localhost:3000)
   └─ Next.js dev server + /api/disiai proxy
        └─ FastAPI (127.0.0.1:8000)
             ├─ Ollama (127.0.0.1:11434)
             ├─ Edge-TTS (internet)
             ├─ static/mock/out (audio/video)
             └─ SQLite disiai.db atau Neon/Postgres
```

### 6.2 Konfigurasi penting

| Variabel | Default | Fungsi |
|---|---|---|
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434/v1` | Endpoint chat |
| `OLLAMA_MODEL` | `qwen2.5:7b-instruct` | Model jawaban |
| `EXTRACTOR_MODEL` | `qwen2.5:3b-instruct` | Model ekstraksi/klasifikasi |
| `EXTRACTOR_USE_LLM` | `true` | Saklar LLM ekstraksi |
| `INTERACTION_USE_LLM` | `true` | Saklar Qwen classifier kepuasan |
| `INTERACTION_AUTO_SWITCH_ENABLED` | `true` | Saklar auto-switch |
| `INTERACTION_DISSATISFACTION_THRESHOLD` | `5` | Ambang streak |
| `DATABASE_URL` | kosong | Jika diisi, pakai Postgres/Neon |
| `POSTGRES_SCHEMA` | `disiai` | Schema terpisah dari tabel frontend |
| `TTS_VOICE` | `id-ID-GadisNeural` | Suara Edge-TTS |
| `SADTALKER_ENABLED` | `false` | Avatar nyata opsional |

Kredensial hanya dibaca server dari `.env`; `.env` tidak di-commit.

## 7. Keputusan pemilihan tools

Penilaian memakai kriteria: kesesuaian masalah, biaya, privasi, latensi,
kematangan ekosistem, dan beban operasional. Skor kualitatif
(★★★ = sangat baik, ★★ = cukup, ★ = lemah) hanya alat bantu; keputusan akhir
tetap dijelaskan secara naratif.

### 7.1 Backend

| Kandidat | Kekuatan | Kelemahan | Nilai | Keputusan |
|---|---|---|---|---|
| **FastAPI** | Async, typing, Pydantic, OpenAPI otomatis, ekosistem Python untuk LLM/TTS | Perlu disiplin struktur | ★★★ | **Dipilih** |
| Flask | Minimal, mudah dipahami | Validasi manual, async terbatas | ★★ | Ditolak |
| Django | ORM/admin lengkap | Berat untuk API-only, kurva belajar | ★★ | Ditolak |
| Express (Node) | Cepat, satu bahasa dengan FE | Ekosistem ML/TTS Python lebih lemah | ★★ | Ditolak |

Alasan: backend harus memanggil Ollama, Edge-TTS, Faster-Whisper, dan Postgres
dengan validasi request yang ketat. FastAPI memberi ketiganya tanpa framework
berat.

### 7.2 Frontend

| Kandidat | Kekuatan | Kelemahan | Nilai | Keputusan |
|---|---|---|---|---|
| **Next.js 16 + React 19** | Route handler same-origin, ekosistem React, template sudah ada | Overhead SSR tidak dimanfaatkan penuh | ★★★ | **Dipilih** |
| Vite + React SPA | Ringan, cepat | Butuh CORS/proxy terpisah; tidak ada server route | ★★ | Ditolak |
| Remix | Data loading kuat | Overkill untuk satu halaman demo | ★★ | Ditolak |
| React tanpa framework | Paling sederhana | Tidak ada proxy server-side | ★ | Ditolak |

Alasan: frontend adalah test client. Next.js dipilih karena sudah menyediakan
proxy `/api/disiai/*` sehingga backend tidak perlu mengekspos CORS/kredensial
ke browser.

### 7.3 LLM

| Kandidat | Kekuatan | Kelemahan | Biaya | Privasi | Nilai | Keputusan |
|---|---|---|---|---|---|---|
| **Qwen 2.5 via Ollama (3B pada demo)** | Lokal, gratis, cukup untuk ekstraksi + klasifikasi, bahasa Indonesia wajar | Penalaran terbatas, latensi ~10 dtk di CPU | Nol API | Data tetap lokal | ★★★ | **Dipilih** |
| GPT-4o-mini | Akurasi & instruksi kuat, cepat | Butuh API key, data keluar, biaya per run | Rendah–sedang | Eksternal | ★★ | Alternatif |
| Gemini Flash | Cepat, konteks panjang, murah | Kuota/vendor lock-in | Rendah | Eksternal | ★★ | Alternatif |
| Llama 3.1 8B lokal | Kualitas lebih tinggi dari 3B | Butuh RAM/GPU lebih besar, lebih lambat | Nol API | Lokal | ★★ | Ditolak untuk iterasi ini |
| Claude Haiku | Instruksi & multibahasa baik | Berbayar, eksternal | Sedang | Eksternal | ★★ | Alternatif |

Alasan: penelitian butuh eksperimen berulang tanpa biaya API dan tanpa
mengirim data percakapan ke pihak ketiga. Qwen 3B cukup karena tugasnya
sempit (ekstraksi + klasifikasi) dan dijaga guardrail deterministik. Model yang
lebih besar bisa diganti lewat `OLLAMA_MODEL`/`OPENAI_MODEL` tanpa mengubah
arsitektur.

### 7.4 Speech-to-text

| Kandidat | Kekuatan | Kelemahan | Privasi | Nilai | Keputusan |
|---|---|---|---|---|---|
| **Web Speech API** | Gratis, langsung di browser, latensi rendah | Dukungan terbatas (Chrome/Edge), akurasi bervariasi, audio dapat diproses vendor browser | Tergantung browser | ★★★ | **Dipilih untuk demo** |
| Faster-Whisper `small` lokal | Offline, lebih privat, akurasi baik | Model harus diunduh, CPU lambat | Lokal | ★★ | Jalur opsional |
| Whisper API | Akurasi tinggi, terkelola | Biaya, upload audio | Eksternal | ★★ | Ditolak |

Alasan: prototipe membutuhkan input suara cepat tanpa mengunduh model besar.
Endpoint `/voice/transcribe` tetap disediakan untuk eksperimen lokal, tetapi
model belum diunduh pada mesin demo.

### 7.5 Text-to-speech

| Kandidat | Kekuatan | Kelemahan | Biaya | Nilai | Keputusan |
|---|---|---|---|---|---|
| **Edge-TTS `id-ID-GadisNeural`** | Suara Indonesia natural, gratis, mudah | Butuh internet; bukan offline | Nol | ★★★ | **Dipilih** |
| ElevenLabs | Sangat natural, banyak gaya | Mahal, data keluar | Tinggi | ★★ | Ditolak |
| Google Cloud TTS | Stabil, banyak voice | API key + biaya | Sedang | ★★ | Alternatif |
| Piper | Offline, cepat | Kualitas/voice Indonesia terbatas | Nol | ★★ | Ditolak |

Alasan: kualitas suara Indonesia jauh lebih baik daripada TTS offline ringan.
Konsekuensinya, demo voice/avatar membutuhkan internet untuk Edge-TTS meskipun
LLM berjalan lokal. Keterbatasan ini dicatat sebagai asumsi demo.

### 7.6 Avatar

| Kandidat | Kekuatan | Kelemahan | Real-time | Nilai | Keputusan |
|---|---|---|---|---|---|
| **Mock CSS + audio envelope** | Gratis, deterministik, tanpa GPU | Tidak realistis, bukan lip-sync | Ya | ★★★ | **Dipilih untuk demo** |
| SadTalker | Lip-sync open source, cukup realistis | Berat, GPU, setup rumit, latensi tinggi | Tidak | ★★ | Opsional |
| D-ID / HeyGen | Kualitas komersial | Berbayar, data keluar, ketergantungan vendor | Ya | ★★ | Ditolak |
| Wav2Lip | Lip-sync ringan | Artefak, butuh video wajah | Tidak | ★ | Ditolak |

Alasan: pertanyaan penelitian ada di routing, bukan sintesis wajah. Mock
menjaga eksperimen reproducible dan murah; SadTalker tetap tersedia sebagai
jalur opsional.

### 7.7 Database

| Kandidat | Kekuatan | Kelemahan | Nilai | Keputusan |
|---|---|---|---|---|
| **SQLite** | Nol setup, file tunggal, cukup untuk demo | Single-writer, tidak cocok multi-instance | ★★★ | **Default lokal** |
| **Postgres/Neon** | Concurrent, JSON, terkelola, cocok deployment | Latensi jaringan, butuh koneksi | ★★★ | **Aktif untuk demo** |
| MySQL | Mature, banyak hosting | JSON/upsert kurang nyaman untuk audit | ★★ | Ditolak |
| MongoDB | Skema fleksibel | Query relasional/audit lebih rumit | ★★ | Ditolak |

Alasan: adapter `db.py` memakai satu dialek SQL untuk SQLite dan Postgres.
SQLite mempercepat pengembangan; Neon dipakai saat demo agar state tidak hilang
dan bisa diakses dari deployment.

### 7.8 Evaluasi

| Kandidat | Kekuatan | Kelemahan | Nilai | Keputusan |
|---|---|---|---|---|
| **Runner stdlib** | Tanpa dependensi, reproducible, memanggil API publik | Tidak untuk load test | ★★★ | **Dipilih** |
| pytest | Fixture & assertion kuat | Bukan pengukur end-to-end | ★★★ | Dipakai untuk unit test |
| Locust | Load/concurrency test | Di luar scope | ★★ | Tidak dipakai |
| Ragas | Evaluasi RAG | Tidak ada RAG | ★ | Tidak dipakai |

## 8. Pertimbangan neural network

Revisi bimbingan meminta pertimbangan pendekatan neural. Tiga opsi:

| Pendekatan | Data yang dibutuhkan | Kelebihan | Kekurangan | Status |
|---|---|---|---|---|
| Aturan + leksikon | Tidak ada | Deterministik, cepat, auditabel | Kaku, sulit menangkap bahasa alami | Fallback |
| **LLM classifier (Qwen)** | Tidak ada (zero-shot) | Fleksibel, alasan natural | Latensi, variasi antar-run, biaya karbon lokal | **Dipilih** |
| Neural terlatih (mis. IndoBERT/MLP) | Ribuan turn berlabel | Akurasi & kalibrasi potensial | Butuh data, training, drift, explainability | Future work |

Keputusan iterasi ini: Qwen + fallback aturan. Neural network belum dipakai
karena belum ada dataset kepuasan berlabel dari responden. Jika nanti data
tersedia, rencana evaluasi neural:

1. Kumpulkan ≥1.000 turn dengan label `satisfied/neutral/dissatisfied`.
2. Split train/validation/test per percakapan (bukan per turn) untuk mencegah
   leakage.
3. Latih IndoBERT-base atau MLP atas fitur teks + metadata modalitas.
4. Kalibrasi probabilitas (temperature scaling) dan bandingkan dengan Qwen
   pada test set yang sama.
5. Gunakan neural hanya jika calibration dan auditabilitasnya lebih baik;
   keputusan auto-switch tetap menyimpan alasan.

## 9. Keamanan dan privasi

- Kredensial hanya di `.env` server; tidak ada `NEXT_PUBLIC_*` untuk DB/LLM.
- Proxy same-origin mencegah CORS longgar dan menyembunyikan URL backend.
- `conversation_id` adalah UUID dari klien; belum ada autentikasi, sehingga
  isolasi pengguna belum dijamin.
- Data mentah responden usability tidak boleh masuk repo; gunakan ID pseudonim
  dan simpan terpisah.
- Log evaluasi tidak menyimpan audio/video mentah.
- Risiko: Web Speech API dan Edge-TTS dapat memproses data di vendor masing-
  masing; ini dicatat sebagai batasan, bukan klaim privasi penuh.

## 10. Failure modes dan mitigasi

| Kegagalan | Perilaku sistem | Mitigasi |
|---|---|---|
| Ollama mati | Ekstraksi jatuh ke heuristik; jawaban fallback teks | `use_llm=false`, guardrail |
| Qwen classifier gagal | Fallback leksikon; `source=heuristic` | Unit test deterministik |
| Edge-TTS gagal | Jawaban teks tetap tersimpan; `voice_error` | Tidak ada HTTP 500 |
| Avatar gagal | Placeholder/mock tetap tampil | `mock=true` |
| DB putus | Handler error JSON 500 yang jelas | Pesan retry; SQLite lokal |
| Auto-switch salah | Pengguna menekan undo; streak reset | Ambang 5, log alasan, negasi |
| Semua modalitas dinegasikan | Engine kembali ke himpunan penuh | Aturan 5.2 |

## 11. Observability dan evaluasi

- `/health` menampilkan status LLM, DB, dan konfigurasi eskalasi.
- `evaluation_log` menyimpan konteks, keputusan, target, latensi, alasan,
  confidence, dan sinyal interaksi.
- `messages.metadata` menyimpan `scenario_scores` dan `interaction` untuk
  audit per turn.
- Runner evaluasi hanya memakai API publik sehingga tidak mengimpor modul
  internal backend.
- Unit test deterministik ada di `disiai-backend/tests/`.

## 12. Batasan arsitektur

- Semua pemrosesan sinkron; belum ada queue/streaming. Latensi menumpuk pada
  ekstraksi + klasifikasi + generasi + TTS.
- Auto-switch adalah eksepsi HITL yang disengaja; klaim "HITL 18/18" hanya
  berlaku untuk jalur rekomendasi awal, bukan seluruh jalur eskalasi.
- State interaksi per percakapan, bukan per pengguna.
- Belum ada autentikasi, rate limiting, atau enkripsi at-rest khusus.
- Avatar bukan real-time dan bukan wajah asli.
- Usability testing belum dijalankan; angka usability tidak boleh direkayasa.
- Angka performa terbaru berasal dari run sebelum revisi ini; evaluasi ulang
  diperlukan setelah classifier kepuasan aktif penuh.
