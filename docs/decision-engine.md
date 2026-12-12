# Model dan Diagram Decision Engine DISIAI

Dokumen ini melengkapi Deliverable 3: model/diagram decision engine untuk
switching modalitas. Isinya mengikuti implementasi aktual di
`disiai-backend/engine.py` dan pemanggilannya di `disiai-backend/main.py`.
Daftar variabel konteks ada di `docs/variabel-konteks.md`.

## 1. Posisi engine

Jalur rekomendasi **tidak mengeksekusi** perpindahan modalitas. Tugasnya:

1. mengekstrak konteks dari pesan,
2. menghitung skor tiap modalitas per skenario/tugas,
3. memilih modalitas dengan skor tertinggi,
4. menandai apakah pilihan itu berbeda dari modalitas input.

Eksekusi normal baru terjadi setelah user memilih `accept` atau `reject` lewat
`/confirm` (HITL). Ada **satu eksepsi yang disengaja** (revisi bimbingan 3):
setelah lima respons berturut-turut dinilai tidak memuaskan, sistem boleh
melakukan **auto-switch** satu tingkat (`text → voice → avatar`). Auto-switch
dicatat di `evaluation_log`, diberi notifikasi, dan dapat diurungkan lewat
`/interaction/undo`.

Istilah "switching otomatis" karena itu punya dua lapis:

- **Rekomendasi otomatis** — engine mendeteksi dan mengusulkan; eksekusi HITL.
- **Eskalasi otomatis** — sistem berinisiatif pindah setelah pola gagal
  berulang; eksekusi langsung tetapi terbatas, tercatat, dan dapat dibatalkan.

## 2. Notasi

| Simbol | Arti |
|---|---|
| `M = {text, voice, avatar}` | Himpunan modalitas |
| `S_m` | Skor modalitas `m` |
| `N` | Himpunan modalitas yang dinegasikan user |
| `E` | Himpunan modalitas yang masih layak menang |
| `e` | Modalitas yang diminta eksplisit oleh user, atau `null` |
| `m_in` | Modalitas input saat pesan dikirim |
| `m*` | Modalitas pemenang |
| `C` | Confidence yang dilaporkan ke user |
| `δ` | Flag `modality_switch_detected` |

## 3. Pipeline keputusan

```mermaid
flowchart TD
    A["Pesan + input_modality + bandwidth"] --> B["Ekstraksi konteks<br/>Qwen 2.5 3B / heuristik"]
    B --> C["Guardrail deterministik<br/>kata kunci eksplisit > label LLM"]
    C --> D["Override jawaban wizard<br/>intent · urgency · situation · typing"]
    D --> E["DetectedContext<br/>+ signals untuk audit"]
    E --> F["Inisialisasi skor<br/>S_text = S_voice = S_avatar = 0"]
    F --> G["Tambahkan bobot aturan<br/>(Tabel 1)"]
    G --> H["Deteksi permintaan eksplisit<br/>+ hard override"]
    H --> I["Batasan negasi<br/>E = M tanpa N"]
    I --> J{"E kosong?"}
    J -- "ya" --> K["E = M<br/>(tidak ada batasan yang bisa dipenuhi)"]
    J -- "tidak" --> L
    K --> L["Pilih m* = argmax S_m<br/>tie-break: text > voice > avatar"]
    L --> M["Hitung confidence C<br/>clamp 0.55–0.95; eksplisit = 0.95"]
    M --> N{"m* ≠ m_in?"}
    N -- "ya" --> O["δ = true<br/>from = m_in, to = m*"]
    N -- "tidak" --> P["δ = false<br/>from = to = m_in"]
    O --> Q["requires_user_confirmation = true"]
    P --> Q
    Q -- "accept" --> R["Eksekusi m*<br/>tulis evaluation_log"]
    Q -- "reject" --> S["Tetap m_in<br/>tulis evaluation_log"]
```

Diagram ini melengkapi `DIAGRAMS.md` yang berfokus pada mekanisme switch dan
alur sistem end-to-end.

### 3.1 Diagram eskalasi otomatis (revisi 3)

