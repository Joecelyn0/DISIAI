# DISIAI Backend

FastAPI middleware untuk adaptive multimodal routing (Text / Voice / Avatar).

## Struktur

```
disiai-backend/
├── main.py                  # FastAPI app + endpoints + orkestrasi HITL
├── config.py                # settings dari .env (pydantic-settings)
├── extractor.py             # ekstraksi intent, urgency, situation, preference
├── engine.py                # rule engine + confidence + alasan rekomendasi
├── db.py                    # adapter SQLite lokal / Neon-Postgres (schema `disiai`)
├── interaction.py           # klasifikasi kepuasan + streak + auto-switch
├── memory.py                # conversations, messages, preferences, interaction_state
├── logger.py                # tabel evaluation_log (keputusan + latensi)
├── handlers/
│   ├── text_qwen.py         # Qwen 2.5 via Ollama OpenAI-compatible /v1
│   ├── voice_whisper.py     # Faster-Whisper STT + Edge-TTS (id-ID-GadisNeural)
│   └── avatar_sadtalker.py  # SadTalker + fallback video mock
├── static/mock/avatar.mp4   # video fallback untuk pengembangan tanpa GPU
├── requirements.txt
└── .env.example
```

## Menjalankan

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

Ollama belum berjalan? Jalankan `ollama serve`, lalu `ollama pull qwen2.5:7b-instruct`
(model jawaban) dan `ollama pull qwen2.5:3b-instruct` (ekstraksi/klasifikasi).
Tanpa Ollama, ekstraksi memakai heuristik dan jawaban memakai mode demo.

Saat LLM aktif, `extractor.py` tetap menerapkan guardrail deterministik: sinyal
eksplisit pada teks (`menyetir`, `tidak bisa mengetik`, `wawancara`, `?`, dll.)
mengalahkan label LLM yang tidak memiliki bukti tekstual. Jejaknya tercatat di
`detected_context.signals` dengan prefix `guardrail:`.

Kegagalan Edge-TTS (misalnya `NoAudioReceived`) ditangani sebagai `voice_error`
di respons `/confirm`; jawaban teks dan `evaluation_log` tetap tersimpan.

## Klasifikasi kepuasan dan eskalasi otomatis

`interaction.py` menilai reaksi pengguna terhadap jawaban asisten sebelumnya
dengan Qwen, lalu memakai fallback leksikon jika LLM tidak tersedia. Setelah
lima respons berturut-turut `dissatisfied`, sistem naik satu tingkat
(`text -> voice -> avatar`), kecuali modalitas target dinegasikan atau avatar
diblokir bandwidth rendah. State disimpan di tabel `interaction_state` dan
dapat diurungkan lewat `POST /interaction/undo`.

```dotenv
INTERACTION_USE_LLM=true
INTERACTION_AUTO_SWITCH_ENABLED=true
INTERACTION_DISSATISFACTION_THRESHOLD=5
```

Matikan `INTERACTION_AUTO_SWITCH_ENABLED` jika ingin HITL mutlak pada semua
jalur. Unit test: `.\.venv\Scripts\python -m unittest discover -s tests -v`.

## Chat endpoint (OpenAI / Claude)

Isi `.env` untuk memakai endpoint OpenAI-compatible. Kredensial hanya dipakai
di server, tidak pernah dikirim ke browser.

```dotenv
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_API_KEY=...
OPENAI_MODEL=gpt-4o-mini
OPENAI_EXTRACTOR_MODEL=gpt-4o-mini
```

Untuk Claude lewat proxy OpenAI-compatible, isi `OPENAI_BASE_URL` dengan URL
proxy tersebut dan `OPENAI_MODEL` dengan nama model Claude yang disediakan.
Kalau kosong, backend otomatis memakai Ollama. Cek Aktifnya di `/health`
melalui `llm_provider` dan `llm_model`.

## Database: SQLite lokal atau Neon/Postgres

Secara default backend memakai `disiai.db` (SQLite lokal). Untuk memakai satu
database Neon yang sama dengan frontend, isi `DATABASE_URL` di `.env`:

```dotenv
DATABASE_URL=postgresql://<user>:<password>@<host>/<db>?sslmode=require
POSTGRES_SCHEMA=disiai
```

Tabel backend dibuat di schema `disiai`, jadi tidak tabrakan dengan tabel
Drizzle frontend di schema `public`. Kosongkan `DATABASE_URL` untuk kembali ke
SQLite (mode offline). Cek aktifnya lewat `GET /health` → `database_backend`.

## Endpoint utama

| Method | Path | Fungsi |
|---|---|---|
| GET | `/health` | status Ollama, DB, dan video mock |
| POST | `/context/extract` | 4 parameter konteks implisit |
| POST | `/recommend` | rekomendasi + skor skenario + klasifikasi kepuasan (belum eksekusi, kecuali auto-switch) |
| POST | `/confirm` | `accept`/`reject`, ringkasan konteks, dispatch handler, evaluation log |
| POST | `/switch/request` | menyimpan permintaan pindah mode dari tombol chat (belum eksekusi) |
| POST | `/switch/confirm` | `accept`/`reject` untuk permintaan pindah mode + evaluation log |
| GET | `/interaction/state` | streak ketidakpuasan dan konfigurasi eskalasi |
| POST | `/interaction/undo` | batalkan auto-switch dan kembalikan modalitas |
| POST | `/voice/transcribe` | audio → transkrip via Faster-Whisper |
| GET | `/media/...` | audio/video hasil handler |
| GET | `/evaluations` | log evaluasi untuk analisis latensi |

Contoh alur:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/recommend -Method Post -ContentType application/json `
  -Body '{"conversation_id":"c1","text":"Sibuk menyetir, segera jawab singkat","bandwidth":"medium"}'
# lalu kirim message_id ke /confirm dengan decision "accept" atau "reject"
```

## Integrasi frontend

Next.js memanggil backend lewat proxy same-origin:

- `/api/disiai/recommend`
- `/api/disiai/confirm`
- `/api/disiai/switch/request`
- `/api/disiai/switch/confirm`
- `/api/disiai/health`
- `/api/disiai/media/[...path]`

Halaman demo: `http://localhost:3000/disiai`.

## Evaluasi Tahap 5

Skenario, runner metrik, dan laporan hasil ada di folder `evaluation/` pada root
repo. Jalankan dari root repo ketika backend aktif:

```powershell
python evaluation/run_evaluation.py
python evaluation/run_evaluation.py --use-llm false   # baseline heuristik
```

Runner memanggil `/recommend` → `/confirm` → `/evaluations`, lalu menulis
`evaluation/results/latest.json` dan `latest.md`. Detail metrik dan definisi
ada di `evaluation/README.md`.
