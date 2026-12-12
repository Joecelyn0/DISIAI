# DISIAI — Ringkasan Teknis untuk Konsultasi Bimbingan

**Cara sistem memilih modalitas, menghitung skor, dan berinisiatif berpindah level**

| Keterangan | Isi |
|---|---|
| Status | Draf konsultasi — bukan naskah skripsi |
| Basis implementasi | commit `a12373d` |
| Tanggal | 12 Desember 2026 |
| Cakupan | mesin rekomendasi, perhitungan skor, HITL, eskalasi, usulan revisi switching |
| Bukan cakupan | PRD, arsitektur lengkap, naskah skripsi |
| Disusun oleh | ____________________ |

> **Cara membaca.** Bagian 1–8 menjelaskan sistem yang **sudah berjalan** dan diverifikasi dari kode. Bagian 9 adalah **usulan revisi** mekanisme perpindahan yang **belum diimplementasikan**; bagian itu disiapkan untuk dibahas dengan pembimbing. Bagian 10–11 merangkum bukti, batasan, dan peta file.

**Daftar isi.** 0 Ringkasan · 1 Peta sistem · 2 Tiga level modalitas · 3 Alur keputusan · 4 Variabel konteks · 5 Skenario dan bobot · 6 Perhitungan skor · 7 Jalur HITL · 8 Eskalasi saat ini · 9 Usulan revisi · 10 Bukti dan batasan · 11 Peta file · Lampiran A–B

---

## 0. Ringkasan satu menit

| Pertanyaan | Jawaban singkat |
|---|---|
| Modalitas apa yang dipilih? | `text`, `voice`, `avatar` — tiga tingkat kekayaan komunikasi. |
| Dari apa keputusan dibuat? | Konteks pesan: `intent`, `urgency`, `situation`, `bandwidth`, preferensi mengetik, preferensi historis, dan fitur teks. |
| Bagaimana skornya? | 10 skenario, 17 aturan bobot. Setiap aturan aktif menambah bobot ke satu modalitas; pemenang adalah skor tertinggi. |
| Apakah skor itu probabilitas? | Bukan. `confidence` hanya ringkasan proporsi skor, bukan akurasi atau probabilitas benar. |
| Kapan rekomendasi dieksekusi? | Jalur normal setelah pengguna memilih `accept` di `/confirm` (HITL). |
| Kapan sistem berinisiatif? | Setelah 5 respons berturut-turut dinilai tidak memuaskan, sistem naik satu level: `text → voice → avatar`, dengan notifikasi, log, dan undo. |
| Apa yang diusulkan? | Pemicu tunggal "5× dissatisfied" diganti *interaction strain* multi-sinyal dengan ambang per level. **Belum diimplementasikan.** |
| Bukti apa yang tersedia? | Rekomendasi 15/15 in-sample; eskalasi 3/3 dengan fallback leksikon; 10/10 unit test. |
| Apa batasannya? | In-sample, bobot *expert judgment*, belum ada data usability asli, akurasi Qwen pada percakapan nyata belum diukur. |

---

## 1. Peta sistem

DISIAI adalah prototipe **modality routing**: pengguna tidak harus selalu memakai teks; sistem memilih cara interaksi yang paling cocok. Frontend Next.js berfungsi sebagai **test client**; logika keputusan ada di backend FastAPI. Semua panggilan dari browser melewati proxy same-origin `/api/disiai/*` agar kredensial server tidak terekspos.

```mermaid
flowchart LR
    subgraph FE["Frontend — test client"]
        U["Pengguna<br/>teks / suara / avatar"] --> P["Proxy<br/>/api/disiai/*"]
    end

    subgraph BE["Backend FastAPI"]
        R["POST /recommend"] --> EX["Ekstraksi<br/>Qwen + guardrail"]
        EX --> SC["Skor 10 skenario<br/>17 aturan"]
        SC --> H{"HITL"}
        R --> IM["Interaction monitor"]
        IM --> AS["Auto-switch"]
        H --> CF["POST /confirm<br/>+ dispatch"]
        AS --> CF
    end

    subgraph DATA["Data dan media"]
        DB[("SQLite<br/>state · log")]
        TTS["Edge-TTS"]
        AV["Avatar mock"]
    end

    P --> R
    CF --> DB
    CF --> TTS
    CF --> AV
```

**Gambar 1.** Komponen utama DISIAI. Jalur atas adalah rekomendasi normal; jalur `Interaction monitor` adalah pengawas kualitas interaksi yang dapat memicu eskalasi.

| Komponen | Tanggung jawab |
|---|---|
| `extractor.py` | Mengubah pesan menjadi `intent`, `urgency`, `situation`, `bandwidth`, dan `signals`; Qwen dibantu guardrail deterministik. |
| `engine.py` | Menghitung 10 skenario, 17 aturan bobot, hard constraint negasi, hard override permintaan eksplisit, dan tangga eskalasi. |
| `interaction.py` | Menilai reaksi pengguna terhadap jawaban sebelumnya, menghitung streak, dan memicu auto-switch bila ambang tercapai. |
| `main.py` | Endpoint `/recommend`, `/confirm`, `/switch/*`, `/interaction/state`, `/interaction/undo`; menyatukan HITL, dispatch, dan log. |
| `logger.py` | Menulis `evaluation_log`: keputusan, modalitas, alasan, confidence, latensi. |

---

## 2. Tiga level modalitas

| Level | Modalitas | Input | Output | Komponen | Cocok untuk |
|---|---|---|---|---|---|
| 1 | `text` | Ketikan atau transkrip suara | Teks terstruktur | Qwen + UI teks | Analisis, kode, dokumen panjang, ruang publik, koneksi rendah |
| 2 | `voice` | Mikrofon → Web Speech API → teks | Teks + audio TTS | Edge-TTS `id-ID-GadisNeural` | Hands-free, mendesak, pertanyaan singkat |
| 3 | `avatar` | Sama seperti voice | Audio + figur avatar | Edge-TTS + avatar mock | Wawancara, konsultasi, refleksi, interaksi interpersonal |