```mermaid
flowchart TD
    A["Pesan baru masuk"] --> B["Ambil jawaban asisten terakhir"]
    B --> C["Qwen classifier kepuasan<br/>+ fallback leksikon"]
    C --> D{"Label?"}
    D -- "satisfied" --> E["streak = 0"]
    D -- "neutral" --> F["streak tetap"]
    D -- "dissatisfied" --> G["streak += 1"]
    E --> H{"streak >= 5?"}
    F --> H
    G --> H
    H -- "tidak" --> I["Simpan state<br/>rekomendasi normal (HITL)"]
    H -- "ya" --> J["next_escalation_modality()<br/>lewati negasi & bandwidth rendah"]
    J --> K["Auto-switch + notifikasi<br/>streak = 0"]
    K --> L["/confirm menjawab di modalitas baru<br/>evaluation_log mencatat alasan"]
    L --> M["Pengguna dapat /interaction/undo"]
```

Ambang `5` adalah default (`INTERACTION_DISSATISFACTION_THRESHOLD`) dan dapat
diubah lewat environment. Angka ini dipilih untuk demo, bukan hasil optimasi
statistik; validasi ambang ada di bagian 8.

## 4. Model skor

Skor setiap modalitas adalah jumlah bobot dari aturan yang aktif:

```
S_m = Σ_k  w_{m,k} · I_k
```

dengan `I_k ∈ {0,1}` sebagai indikator kondisi dan `w_{m,k}` sebagai bobot.
Semua modalitas mulai dari 0.

### Tabel 1 — Bobot aturan

| Kondisi | Modalitas | Bobot | Sumber kondisi |
|---|---|---|---|
| `intent = technical` | text | +0.65 | Konteks |
| `intent = quick_question` | voice | +0.15 | Konteks |
| `intent = interpersonal` | avatar | +0.75 | Konteks |
| `urgency = high` | voice | +0.65 | Konteks |
| `situation = public` | text | +0.55 | Konteks |
| `situation = hands_free` | voice | +0.75 | Konteks |
| `situation = private` **dan ada bukti** | avatar | +0.20 | Konteks + `signals` |
| `bandwidth = low` | text | +0.45 | Klien |
| `bandwidth = high` | avatar | +0.10 | Klien |
| `typing_comfortable = true` | text | +1.00 | Wizard |
| `typing_comfortable = false` | voice | +0.20 | Wizard |
| `historical_preference = m` | m | +0.12 | Database |
| Panjang pesan > 400 karakter | text | +0.15 | Teks |
| Pesan memuat marker kode | text | +0.20 | Teks |
| Panjang pesan 1–80 karakter | voice | +0.10 | Teks |
| Kata kunci wawancara/konsultasi/refleksi/curhat/tatap muka | avatar | +0.90 | Teks |
| Permintaan modalitas eksplisit | m yang diminta | +1.00 | Teks |

Aturan yang tidak aktif tidak menambah skor. `urgency = medium`,
`situation = unknown`, dan `bandwidth = medium/unknown` tidak memiliki bobot
langsung.

### 4.1 Perhitungan berbasis skenario/tugas

Revisi bimbingan meminta skor disusun dari **skenario/tugas**, bukan hanya
daftar aturan datar. Implementasi memecah Tabel 1 menjadi beberapa skenario.
Setiap aturan hanya masuk ke satu skenario, sehingga penjumlahannya identik
dengan skor lama:

```text
scenario_scores[s][m] = Σ_k w^s_{m,k} · I^s_k
S_m                  = Σ_s scenario_scores[s][m]
```

| ID skenario | Kondisi/tugas | Kontribusi |
|---|---|---|
| `teknis_analitis` | `intent=technical`, pesan > 400 karakter, marker kode | text +0.65, +0.15, +0.20 |
| `privasi_publik` | `situation=public` | text +0.55 |
| `bandwidth_rendah` | `bandwidth=low` | text +0.45 |
| `preferensi_mengetik` | Wizard: nyaman/tidak nyaman mengetik | text +1.00; voice +0.20 |
| `hands_free` | `situation=hands_free` | voice +0.75 |
| `mendesak_singkat` | `urgency=high`, `quick_question`, pesan 1–80 karakter | voice +0.65, +0.15, +0.10 |
| `interpersonal` | `intent=interpersonal`, kata kunci wawancara/konsultasi/refleksi/curhat, bukti privat | avatar +0.75, +0.90, +0.20 |
| `bandwidth_tinggi` | `bandwidth=high` | avatar +0.10 |
| `permintaan_eksplisit` | Frasa "pindah ke suara/teks/avatar" | modalitas yang diminta +1.00; hard override dapat menambah selisih |
| `preferensi_historis` | Preferensi yang pernah diterima | modalitas tersebut +0.12 |

