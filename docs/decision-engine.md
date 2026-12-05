# Model dan Diagram Decision Engine DISIAI

Dokumen ini melengkapi Deliverable 3: model/diagram decision engine untuk
switching modalitas. Isinya mengikuti implementasi aktual di
`disiai-backend/engine.py` dan pemanggilannya di `disiai-backend/main.py`.
Daftar variabel konteks ada di `docs/variabel-konteks.md`.

## 1. Posisi engine

Engine **tidak mengeksekusi** perpindahan modalitas. Tugasnya hanya:

1. mengekstrak konteks dari pesan,
2. menghitung skor tiap modalitas,
3. memilih modalitas dengan skor tertinggi,
4. menandai apakah pilihan itu berbeda dari modalitas input.

Eksekusi baru terjadi setelah user memilih `accept` atau `reject` lewat
`/confirm` (HITL). Karena itu, istilah "switching otomatis" dalam penelitian ini
berarti **deteksi dan rekomendasi otomatis**, bukan pemindahan tanpa izin.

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

## 6. Pseudocode

```text
function RECOMMEND(context, text, input_modality):
    N = negated_modalities(text)
    E = [text, voice, avatar] minus N
    if E is empty:
        E = [text, voice, avatar]

    S = { text: 0, voice: 0, avatar: 0 }

    # Tabel 1: tambahkan bobot sesuai kondisi
    S += weights(context, text)

    e = explicit_modality_request(text)
    if e is not null:
        other = max(S[m] for m in E if m != e, default=0)
        if S[e] <= other:
            S[e] = other + 0.50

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
        confidence: C,
        modality_switch_detected: switch_detected,
        from_modality: input_modality,
        to_modality: m_star,
        requires_user_confirmation: true
    }
```

`/recommend` menyimpan `scores`, `reason`, `detected_context`, dan
`recommended_at_ms` ke metadata pesan. `/confirm` memakai metadata itu untuk
mengeksekusi keputusan dan menulis `evaluation_log`.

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

## 8. Validasi model

- 15 skenario ber-label: akurasi rekomendasi **100%**, akurasi deteksi switch
  **100%**.
- HITL dipatuhi **18/18**; `evaluation_log` tersimpan **18/18**.
- Baseline statis pada label yang sama: tanpa switch **13,3%**, satu modalitas
  **33,3%** (chance level, karena label seimbang 5/5/5).
- Latensi `recommend_client` rata-rata **11.964 ms**, `stored_switching`
  rata-rata **26.426 ms**.

Angka lengkap dan keterbatasan ada di `evaluation/results/latest.md` dan
`evaluation/README.md`. Validasi ini mengukur kecocokan terhadap label skenario,
bukan performa di lapangan; usability testing pengguna target belum termasuk.

## 9. Batasan model

- Bobot bersifat manual dan diturunkan dari aturan SRS, belum dipelajari dari
  data.
- `confidence` bukan probabilitas terkalibrasi; nilainya di-clamp dan dipakai
  sebagai informasi, bukan gerbang keputusan.
- Model belum menangani konflik multi-aturan secara eksplisit (mis. publik +
  curhat + bandwidth rendah); kasus seperti `E03` masih bergantung pada HITL.
- Ekstraksi LLM dapat bervariasi antar-run; guardrail menjaga sinyal eksplisit,
  tetapi label yang samar tetap bisa berubah.

## 10. Rujukan implementasi

- `disiai-backend/engine.py` — enum, bobot, negasi, hard override, confidence.
- `disiai-backend/extractor.py` — ekstraksi Qwen, guardrail, fallback heuristik.
- `disiai-backend/main.py` — `/recommend`, `/confirm`, penyimpanan metadata.
- `docs/variabel-konteks.md` — definisi variabel dan skenario.
- `DIAGRAMS.md` — diagram mekanisme switch dan alur sistem end-to-end.