> **Batas penting.** Pada prototipe, semua input dinormalisasi menjadi teks sebelum masuk ke engine. Mode `voice` bukan berarti backend memahami audio mentah; browser yang mentranskrip suara. Mode `avatar` bukan video call; avatar adalah placeholder mock yang dianimasikan dari audio. Jadi "multimodal" di sini berarti **cara interaksi dan presentasi jawaban**, bukan fusi sensor.

```mermaid
stateDiagram-v2
    [*] --> Text
    Text --> Voice: 5 respons dissatisfied<br/>guard lolos
    Voice --> Avatar: 5 respons dissatisfied baru<br/>guard lolos
    Avatar --> Text: 5 respons dissatisfied baru<br/>wrap ke text
```

**Gambar 2.** Tangga eskalasi saat ini. Naik satu tingkat hanya terjadi bila ambang tercapai dan guard lolos; setelah `avatar`, tangga berputar ke `text` karena tidak ada level 4 (kecuali `text` dinegasikan, maka engine melewatinya). Label `satisfied` atau `neutral` tidak memindahkan level; `satisfied` mereset streak, `neutral` mempertahankannya.

Field `escalation_level` pada respons `/recommend` menunjukkan posisi modalitas: 1 = text, 2 = voice, 3 = avatar.

---

## 3. Alur keputusan rekomendasi

```mermaid
flowchart LR
    A["Input + konteks"] --> B["Skor 17 aturan"]
    B --> C["Override · negasi"]
    C --> D["argmax"]
    D --> E{"HITL"}
    E -- "accept" --> F["Eksekusi"]
    E -- "reject" --> G["Tetap input"]
```

**Gambar 3.** Alur pengambilan keputusan pada jalur rekomendasi normal.

Langkahnya:

1. **Ekstraksi konteks.** Qwen 2.5 3B membaca pesan; guardrail kata kunci menjaga sinyal eksplisit tetap stabil.
2. **Override wizard.** Jawaban wizard (`intent`, `urgency`, `situation`, `typing_comfortable`) menimpa hasil ekstraksi dan ditandai `explicit:*`.
3. **Inisialisasi skor.** Semua modalitas mulai dari 0.
4. **Tambahkan aturan.** Setiap aturan yang aktif menambah bobot ke satu modalitas dan dicatat di `scenario_scores`.
5. **Hard override.** Permintaan eksplisit ("pindah ke voice") menaikkan skor modalitas itu agar tidak kalah oleh konteks lain.
6. **Hard constraint.** Modalitas yang dinegasikan ("jangan pakai suara") dikeluarkan dari kandidat pemenang.
7. **Pilih pemenang.** `argmax` skor; jika seri, `text > voice > avatar`.
8. **HITL.** Pada jalur normal, rekomendasi belum dieksekusi sampai pengguna memilih `accept` atau `reject` di `/confirm`.

---

## 4. Variabel konteks dan situasi

### 4.1 Variabel konteks

| Variabel | Nilai | Sumber | Efek skor |
|---|---|---|---|
| `intent` | `technical`, `quick_question`, `interpersonal` | Teks / Qwen / wizard | `technical` → text +0.65; `quick_question` → voice +0.15; `interpersonal` → avatar +0.75 |
| `urgency` | `low`, `medium`, `high` | Teks / Qwen / wizard | `high` → voice +0.65; `low` dan `medium` tidak menambah skor |
| `situation` | `private`, `public`, `hands_free`, `unknown` | Teks / Qwen / wizard | `public` → text +0.55; `hands_free` → voice +0.75; `private` → avatar +0.20 hanya jika ada bukti; `unknown` → 0 |
| `bandwidth` | `low`, `medium`, `high`, `unknown` | Perangkat klien / wizard | `low` → text +0.45; `high` → avatar +0.10; `medium` dan `unknown` → 0 |
| `typing_comfortable` | `true`, `false`, `null` | Wizard | `true` → text +1.00; `false` → voice +0.20 |
| `historical_preference` | `text`, `voice`, `avatar`, `null` | Database | +0.12 ke modalitas yang pernah diterima |
| `signals` | Daftar string | Ekstraksi | Tidak menambah skor; dipakai sebagai bukti privat dan audit |

### 4.2 Situasi yang dikenali

| Situasi | Arti operasional | Contoh pesan | Konsekuensi |
|---|---|---|---|
| `public` | Pengguna berada di ruang yang tidak privat | "Saya di depan banyak orang" | Text +0.55; suara/avatar tidak otomatis dilarang, tetapi kalah skor |
| `hands_free` | Tangan tidak bebas | "Saya sedang menyetir" | Voice +0.75 |
| `private` | Pengguna berada di ruang privat | "Saya di kamar, sendirian" | Avatar +0.20 **hanya jika ada bukti eksplisit**; tanpa bukti, 0 |
| `unknown` | Tidak ada bukti situasi | Pesan biasa tanpa petunjuk tempat | 0; tidak memberi bonus privat |

> **Mengapa `unknown` tidak diberi bobot?** Agar engine tidak memberi bonus avatar hanya karena tebakan LLM. Bonus privat harus bisa diaudit dari `signals` (`privat:`, `guardrail:situation=private`, atau `explicit:situation=private`).

### 4.3 Fitur teks yang ikut menilai

| Fitur | Kondisi | Efek |
|---|---|---|
| Pesan panjang | `len(text) > 400` | text +0.15 |
| Marker kode/teknis | Mengandung tiga backtick, `def `, `function `, `debug`, atau `kode` | text +0.20 |
| Pesan singkat | `0 < len(text) ≤ 80` | voice +0.10 |
| Kata kunci interpersonal | `wawancara`, `interview`, `konsultasi`, `refleksi`, `curhat`, `tatap muka` | avatar +0.90 |
| Permintaan modalitas eksplisit | "pindah ke voice", "pakai avatar" | +1.00 lalu hard override; confidence 0.95 |
| Negasi modalitas | "jangan pakai suara" | Modalitas itu dikeluarkan dari kandidat |