Respons `/recommend` memuat:

- `scores` — total per modalitas (dipakai memilih pemenang),
- `scenario_scores` — rincian per skenario,
- `active_scenarios` — skenario yang aktif pada pesan itu,
- `escalation_level` — 1 text, 2 voice, 3 avatar.

Karena `sum(scenario_scores[s][m]) == scores[m]`, rincian ini tidak mengubah
keputusan; ia membuat perhitungan bisa diaudit dan diuji
(`tests/test_engine_escalation.py`).

## 5. Aturan khusus

### 5.1 Permintaan eksplisit dan hard override

Jika user menyebut modalitas secara langsung ("pindah ke voice", "pakai
avatar"), engine menambahkan +1.00 ke modalitas itu. Setelah semua skor
dihitung, permintaan eksplisit tidak boleh kalah oleh akumulasi konteks lain:

```
other = max(S_m untuk m ∈ E, m ≠ e), atau 0 jika tidak ada
jika S_e ≤ other:
    S_e = other + 0.50
C = 0.95
```

Hard override hanya mengubah **rekomendasi**. Eksekusinya tetap menunggu
`accept` lewat HITL.

### 5.2 Negasi sebagai batasan keras

Frasa seperti "jangan pakai suara" atau "tanpa avatar" mendeteksi modalitas
yang dinegasikan dalam satu klausa. Modalitas tersebut dikeluarkan dari `E`,
bukan hanya diberi penalti:

```
E = M \ N
jika E kosong: E = M
```

Jika semua modalitas dinegasikan, engine kembali ke himpunan penuh karena tidak
ada batasan yang bisa dipenuhi.

### 5.3 Bukti privat

`situation = private` hanya memberi +0.20 kepada avatar jika ada bukti di
`signals`, yaitu salah satu dari:

- `privat:<kata kunci>`
- `guardrail:situation=private`
- `explicit:situation=private`

Tanpa bukti, label privat tidak memberi bonus apa pun. Aturan ini mencegah
avatar menang hanya karena default atau tebakan LLM.

### 5.4 Tie-break

Jika beberapa modalitas memiliki skor sama, urutan prioritasnya:

```
text > voice > avatar
```

Implementasinya memakai kunci `(S_m, -index(m))`, sehingga skor tertinggi
menang dan indeks terkecil menang saat seri.

### 5.5 Confidence

```
jika S_m* > 0:
    C = clamp(round(S_m* / ΣS, 2), 0.55, 0.95)
selain itu:
    C = 0.50
jika e ≠ null:
    C = 0.95
```

Catatan:

- Pembagi `ΣS` mencakup semua modalitas, termasuk yang dinegasikan.
- `C` hanya informasi untuk user, **bukan ambang pemicu switch**. Selama
  `m* ≠ m_in`, flag switch bernilai `true`.
- Permintaan eksplisit selalu dilaporkan dengan `C = 0.95` karena bukan hasil
  inferensi.

### 5.6 Klasifikasi kepuasan (revisi 1 dan 3)

Kepuasan **bukan** sentimen umum pesan. Yang dinilai adalah reaksi pengguna
terhadap **jawaban asisten sebelumnya** pada modalitas aktif. Implementasinya
ada di `disiai-backend/interaction.py`.

Qwen diminta mengembalikan JSON:

```json
{
  "label": "satisfied | neutral | dissatisfied",
  "score": 0.0,
  "reason": "alasan singkat",
  "signals": ["frasa atau pola yang mendukung"]
}
```

- `score` adalah tingkat kepuasan 0.00–1.00 (0 = sangat tidak puas).
- `source=llm` jika Qwen berhasil; `source=heuristic` jika fallback.
- `neutral` tidak menambah dan tidak mereset streak.
- `satisfied` mereset streak ke 0.
- `dissatisfied` menambah streak 1.

Fallback leksikon memakai frasa seperti "bukan itu", "kurang jelas",
"tidak membantu", "ulangi", "muter", "ribet" untuk ketidakpuasan, dan
"terima kasih", "jelas", "membantu", "cocok" untuk kepuasan. Fallback ini
deterministik dan dipakai saat Ollama mati atau `use_llm=false`.

Konsekuensi performa: setelah turn pertama, `/recommend` dapat memanggil Qwen
dua kali (ekstraksi konteks + klasifikasi kepuasan). Ini menambah latensi dan
dicatat sebagai batasan. Untuk eksperimen yang butuh cepat, classifier bisa
dimatikan lewat `INTERACTION_USE_LLM=false` (fallback tetap jalan).

### 5.7 Eskalasi otomatis

State disimpan per percakapan di tabel `interaction_state`:

| Field | Arti |
|---|---|
| `modality` | Modalitas aktif menurut sistem |
| `dissatisfaction_streak` | Jumlah respons tidak memuaskan berturut-turut |
| `last_label`, `last_score`, `last_reason` | Audit penilaian terakhir |

Aturan:

```text
jika label = satisfied:    streak = 0
jika label = dissatisfied: streak = streak + 1
jika label = neutral:      streak tidak berubah

jika streak >= 5 dan auto-switch aktif:
    target = next_escalation_modality(current, text, bandwidth)
    jika target != current:
        auto_switch = {from: current, to: target, trigger_streak: streak}
        streak = 0
        simpan state dengan modality = target
```

Tangga modalitas:

```text
text (level 1) -> voice (level 2) -> avatar (level 3) -> text (wrap)
```

Aturan tambahan:

- Modalitas yang dinegasikan pada pesan terbaru dilewati.
- `avatar` dilewati jika `bandwidth=low`.
- Jika semua tingkat berikutnya terblokir, fungsi mengembalikan modalitas
  sekarang (tidak ada switch).
- Auto-switch hanya terjadi jika ada jawaban asisten sebelumnya; turn pertama
  tidak dinilai.
- Keputusan dicatat di `evaluation_log` dengan alasan auto-switch dan sinyal
  `interaction:auto_switch=...`.
- `POST /interaction/undo` mengembalikan modalitas sebelumnya dan mereset
  streak.

Auto-switch adalah **eksepsi HITL** yang disengaja, bukan jalur default.
Rekomendasi awal tetap memakai `accept`/`reject`.

## 6. Pseudocode

```text
function RECOMMEND(context, text, input_modality):
    N = negated_modalities(text)
    E = [text, voice, avatar] minus N
    if E is empty:
        E = [text, voice, avatar]

    S = { text: 0, voice: 0, avatar: 0 }
    R = {}  # scenario_scores

    # Tabel 1/4.1: setiap aturan masuk ke satu skenario
    for (scenario, modality, weight) in scenario_items(context, text):
        S[modality] += weight
        R[scenario][modality] += weight

    e = explicit_modality_request(text)
    if e is not null:
        other = max(S[m] for m in E if m != e, default=0)
        if S[e] <= other:
            delta = other + 0.50 - S[e]
            S[e] = other + 0.50
            R["permintaan_eksplisit"][e] += delta

    m_star = argmax(E, key = (S[m], -index(m)))
    total = S[text] + S[voice] + S[avatar]

    if S[m_star] > 0:
        C = clamp(round(S[m_star] / total, 2), 0.55, 0.95)
    else:
        C = 0.50
    if e is not null:
        C = 0.95

    switch_detected = (m_star != input_modality)

    return {
        recommended_modality: m_star,
        scores: S,
        scenario_scores: R,
        active_scenarios: keys(R),
        escalation_level: index(m_star) + 1,
        confidence: C,
        modality_switch_detected: switch_detected,
        from_modality: input_modality,
        to_modality: m_star,
        requires_user_confirmation: true
    }

function EVALUATE_INTERACTION(conversation, user_text, current, threshold=5):
    previous = last_assistant_answer(conversation)
    assessment = assess_satisfaction(user_text, previous, current)

    streak = state(conversation).streak
    if assessment.label == "dissatisfied": streak += 1
    if assessment.label == "satisfied":    streak = 0

    auto = null
    if previous exists and streak >= threshold:
        target = next_escalation_modality(current, user_text, bandwidth)
        if target != current:
            auto = {from: current, to: target, trigger_streak: streak}
            streak = 0
            save_state(conversation, modality=target, streak=0)

    save_state(conversation, modality=auto.to or current, streak=streak)
    return {assessment, streak, threshold, auto_switch: auto}
```

`/recommend` menyimpan `scores`, `scenario_scores`, `reason`,
`detected_context`, `interaction`, `auto_switch`, dan `recommended_at_ms` ke
metadata pesan. `/confirm` memakai metadata itu untuk mengeksekusi keputusan
dan menulis `evaluation_log`.

## 7. Contoh perhitungan

### 7.1 V01 — hands-free dan mendesak

Pesan: "Sibuk menyetir, segera jawab singkat". Konteks: `quick_question`,
`urgency=high`, `situation=hands_free`, `bandwidth=medium`.

| Modalitas | Kontribusi | Skor |
|---|---|---|
| text | tidak ada aturan aktif | 0.00 |
| voice | `hands_free` +0.75, `high` +0.65, `quick_question` +0.15, pesan singkat +0.10 | 1.65 |
| avatar | tidak ada aturan aktif | 0.00 |

Pemenang voice. `C = 1.65 / 1.65 = 1.00`, di-clamp menjadi **0.95**. Karena
input text dan target voice, `δ = true`.

### 7.2 T04 — ruang publik dan negasi suara

Pesan: "Saya sedang di depan banyak orang, jangan tampilkan suara". Konteks:
`quick_question`, `situation=public`, `bandwidth=high`.

| Modalitas | Kontribusi | Skor | Status |
|---|---|---|---|
| text | `public` +0.55 | 0.55 | layak |
| voice | `quick_question` +0.15, pesan singkat +0.10 | 0.25 | **dinegasikan** |
| avatar | `bandwidth=high` +0.10 | 0.10 | layak |

`E = {text, avatar}`. Pemenang text. `C = 0.55 / 0.90 ≈ 0.61`. Suara tidak
bisa menang meskipun punya skor, karena batasan negasi bersifat keras.

### 7.3 Permintaan eksplisit

Misalkan konteks menghasilkan `S_text = 1.20`, `S_voice = 0.00`, lalu user
menulis "Tolong pindahkan jawaban ini ke voice karena saya sedang sibuk dan
tidak bisa membaca layar sekarang" (100 karakter, sehingga tidak ada bonus
pesan singkat). Setelah +1.00, `S_voice = 1.00`; karena masih di bawah
`other = 1.20`, hard override menetapkan `S_voice = 1.70`. Pemenang voice
dengan `C = 0.95`, tetapi eksekusi tetap menunggu `accept`.

