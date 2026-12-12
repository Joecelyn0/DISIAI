# DISIAI — Diagram Mekanisme Switch & Alur Sistem

Diagram ini mengikuti implementasi aktual di `engine.py`, `extractor.py`, dan
`main.py`. Formatnya Mermaid, jadi bisa ditempel langsung ke Markdown/Notion atau
diekspor ke SVG/PNG (lihat bagian **Ekspor** di bawah).

Versi SVG siap pakai sudah ada di `docs/switch-mechanism.svg` dan
`docs/system-flow.svg`.

Model skor formal, pseudocode, dan diagram decision engine ada di
`docs/decision-engine.md`. Daftar variabel konteks dan skenario penggunaan ada
di `docs/variabel-konteks.md`.

## 1. Mekanisme deteksi dan eksekusi switch

Poin penting: **switch terdeteksi** kalau `recommended_modality != input_modality`.
Itu hanya penanda. Perpindahan benar-benar terjadi hanya setelah user menekan
Setuju/Tolak lewat `/confirm`.

```mermaid
flowchart TD
    A["Pesan masuk<br/>input_modality: text / voice / avatar<br/>bandwidth dari klien"] --> B["POST /recommend"]
    B --> C["Ekstraksi konteks<br/>Qwen 2.5 3B via Ollama + guardrail kata kunci<br/>intent · urgency · situation · bandwidth · preference"]
    C --> D["engine.recommend(): skor tiap modalitas"]

    subgraph BOBOT["Bobot aturan SRS"]
        direction LR
        D1["TEXT<br/>technical +0.65 · public +0.55<br/>low BW +0.45 · panjang +0.15 · kode +0.20"]
        D2["VOICE<br/>hands_free +0.75 · urgent +0.65<br/>quick question +0.15 · pendek +0.10"]
        D3["AVATAR<br/>interpersonal +0.75 · interview +0.90<br/>private +0.20 (hanya dengan bukti) · high BW +0.10"]
    end

    D --> D1
    D --> D2
    D --> D3

    E["Pemenang = skor tertinggi<br/>tie-break: Text > Voice > Avatar<br/>confidence = skor menang / total"]
    D1 --> E
    D2 --> E
    D3 --> E

    E --> F{"recommended_modality<br/>≠ input_modality?"}
    F -- "Tidak" --> G["modality_switch_detected = false<br/>from = to"]
    F -- "Ya" --> H["modality_switch_detected = true<br/>from → to · reason · confidence<br/>simpan recommended_at_ms"]

    J["HITL: POST /confirm<br/>user pilih Setuju / Tolak"]
    G --> J
    H --> J
    J -- "accept" --> K["target = to_modality<br/>record_preference"]
    J -- "reject" --> L["target = input_modality"]
    K --> M["_dispatch: jawaban + media<br/>TTS / avatar mock"]
    L --> M
    M --> N["evaluation_log<br/>switching_latency_ms = now − recommended_at_ms"]
```

Catatan pembacaan:

- Tidak ada ambang `confidence` untuk memicu switch. Selama `from` dan `to`
  berbeda, flag `modality_switch_detected` bernilai `true`.
- `confidence` hanya informasi untuk user, bukan gerbang keputusan.
- Jika skor sama, urutan prioritasnya `Text → Voice → Avatar`.
- `reject` tetap menulis log. Jadi penolakan user tidak menghilangkan bukti
  evaluasi; justru itu yang dipakai runner Tahap 5 sebagai `user_decision`.

## 2. Alur sistem end-to-end