### 4.4 Skenario penggunaan sehari-hari

| ID | Aktor dan tujuan | Kondisi | Variabel dominan | Modalitas diharapkan |
|---|---|---|---|---|
| U1 | Mahasiswa membedah jurnal dan kode | Duduk, koneksi stabil | `technical`, pesan panjang, marker kode | Text |
| U2 | Pengguna minta ringkasan saat menyetir | Tangan tidak bebas, mendesak | `hands_free`, `urgency=high` | Voice |
| U3 | Latihan wawancara kerja | Sendiri, ingin simulasi | `interpersonal`, kata kunci wawancara | Avatar |
| U4 | Curhat di angkutan umum | Ada orang lain, koneksi lambat | `public`, `interpersonal`, `bandwidth=low` | Konflik; HITL memutuskan |
| U5 | Konsultasi privat dari koneksi lemah | Ruang privat, sinyal buruk | `private`, `bandwidth=low` | Text atau voice; avatar ditunda |

### 4.5 Skenario evaluasi

Evaluasi Tahap 5 memakai **18 skenario**: 5 text (T01–T05), 5 voice (V01–V05), 5 avatar (A01–A05), dan 3 eksploratif (E01–E03). Lima belas skenario berlabel dipakai untuk akurasi; tiga eksploratif dipakai sebagai temuan kualitatif. Rincian ada di Lampiran A.

> **Jangan tertukar.** "10 skenario" di Bagian 5 adalah **kategori kebutuhan internal engine**. "18 skenario" adalah **data uji evaluasi**. Keduanya bukan hal yang sama.

---

## 5. Sepuluh skenario dan 17 aturan bobot

Semua modalitas mulai dari 0. Aturan yang tidak aktif tidak menambah skor.

| ID skenario | Aturan aktif | Text | Voice | Avatar | Alasan singkat |
|---|---|---:|---:|---:|---|
| `teknis_analitis` | `intent=technical` | +0.65 | – | – | Tugas analitis paling nyaman dibaca |
|  | pesan > 400 karakter | +0.15 | – | – | Dokumen panjang |
|  | marker kode | +0.20 | – | – | Kode/perintah teknis |
| `privasi_publik` | `situation=public` | +0.55 | – | – | Teks lebih privat |
| `bandwidth_rendah` | `bandwidth=low` | +0.45 | – | – | Teks paling ringan |
| `preferensi_mengetik` | `typing_comfortable=true` | +1.00 | – | – | Jawaban langsung pengguna |
|  | `typing_comfortable=false` | – | +0.20 | – | Suara lebih ringan |
| `hands_free` | `situation=hands_free` | – | +0.75 | – | Tangan tidak bebas |
| `mendesak_singkat` | `urgency=high` | – | +0.65 | – | Butuh jawaban cepat |
|  | `intent=quick_question` | – | +0.15 | – | Pertanyaan singkat |
|  | panjang pesan 1–80 karakter | – | +0.10 | – | Pesan pendek |
| `interpersonal` | `intent=interpersonal` | – | – | +0.75 | Simulasi interpersonal |
|  | kata kunci wawancara/konsultasi/refleksi/curhat | – | – | +0.90 | Sinyal semantik kuat |
|  | `private` + bukti eksplisit | – | – | +0.20 | Konteks privat mendukung |
| `bandwidth_tinggi` | `bandwidth=high` | – | – | +0.10 | Video/avatar layak |
| `permintaan_eksplisit` | pengguna meminta modalitas | +1.00 | +1.00 | +1.00 | Permintaan langsung; hard override |
| `preferensi_historis` | pernah menerima modalitas | +0.12 | +0.12 | +0.12 | Tie-breaker kecil |

**Total: 17 aturan.** Rinciannya: `teknis_analitis` 3, `preferensi_mengetik` 2, `mendesak_singkat` 3, `interpersonal` 3, dan enam skenario lain masing-masing 1.

> **Cara membaca dua baris terakhir.** Pada `permintaan_eksplisit`, +1.00 hanya diberikan kepada modalitas yang diminta, bukan ke ketiganya. Pada `preferensi_historis`, +0.12 hanya diberikan kepada modalitas yang pernah diterima.

### 5.1 Mengapa bobotnya seperti itu

Bobot ditetapkan dengan **expert judgment**, bukan hasil regresi atau learning. Urutan prioritas desainnya:

```text
permintaan eksplisit / jawaban wizard
        > konteks kuat (hands-free, publik, teknis, interpersonal)
        > kelayakan teknis (bandwidth)
        > preferensi historis
```

- **+1.00** untuk permintaan eksplisit dan "nyaman mengetik" karena keduanya jawaban langsung pengguna, bukan inferensi.
- **+0.90** untuk kata kunci wawancara/konsultasi karena sinyal semantiknya kuat.
- **+0.75 / +0.65** untuk hands-free, interpersonal, urgensi, dan teknis karena konteksnya jelas.
- **+0.55 / +0.45** untuk publik dan bandwidth rendah karena menyangkut privasi dan kelayakan.
- **+0.10 / +0.12 / +0.15 / +0.20** adalah sinyal pendukung atau tie-breaker, bukan penentu tunggal.

`urgency=medium`, `situation=unknown`, dan `bandwidth=medium/unknown` sengaja tidak diberi bobot langsung.

---

## 6. Cara perhitungan skor

### 6.1 Rumus

```text
scenario_scores[s][m] = Σ_k w(s,m,k) · I(s,k)
S_m                  = Σ_s scenario_scores[s][m]
m*                   = argmax_{m ∈ E} (S_m, -index(m))
C                    = clamp(round(S_m* / ΣS, 2), 0.55, 0.95)
```