### 7.4 Eskalasi setelah lima respons tidak memuaskan

Misalkan percakapan dimulai di `text`. Lima pesan berturut-turut dinilai
`dissatisfied` oleh Qwen (mis. "bukan itu", "kurang jelas", "tidak membantu",
"muter", "ulangi"). Pada pesan kelima:

| Turn | Label | Streak sebelum | Streak sesudah | Aksi |
|---|---|---|---|---|
| 1 | dissatisfied | 0 | 1 | rekomendasi normal |
| 2 | dissatisfied | 1 | 2 | rekomendasi normal |
| 3 | dissatisfied | 2 | 3 | rekomendasi normal |
| 4 | dissatisfied | 3 | 4 | rekomendasi normal |
| 5 | dissatisfied | 4 | 5 | **auto-switch text → voice**, streak = 0 |

`auto_switch.trigger_streak = 5`. Frontend mengganti mode, menampilkan
notifikasi, dan menyediakan tombol undo. `/confirm` menjawab di voice dan
`evaluation_log` mencatat `from_modality=text`, `to_modality=voice`, serta
alasan auto-switch.

Jika pesan kelima memuat "jangan pakai suara", target dilewati menjadi
`avatar`; jika `bandwidth=low`, avatar juga dilewati sehingga target kembali
ke `text` dan tidak ada switch.