```mermaid
flowchart LR
    subgraph CLIENT["Frontend — Next.js /disiai"]
        U["User: ketik / bicara / pilih skenario"] --> WIZ["Wizard 2 langkah<br/>Input → Analisis"]
        WIZ --> STAGE["Stage hasil<br/>Chat · Voice · Avatar"]
    end

    subgraph PROXY["Proxy same-origin"]
        PX["/api/disiai/*<br/>cookie guest"]
    end

    subgraph API["FastAPI — disiai-backend"]
        REC["POST /recommend"]
        EXT["extract_context<br/>Qwen 2.5 3B + guardrail"]
        ENG["engine.recommend<br/>skor + confidence"]
        MSG["save_message: metadata<br/>context · reason · switch flag<br/>from/to · recommended_at_ms"]
        TRA["POST /voice/transcribe"]
        CONF["POST /confirm"]
        DIS["_dispatch"]
        TXT["text_qwen.chat_completion"]
        TTS["voice_whisper<br/>Whisper STT + Edge-TTS"]
        AV["avatar_sadtalker<br/>video mock"]
        LOG["logger.log_evaluation"]
    end

    subgraph STORE["Storage"]
        DB[("Postgres<br/>messages + preference")]
        ELOG[("evaluation_log")]
        MED["/media static<br/>mp3 + video mock"]
    end

    subgraph RUNEVAL["Tahap 5 — evaluator"]
        RUN["run_evaluation.py<br/>18 skenario"]
        REP["latest.md · latest.json"]
    end

    STAGE -- "POST /recommend" --> PX
    U -- "audio" --> PX
    PX --> REC
    PX --> TRA
    TRA --> TTS

    REC --> EXT
    EXT --> ENG
    ENG --> MSG
    MSG --> DB
    EXT <--> DB
    REC -- "recommendation JSON" --> STAGE

    STAGE -- "Setuju / Tolak" --> PX
    PX --> CONF
    CONF --> DIS
    DIS --> TXT
    DIS --> TTS
    DIS --> AV
    TTS --> MED
    AV --> MED
    CONF --> DB
    CONF --> LOG
    LOG --> ELOG

    RUN -- "/recommend + /confirm" --> REC
    RUN --> CONF
    ELOG -- "GET /evaluations" --> RUN
    RUN --> REP
```

Ringkasan komponen:

| Komponen | Peran | Kode |
| --- | --- | --- |
| Halaman `/disiai` | Wizard 2 langkah + stage Chat/Voice/Avatar + tombol konfirmasi | `disiai-frontend/components/disiai/routing-demo.tsx` |
| Proxy `/api/disiai/*` | Menjaga same-origin dan cookie guest | `disiai-frontend/app/api/disiai/*` |
| `extract_context` | Ekstrak 5 variabel konteks dari teks + sinyal jaringan | `disiai-backend/extractor.py` |
| `engine.recommend` | Rule engine + confidence + alasan | `disiai-backend/engine.py` |
| `/confirm` + `_dispatch` | Eksekusi HITL dan pilih handler modalitas | `disiai-backend/main.py` |
| `evaluation_log` | Menyimpan keputusan, switch, dan latensi | `disiai-backend/logger.py` |
| Runner Tahap 5 | 18 skenario end-to-end dan laporan metrik | `evaluation/run_evaluation.py` |

## Ekspor ke gambar

Opsi 1 — Mermaid CLI (butuh Node):

```powershell
npx --yes @mermaid-js/mermaid-cli@11 -i DIAGRAMS.md -o docs/diagram.svg
```

Akan menghasilkan `diagram-1.svg` (mekanisme switch) dan `diagram-2.svg`
(alur sistem) di folder `docs/`. Di repository ini keduanya sudah disimpan
dengan nama `switch-mechanism.svg` dan `system-flow.svg`. Untuk PNG, ganti
ekstensinya menjadi `.png`.

Opsi 2 — tanpa instalasi: buka <https://mermaid.live>, tempel salah satu blok
kode di atas, lalu **Export SVG/PNG**.

## Catatan untuk skripsi

- Istilah "switching otomatis" punya dua lapis: jalur normal mendeteksi dan
  merekomendasikan (eksekusi lewat persetujuan manusia); jalur eskalasi boleh
  berinisiatif setelah 5 respons tidak memuaskan, dengan log dan opsi undo.
- Mode avatar masih video mock on-demand; SadTalker/real-time video call masuk
  scope lanjutan.
- `E03_conflict` adalah contoh nyata engine merekomendasikan avatar sementara
  user menolak, sehingga target eksekusi tetap text — bukti bahwa HITL bukan
  sekadar formalitas.