Keterangan:

- `m` = modalitas (`text`, `voice`, `avatar`).
- `s` = skenario.
- `k` = aturan di dalam skenario.
- `w` = bobot; `I` = 1 jika kondisi aktif, 0 jika tidak.
- `E` = himpunan modalitas yang tidak dinegasikan.
- `index(m)` = urutan `text=0`, `voice=1`, `avatar=2`; dipakai untuk tie-break.

### 6.2 Langkah perhitungan

1. Ekstrak konteks dan terapkan override wizard.
2. Set `S_text = S_voice = S_avatar = 0`.
3. Untuk setiap aturan aktif, tambahkan bobot ke modalitasnya.
4. Simpan kontribusi per skenario di `scenario_scores`.
5. Terapkan hard override bila ada permintaan eksplisit.
6. Bentuk `E` dengan mengeluarkan modalitas yang dinegasikan.
7. Pilih `m*` dengan skor tertinggi; tie-break `text > voice > avatar`.
8. Hitung `C`; tandai `modality_switch_detected` bila `m* ≠ input_modality`.
9. Kembalikan rekomendasi; eksekusi menunggu HITL.

### 6.3 Aturan khusus

**a. Permintaan eksplisit = hard override**

Jika pengguna menulis "pindah ke voice" atau "pakai avatar", engine menambahkan +1.00 ke modalitas itu. Setelah semua skor dihitung:

```text
other = max(S_m untuk m ∈ E, m ≠ e), atau 0
S_e   = max(S_e, other + 0.50)
C     = 0.95
```

Hard override hanya mengubah **rekomendasi**; eksekusi tetap menunggu `accept`.

**b. Negasi = hard constraint**

Frasa seperti "jangan pakai suara" atau "tanpa avatar" mengeluarkan modalitas dari `E`:

```text
E = M \ N
jika E kosong: E = M
```

Jika semua modalitas dinegasikan, engine kembali ke himpunan penuh karena tidak ada batasan yang bisa dipenuhi.

**c. Bukti privat**

`situation=private` hanya memberi +0.20 kepada avatar jika ada bukti di `signals`. Tanpa bukti, label privat tidak memberi bonus apa pun.

**d. Tie-break**

Jika skor sama: `text > voice > avatar`. Teks adalah modalitas paling aman dan paling ringan sebagai default.

**e. Confidence bukan probabilitas**

`C` hanya informasi untuk pengguna, bukan ambang pemicu switch. Switch ditentukan oleh `m* ≠ input_modality`. Nilai `C` di-clamp 0.55–0.95; permintaan eksplisit selalu 0.95.

### 6.4 Contoh perhitungan

**Contoh A — pesan teknis**

Pesan: "Tolong analisis kode Python ini dan jelaskan error-nya"  
Konteks: `intent=technical`, `bandwidth=high`, panjang 54 karakter.

| Skenario | Text | Voice | Avatar |
|---|---:|---:|---:|
| `teknis_analitis` | 0.85 | 0.00 | 0.00 |
| `mendesak_singkat` | 0.00 | 0.10 | 0.00 |
| `bandwidth_tinggi` | 0.00 | 0.00 | 0.10 |
| **Total** | **0.85** | **0.10** | **0.10** |

Pemenang: **text**. `C = 0.85 / 1.05 = 0.81`.

**Contoh B — hands-free dan mendesak**

Pesan: "Sibuk menyetir, segera jawab singkat"  
Konteks: `quick_question`, `urgency=high`, `situation=hands_free`, `bandwidth=medium`.

| Skenario | Text | Voice | Avatar |
|---|---:|---:|---:|
| `hands_free` | 0.00 | 0.75 | 0.00 |
| `mendesak_singkat` | 0.00 | 0.90 | 0.00 |
| **Total** | **0.00** | **1.65** | **0.00** |

Pemenang: **voice**. `C = 1.65 / 1.65 = 1.00`, di-clamp menjadi **0.95**.

**Contoh C — ruang publik dan negasi suara**

Pesan: "Saya sedang di depan banyak orang, jangan tampilkan suara"  
Konteks: `quick_question`, `situation=public`, `bandwidth=high`.

| Skenario | Text | Voice | Avatar | Status |
|---|---:|---:|---:|---|
| `privasi_publik` | 0.55 | 0.00 | 0.00 | layak |
| `mendesak_singkat` | 0.00 | 0.25 | 0.00 | **dinegasikan** |
| `bandwidth_tinggi` | 0.00 | 0.00 | 0.10 | layak |
| **Total** | **0.55** | **0.25** | **0.10** | |

Voice tetap punya skor, tetapi tidak boleh menang karena negasi adalah hard constraint. Pemenang: **text**. `C = 0.55 / 0.90 = 0.61`.

**Contoh D — permintaan eksplisit mengalahkan konteks**

Konteks: pesan teknis panjang + marker kode + wizard "nyaman mengetik" + pengguna menulis "pindah ke avatar".

| Modalitas | Skor sebelum override | Skor akhir |
|---|---:|---:|
| text | 0.65 + 0.15 + 0.20 + 1.00 = 2.00 | 2.00 |
| voice | 0.00 | 0.00 |
| avatar | 1.00 (permintaan eksplisit) | **2.50** (other + 0.50) |

Pemenang: **avatar**, `C = 0.95`. Eksekusi tetap menunggu `accept`; pengguna bisa menolak dan tetap di text.

### 6.5 Sifat audit

`scenario_scores` adalah rincian per skenario. Jumlah kolom modalitas pada `scenario_scores` selalu sama dengan `scores`:

```text
Σ_s scenario_scores[s][m] = scores[m]
```

Unit test memastikan sifat ini. Rincian tidak mengubah pemenang; ia membuka "kotak hitam" perhitungan.