### 7.5 Rincian skenario T01

Pesan "Tolong analisis kode Python ini dan jelaskan error-nya" (55 karakter)
dengan `intent=technical`, `bandwidth=high`:

| Skenario | text | voice | avatar |
|---|---|---|---|
| `teknis_analitis` | 0.85 | 0.00 | 0.00 |
| `mendesak_singkat` | 0.00 | 0.10 | 0.00 |
| `bandwidth_tinggi` | 0.00 | 0.00 | 0.10 |
| **Total** | **0.85** | **0.10** | **0.10** |

Pemenang text. `sum(scenario_scores) == scores`, sesuai unit test.

## 8. Validasi model

Angka performa di bawah berasal dari run **2 Desember 2026**, sebelum revisi
skenario dan classifier kepuasan aktif penuh. Angka ini tidak boleh disebut
sebagai hasil akhir revisi.

- 15 skenario ber-label: akurasi rekomendasi **100%**, akurasi deteksi switch
  **100%** (in-sample).
- HITL dipatuhi **18/18** untuk **jalur rekomendasi awal**;
  `evaluation_log` tersimpan **18/18**.
- Baseline statis pada label yang sama: tanpa switch **13,3%**, satu modalitas
  **33,3%** (chance level, karena label seimbang 5/5/5).