> **Catatan teknis.** Cabang `total = 0` (confidence 0.50) ada sebagai pengaman, tetapi normalnya tidak tercapai karena `intent` selalu salah satu dari tiga nilai dan selalu memberi minimal satu sinyal.

---

## 7. Jalur HITL normal

```mermaid
sequenceDiagram
    autonumber
    participant U as Pengguna
    participant FE as Frontend
    participant BE as Backend
    participant EN as Engine
    participant DB as Database

    U->>FE: tulis / ucapkan pesan
    FE->>BE: POST /recommend
    BE->>EN: ekstraksi konteks + recommend()
    EN-->>BE: recommended_modality + scores
    BE->>DB: simpan pesan + metadata
    BE-->>FE: rekomendasi (belum eksekusi)
    FE-->>U: kartu rekomendasi
    U->>FE: accept / reject
    FE->>BE: POST /confirm
    BE->>BE: _dispatch(target)
    BE->>DB: simpan jawaban + evaluation_log
    BE-->>FE: jawaban + media
    FE-->>U: text / audio / avatar
```

**Gambar 4.** Siklus satu turn pada jalur rekomendasi normal. Tidak ada jawaban yang dihasilkan sebelum `/confirm`.

Yang dicatat di `evaluation_log`:

- `recommended_modality` dan `target_modality`
- `user_decision` (`accept`, `reject`, atau `undo`)
- `from_modality` dan `to_modality`
- `modality_switch_detected`
- `reason` dan `confidence`
- `switching_latency_ms`

Pada run 18 skenario, keputusan pengguna sesuai eksekusi **18/18** dan baris log tersimpan **18/18**. Angka ini berlaku untuk jalur rekomendasi awal, bukan untuk auto-switch.

---

## 8. Mekanisme inisiatif sistem yang berjalan saat ini

### 8.1 Apa yang dinilai

Sistem tidak menilai "sentimen umum" pesan. Yang dinilai adalah **reaksi pengguna terhadap jawaban asisten sebelumnya** pada modalitas aktif. Penilaian dilakukan `interaction.py` dengan Qwen; jika Qwen tidak tersedia, fallback leksikon deterministik dipakai.

Label:

- `satisfied` — berterima kasih, menyatakan jelas/membantu/cocok.
- `neutral` — pertanyaan lanjutan biasa atau tidak ada sinyal jelas.
- `dissatisfied` — menyatakan salah/bukan itu/kurang jelas/tidak membantu, meminta ulang, frustrasi.

### 8.2 Streak dan ambang

| Label | Efek pada `dissatisfaction_streak` |
|---|---|
| `satisfied` | reset ke 0 |
| `neutral` | tidak berubah |
| `dissatisfied` | +1 |

Ambang default: **5**. Turn pertama tidak dinilai karena belum ada jawaban asisten sebelumnya.

### 8.3 Alur eskalasi

```mermaid
sequenceDiagram
    autonumber
    participant U as Pengguna
    participant FE as Frontend
    participant BE as Backend
    participant IM as Monitor
    participant H as Handler

    U->>FE: turn 1 — pertanyaan awal
    FE->>BE: POST /recommend (text)
    BE->>IM: belum ada jawaban sebelumnya
    IM-->>BE: neutral, streak 0
    BE-->>FE: rekomendasi text, HITL
    U->>FE: accept
    FE->>BE: POST /confirm
    BE->>H: jawaban text
    H-->>FE: jawaban text

    Note over U,IM: Turn 2–5: empat respons dissatisfied (streak 1–4)
    U->>FE: "bukan itu, kurang jelas" (contoh)
    FE->>BE: POST /recommend
    BE->>IM: nilai jawaban sebelumnya
    IM-->>BE: dissatisfied, streak 1–4
    BE-->>FE: tetap text

    Note over U,IM: Turn 6: respons dissatisfied kelima
    U->>FE: "jawabanmu belum menjawab"
    FE->>BE: POST /recommend
    BE->>IM: nilai
    IM-->>BE: dissatisfied, streak 5
    BE->>BE: next_escalation_modality(text) = voice
    BE-->>FE: auto_switch applied, active voice
    FE->>BE: POST /confirm (target voice)
    BE->>H: jawaban voice + TTS
    H-->>FE: audio
    Note over FE: notifikasi + tombol undo
```

**Gambar 5.** Eskalasi saat ini: lima respons `dissatisfied` (turn 2–6) memicu `text → voice` pada turn 6.

### 8.4 Tabel turn

| Turn | Pesan pengguna | Label | Streak | Aksi sistem |
|---|---|---|---:|---|
| 1 | "Tolong analisis kode Python ini" | `neutral` | 0 | Rekomendasi text, HITL, jawaban text |
| 2 | "Bukan itu, kurang jelas" | `dissatisfied` | 1 | Tetap text |
| 3 | "Salah, bukan maksud saya" | `dissatisfied` | 2 | Tetap text |
| 4 | "Jawabanmu muter" | `dissatisfied` | 3 | Tetap text |
| 5 | "Belum menjawab, ulangi" | `dissatisfied` | 4 | Tetap text |
| 6 | "Tidak sesuai, masih salah" | `dissatisfied` | **5** | **Auto-switch text → voice** |

### 8.5 Respons saat auto-switch

Pada turn 6, `/recommend` mengembalikan dua hal yang berbeda:

- `recommended_modality` = hasil skor isi/konteks, bisa tetap `text`.
- `active_modality` = modalitas yang benar-benar dipakai setelah eskalasi, yaitu `voice`.

Contoh ringkas:

```json
{
  "recommended_modality": "text",
  "active_modality": "voice",
  "requires_user_confirmation": false,
  "interaction": {
    "satisfaction": { "label": "dissatisfied", "score": 0.2 },
    "dissatisfaction_streak": 0,
    "trigger_streak": 5,
    "threshold": 5
  },
  "auto_switch": {
    "applied": true,
    "from_modality": "text",
    "to_modality": "voice",
    "trigger_streak": 5,
    "undo_available": true,
    "mode": "automatic_after_threshold"
  }
}
```

`requires_user_confirmation=false` karena ini jalur eskalasi, bukan kartu HITL biasa.

### 8.6 Perilaku frontend

1. Frontend mengganti mode aktif menjadi `voice`.
2. Menampilkan notifikasi: "Sistem mendeteksi 5 respons tidak memuaskan. Mode otomatis naik ke Suara."
3. Tidak menampilkan kartu rekomendasi biasa.
4. Memanggil `/confirm` dengan `target_modality=voice`.
5. Menampilkan tombol **"Kembali ke Teks"** sebagai undo.

### 8.7 Guard dan undo

- Modalitas yang dinegasikan pada pesan terbaru dilewati.
- `avatar` dilewati jika `bandwidth=low`.
- Jika semua tingkat berikutnya terblokir, tidak ada switch.
- Setelah `avatar`, tangga berputar ke `text` (wrap) karena tidak ada level 4; saran *human handoff* baru diusulkan di Bagian 9.
- `POST /interaction/undo` mengembalikan modalitas sebelumnya, mereset streak, dan mencatat `user_decision="undo"` di `evaluation_log`.

### 8.8 Nuansa "lima respons berturut-turut"

Dalam kode saat ini, `neutral` **tidak mereset** streak. Jadi "5 respons berturut-turut" berarti **5 label `dissatisfied` sejak terakhir `satisfied`**, bukan harus lima turn berurutan tanpa `neutral`. Jika pembimbing menghendaki strictly consecutive, `neutral` harus ikut mereset streak. Ini salah satu pertanyaan terbuka di Bagian 9.11.

### 8.9 Mengapa mekanisme ini masih terbatas

Pemicu tunggal "5× `dissatisfied`" hanya menangkap pengguna yang **mengeluh eksplisit**. Padahal kegagalan interaksi sering muncul sebagai:

- "Masih belum paham, maksudnya apa?"
- "Makin lama makin ga jelas."
- "Itu tadi maksudnya gimana?"
- Pengguna mengulang pertanyaan dengan versi yang makin pendek/ambigu.

Pola seperti ini belum tentu mengandung kata "salah" atau "tidak membantu". Karena itu Bagian 9 mengusulkan **interaction strain** multi-sinyal.

---

## 9. Usulan revisi: interaction strain multi-sinyal

> **Status: usulan, belum diimplementasikan.** Kode saat ini masih memakai ambang 5× `dissatisfied`. Bagian ini disiapkan untuk dibahas dengan pembimbing sebelum diubah. Skor 10 skenario dan 17 aturan bobot **tidak diubah** oleh usulan ini; yang berubah hanya lapisan pemantau interaksi dan pengendali perpindahan.

### 9.1 Gagasan utama

Jangan hanya menghitung "berapa kali pengguna bilang tidak puas". Hitung **beban interaksi** (`strain`) dari beberapa jenis sinyal dalam jendela beberapa turn:

- keluhan eksplisit,
- ketidakpahaman,
- upaya memperbaiki pertanyaan,
- degradasi kualitas prompt,
- sinyal positif sebagai reset.

Perpindahan tetap **per level**, tetapi ambangnya berbeda dan harus didukung **minimal dua jenis sinyal** agar tidak mudah salah picu.

### 9.2 Jenis sinyal dan poin

| Sinyal | Contoh | Poin |
|---|---|---:|
| `explicit_negative` | "Bukan itu", "salah", "tidak membantu", "muter", "ribet" | 2 |
| `comprehension_failure` | "Masih belum paham", "maksudnya apa?", "terlalu rumit", "bingung" | 2 |
| `repair_attempt` | "Ulangi", "coba jelaskan lagi", pengguna mengulang pertanyaan | 1 |
| `prompt_degradation` | Pesan makin pendek/ambigu, "itu/tadi/gitu", pertanyaan berulang, makin sering minta klarifikasi | 1 |
| `positive` | "Paham", "jelas", "membantu", "makasih" | reset |
| `neutral` | Pertanyaan lanjutan biasa | 0 (decay 1) |

`prompt_degradation` **tidak boleh menjadi pemicu tunggal**. Ia hanya menambah bukti jika sudah ada `comprehension_failure` atau `repair_attempt`. Pesan pendek bisa efisien; yang dihitung adalah perubahan relatif terhadap baseline pengguna.

### 9.3 Rumus dan syarat pindah

```text
strain = Σ poin sinyal dalam 5 turn terakhir

switch jika:
  (strain ≥ T_level dan jenis_sinyal ≥ 2)
  ATAU
  explicit_negative ≥ 3
```

Jalur kedua adalah **fast path** untuk koreksi eksplisit yang berulang. Jalur pertama menangani kasus yang lebih halus: pengguna tidak bilang "salah", tetapi makin tidak paham dan prompt-nya makin kabur.

### 9.4 Ambang per level

| Transisi | Ambang | Guard | Kebijakan |
|---|---:|---|---|
| Text → Voice | `T1 = 5` | voice tidak dinegasikan | auto-switch + notifikasi + undo |
| Voice → Avatar | `T2 = 6` | avatar tidak dinegasikan; bandwidth ≠ low | auto-switch + notifikasi + undo |
| Avatar → Text | `T3 = 6` | tidak ada level 4; text tidak dinegasikan | wrap ke text + saran human handoff |
| Reset | — | `positive` | strain = 0 |
| Decay | — | `neutral` | strain turun 1, minimum 0 |
| Cooldown | — | 2 turn setelah switch | mencegah osilasi |

`T2` lebih tinggi dari `T1` karena voice relatif murah, sedangkan avatar lebih berat: butuh bandwidth, waktu render, dan lebih personal.

### 9.5 Alur keputusan usulan