- Latensi `recommend_client` rata-rata **11.964 ms**, `stored_switching`
  rata-rata **26.426 ms**. Classifier kepuasan menambah satu panggilan Qwen
  pada turn berikutnya, sehingga latensi revisi perlu diukur ulang.

Validasi revisi yang sudah dijalankan:

- **10/10 unit test** deterministik lulus (`python -m unittest discover -s tests`):
  penjumlahan skenario, hard override, tangga eskalasi, negasi, bandwidth
  rendah, dan fallback kepuasan.
- **Smoke test API** dengan 18 skenario `use_llm=false`: semua label
  rekomendasi tetap cocok dan `requires_user_confirmation=true` pada jalur
  normal.
- **Smoke test eskalasi** dengan lima turn `dissatisfied`: auto-switch
  `text → voice` terjadi pada ambang 5, streak kembali 0, dan
  `/interaction/undo` mengembalikan mode.

Yang **belum** dijalankan: evaluasi eskalasi formal pada 18 skenario dengan
Qwen aktif, pengukuran latensi pasca-revisi, dan usability testing responden.
Angka lengkap run lama ada di `evaluation/results/latest.md` dan
`evaluation/README.md`.

## 9. Batasan model

- Bobot bersifat manual dan diturunkan dari aturan SRS, belum dipelajari dari
  data. Pengelompokan skenario hanya merapikan bobot yang sama; belum ada
  pembelajaran bobot per skenario.
- `confidence` bukan probabilitas terkalibrasi; nilainya di-clamp dan dipakai
  sebagai informasi, bukan gerbang keputusan.
- Model belum menangani konflik multi-aturan secara eksplisit (mis. publik +
  curhat + bandwidth rendah); kasus seperti `E03` masih bergantung pada HITL.
- Ekstraksi LLM dapat bervariasi antar-run; guardrail menjaga sinyal eksplisit,
  tetapi label yang samar tetap bisa berubah.
- Klasifikasi kepuasan Qwen menambah latensi dan dapat salah menilai sindiran
  atau konteks budaya. Ambang 5x dan undo adalah mitigasi, bukan jaminan.
- Auto-switch adalah eksepsi HITL. Jika dosen menghendaki HITL mutlak, set
  `INTERACTION_AUTO_SWITCH_ENABLED=false`.
- State streak per `conversation_id`, bukan per akun; percakapan baru memulai
  streak dari nol.
- Belum ada model neural terlatih. Qwen dipakai zero-shot; rencana neural ada
  di `docs/arsitektur.md` bagian 8.

## 10. Rujukan implementasi

- `disiai-backend/engine.py` — enum, skenario, bobot, negasi, hard override,
  tangga eskalasi.
- `disiai-backend/interaction.py` — Qwen classifier kepuasan, fallback,
  evaluasi streak, auto-switch.
- `disiai-backend/extractor.py` — ekstraksi Qwen, guardrail, fallback heuristik.
- `disiai-backend/main.py` — `/recommend`, `/confirm`, `/switch/*`,
  `/interaction/state`, `/interaction/undo`.
- `disiai-backend/memory.py` — `interaction_state` dan preferensi.
- `disiai-backend/tests/test_engine_escalation.py` — unit test deterministik.
- `docs/prd.md` — kebutuhan produk revisi 2.
- `docs/arsitektur.md` — arsitektur dan perbandingan tools.
- `docs/variabel-konteks.md` — definisi variabel dan skenario.
- `DIAGRAMS.md` — diagram mekanisme switch dan alur sistem end-to-end.