```mermaid
flowchart LR
    A["Pesan + jawaban<br/>sebelumnya"] --> B["Klasifikasi sinyal<br/>Qwen + fallback"]
    B --> C["Window 5 turn<br/>explicit · comprehension<br/>repair · degradation"]
    C --> D["Hitung strain<br/>positive reset · neutral decay"]
    D --> E{"strain ≥ T_level<br/>dan ≥ 2 jenis sinyal?"}
    E -- "tidak" --> F["Tetap di level"]
    E -- "ya" --> G{"Guard lolos?<br/>negasi · bandwidth · cooldown"}
    G -- "tidak" --> F
    G -- "ya" --> H["Naik satu level<br/>text -> voice -> avatar -> text"]
    H --> I["Notifikasi + undo<br/>+ log evidence"]
```

**Gambar 6.** Alur usulan: strain dihitung dari window, lalu difilter guard sebelum perpindahan.

### 9.6 Transisi per level (usulan)

```mermaid
stateDiagram-v2
    [*] --> Text
    Text --> Voice: strain ≥ 5<br/>≥ 2 jenis sinyal
    Voice --> Avatar: strain ≥ 6<br/>≥ 2 jenis sinyal
    Avatar --> Text: strain ≥ 6<br/>wrap + handoff
```

**Gambar 7.** Transisi usulan. Angka dapat diubah setelah diskusi; yang penting adalah struktur ambang per level dan syarat jenis sinyal. Sinyal `positive` atau strain di bawah ambang tidak memindahkan level; `positive` mereset strain, `neutral` menurunkannya satu poin.

### 9.7 Contoh akumulasi strain

| Turn | Pesan pengguna | Sinyal | Poin | Strain |
|---|---|---|---:|---:|
| 1 | "Tolong analisis kode Python ini" | — (jawaban text) | 0 | 0 |
| 2 | "Masih belum paham, maksudnya apa?" | `comprehension_failure` | +2 | 2 |
| 3 | "Coba jelaskan lagi" | `repair_attempt` | +1 | 3 |
| 4 | "Itu tadi gimana?" | `prompt_degradation` | +1 | 4 |
| 5 | "Bukan itu, masih salah" | `explicit_negative` | +2 | **6** |

Pada turn 5: `strain=6 ≥ T1=5`, jenis sinyal ≥ 2, guard lolos → **auto-switch text → voice**. Setelah switch, strain direset dan cooldown 2 turn.

### 9.8 Mengapa lebih kuat dari pemicu tunggal

| Aspek | Versi 5× dissatisfied | Versi multi-sinyal |
|---|---|---|
| Jenis bukti | Hanya keluhan eksplisit | Keluhan, ketidakpahaman, repair, degradasi prompt |
| Pengguna yang tidak mengeluh | Tidak terdeteksi | Terdeteksi lewat permintaan klarifikasi |
| Prompt makin ambigu | Tidak dihitung | Menjadi sinyal pendukung |
| Risiko false positive | Rendah tetapi lambat | Dikontrol dengan minimal 2 jenis sinyal |
| Per level | Satu ambang | Ambang berbeda per level |
| Audit | Hanya streak | Evidence per sinyal, jenis, dan turn |
| Evaluasi | 3 kasus | Bisa diuji per kategori sinyal |

### 9.9 Yang tetap dipertahankan

- **10 skenario dan 17 aturan bobot tidak diubah.**
- `recommended_modality`, `scores`, dan `scenario_scores` tetap dihitung seperti sekarang.
- Jalur normal tetap HITL.
- Auto-switch tetap punya notifikasi, undo, dan `evaluation_log`.
- Guard negasi dan bandwidth tetap berlaku.
- `engine.py` tidak disentuh; perubahan ada di `interaction.py`, `main.py`, `memory.py`, dan test.

### 9.10 Dampak implementasi dan rencana uji

| File | Perubahan |
|---|---|
| `interaction.py` | Signal extractor + strain controller; Qwen diminta mengembalikan `satisfaction`, `understanding`, `clarity`, `signals`. |
| `main.py` | Respons `interaction` dan `auto_switch` membawa `strain`, `signal_types`, dan `evidence`. |
| `memory.py` | `interaction_state` menyimpan `level`, `strain`, `signal_window`, `last_switch_turn`. |
| `evaluation/run_escalation.py` | Kasus uji baru per kategori sinyal. |
| `docs/decision-engine.md` | Tabel transisi dan diagram diperbarui. |

Rencana uji:

| Kasus uji | Ekspektasi |
|---|---|
| 3× `explicit_negative` | Text → Voice lebih cepat (fast path) |
| 2× `comprehension_failure` + 1× `repair` + 1× `degradation` | Text → Voice |
| 3× `degradation` saja | **Tidak** switch; mencegah false positive |
| `positive` di tengah | Strain reset |
| 5–6 evidence di voice | Voice → Avatar |
| "Jangan pakai suara" | Voice dilewati |
| Bandwidth rendah | Avatar dilewati |
| Undo | Kembali ke level sebelumnya, log tercatat |

Metrik yang bisa dilaporkan: waktu sampai switch (turn-to-switch), precision/recall switch, false positive rate, undo rate, task success, dan kepuasan sebelum/sesudah switch.

### 9.11 Pertanyaan untuk pembimbing

1. Apakah `neutral` harus **mereset** streak, atau tetap **decay 1** seperti usulan?
2. Apakah "5 respons" harus benar-benar **strictly consecutive**, atau window 5 turn dengan bobot?
3. Apakah ambang `T1=5`, `T2=6`, `T3=6` masuk akal, atau perlu diubah setelah uji coba?
4. Apakah `voice → avatar` sebaiknya **auto-switch** atau tetap **HITL** karena avatar lebih berat?
5. Apakah `prompt_degradation` layak dipakai, atau terlalu berisiko false positive?
6. Apakah revisi ini diimplementasikan sekarang, atau setelah data usability terkumpul?

---

## 10. Bukti evaluasi dan batasan

### 10.1 Angka yang tersedia

| Metrik | Nilai | Catatan |
|---|---:|---|
| Akurasi rekomendasi (15 skenario berlabel) | 100.0% (15/15) | **In-sample**, bukan generalisasi |
| Baseline pertahankan input | 13.3% (2/15) | Tanpa switch |
| Baseline selalu text/voice/avatar | 33.3% (5/15) | Masing-masing |
| Tingkat penerimaan (`accept`) | 72.2% (13/18) | Termasuk 3 skenario eksploratif |
| Keputusan user sesuai eksekusi | 18/18 | Jalur rekomendasi awal |
| Baris `evaluation_log` | 18/18 | |
| Latensi `/recommend` rata-rata | 11.963,8 ms | Run 2 Des 2026, sebelum revisi classifier aktif penuh |
| Latensi `/confirm` rata-rata | 26.228,3 ms | Termasuk generasi jawaban + TTS |
| Eskalasi otomatis | 3/3 kasus lulus | Memakai fallback leksikon, bukan Qwen |
| Unit test deterministik | 10/10 lulus | Skor, negasi, override, eskalasi |

### 10.2 Batasan yang harus disebut

1. **In-sample.** 15 skenario berlabel masih sama dengan data yang dipakai menyetel aturan; 100% bukan bukti generalisasi.
2. **Bobot expert judgment.** Belum ada regresi/learning; belum ada sensitivity analysis.
3. **Confidence belum dikalibrasi.** `C` bukan probabilitas benar.
4. **Classifier Qwen belum diukur** pada percakapan nyata; bukti eskalasi 3/3 memakai fallback leksikon.
5. **Belum ada data usability asli.** Sesi responden belum dijalankan; angka usability tidak boleh direkayasa.
6. **Avatar mock.** Bukan SadTalker real-time; bukan wajah manusia asli.
7. **Latensi lokal.** Angka 12–26 detik berasal dari mesin lokal, bukan produksi.
8. **Neutral tidak mereset streak.** Perlu keputusan metodologis.
9. **Ambang 5 belum dioptimasi.** Masih default demo.
10. **Preferensi historis per percakapan.** Belum per akun karena prototipe belum memiliki autentikasi.
11. **Bandwidth bergantung pada browser.** Firefox/Safari dapat mengembalikan `unknown`.

### 10.3 Klaim yang aman

| Jangan bilang | Bilang |
|---|---|
| "Sistem 100% akurat" | "Sistem mencapai 15/15 pada 15 skenario **in-sample**." |
| "AI belajar sendiri" | "Bobot ditetapkan **expert judgment**; belum ada learning." |
| "Multimodal sensor fusion" | "**Modality routing**: cara interaksi dan presentasi jawaban." |
| "Auto-switch terbukti meningkatkan kepuasan" | "Auto-switch sudah diuji **fungsional**; dampak kepuasan belum diukur." |
| "Classifier Qwen teruji" | "Fallback leksikon yang diuji; akurasi Qwen belum diukur." |

---

## 11. Peta file dan verifikasi

| File | Isi |
|---|---|
| `disiai-backend/engine.py` | 10 skenario, 17 aturan, hard constraint, hard override, tangga eskalasi |
| `disiai-backend/interaction.py` | Klasifikasi kepuasan, streak, auto-switch |
| `disiai-backend/main.py` | `/recommend`, `/confirm`, `/switch/*`, `/interaction/state`, `/interaction/undo` |
| `disiai-backend/memory.py` | `interaction_state` dan preferensi |
| `disiai-backend/tests/test_engine_escalation.py` | 10 unit test deterministik |
| `evaluation/run_escalation.py` | Runner 3 kasus eskalasi |
| `evaluation/results/latest.md` | Hasil rekomendasi 18 skenario |
| `evaluation/results/escalation_latest.md` | Hasil eskalasi 3/3 |
| `docs/decision-engine.md` | Model skor formal, pseudocode, contoh |
| `docs/variabel-konteks.md` | Definisi variabel dan 18 skenario |
| `docs/sistem-detail.md` | Q&A bimbingan dan provenance input/output |

Menjalankan unit test:

```powershell
cd disiai-backend
.\.venv\Scripts\python -m unittest discover -s tests -v
```

Menjalankan evaluasi eskalasi (backend harus aktif):

```powershell
python evaluation\run_escalation.py --base-url http://127.0.0.1:8000 --use-llm false
```

---

## Lampiran A — 18 skenario evaluasi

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

E01–E03 tidak dihitung dalam akurasi karena tidak punya label target. Ketiganya dipakai sebagai temuan kualitatif tentang batas aturan.

---

## Lampiran B — Glosarium

| Istilah | Arti |
|---|---|
| **Modalitas** | Cara interaksi dan presentasi jawaban: `text`, `voice`, `avatar`. |
| **Skenario engine** | Kategori kebutuhan internal yang mengelompokkan aturan bobot (10 buah). |
| **Skenario evaluasi** | Data uji berlabel untuk mengukur rekomendasi (18 buah, 15 berlabel). |
| **HITL** | *Human-in-the-loop*: rekomendasi tidak dieksekusi tanpa `accept`/`reject`. |
| **Hard constraint** | Batasan yang tidak bisa dilanggar, mis. modalitas yang dinegasikan. |
| **Hard override** | Permintaan eksplisit pengguna yang tidak boleh kalah oleh konteks lain. |
| **Streak** | Jumlah label `dissatisfied` sejak terakhir `satisfied`. |
| **Strain** | Usulan skor beban interaksi dari beberapa jenis sinyal. |
| **In-sample** | Data evaluasi masih sama dengan data yang dipakai menyetel aturan. |
| **Mock** | Placeholder yang meniru bentuk luar, bukan kualitas penuh. |

---

*Dokumen ini adalah bahan konsultasi, bukan Deliverable 6. Angka usability belum diisi karena sesi responden belum dijalankan.*

