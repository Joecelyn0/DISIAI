# PRD — DISIAI: Adaptive Multimodal Interaction Middleware

- **Versi:** 2.0 (revisi pasca-bimbingan)
- **Status:** prototipe penelitian, bukan produk produksi
- **Pemilik:** peneliti Proyek Individu, Departemen DTETI
- **Dokumen terkait:** `docs/arsitektur.md`, `docs/decision-engine.md`,
  `docs/variabel-konteks.md`, `docs/sistem-detail.md`

## 1. Ringkasan

DISIAI adalah middleware yang memilih **cara interaksi** yang paling cocok
antara **text**, **voice**, dan **avatar** berdasarkan konteks pesan, kondisi
pengguna, dan kualitas interaksi sebelumnya. Frontend Next.js adalah *test
client*; kontribusi utama penelitian ada di backend, decision engine, dan
evaluasi.

Revisi bimbingan menambahkan dua hal:

1. **Perhitungan berbasis skenario/tugas** dengan bobot yang eksplisit, agar
   keputusan modalitas tidak terlihat seperti satu skor datar.
2. **Inisiatif sistem**: setelah pola respons pengguna dinilai tidak memuaskan
   secara berulang, sistem otomatis menaikkan modalitas satu tingkat
   (`text → voice → avatar`) tanpa menunggu pengguna meminta pindah.

> **Batas HITL.** Rekomendasi awal tetap memakai *human-in-the-loop*:
> `/recommend` tidak mengeksekusi apa pun sampai pengguna memilih
> `accept`/`reject` di `/confirm`. Auto-switch hanya berlaku pada jalur
> eskalasi setelah ambang ketidakpuasan tercapai, dicatat di
> `evaluation_log`, dan dapat diurungkan.

## 2. Latar belakang dan masalah

Pengguna dengan kebutuhan berbeda tidak selalu nyaman dengan satu modalitas.
Membaca analisis kode lebih cocok dengan teks; menyetir membutuhkan suara;
latihan wawancara membutuhkan kehadiran visual. Sistem konvensional meminta
pengguna memilih mode sendiri, sehingga:

- pengguna harus tahu mode apa yang tersedia dan kapan harus pindah;
- pengguna yang frustrasi karena jawaban tidak cocok harus meminta ulang;
- keputusan perpindahan sulit diaudit jika hanya berupa tebakan model.

DISIAI menjawabnya dengan aturan yang dapat diaudit, ekstraksi konteks berbasis
LLM, dan jalur eskalasi yang berinisiatif tetapi tercatat.

## 3. Tujuan dan non-tujuan

### 3.1 Tujuan

| ID | Tujuan | Ukuran keberhasilan |
|---|---|---|
| G1 | Memilih modalitas yang sesuai konteks | Kecocokan dengan label skenario uji |
| G2 | Menjaga kendali manusia pada keputusan awal | 100% respons `/recommend` meminta konfirmasi |
| G3 | Menjelaskan alasan keputusan | `reason`, `scores`, `scenario_scores`, `signals` tersimpan |
| G4 | Berinisiatif saat interaksi gagal | Auto-switch setelah 5 respons tidak memuaskan |
| G5 | Menyediakan bukti evaluasi | `evaluation_log` + runner metrik + unit test |
| G6 | Menjaga data sensitif tetap server-side | Tidak ada kredensial/DB URL di browser |

### 3.2 Non-tujuan

- Bukan aplikasi chat produksi dengan autentikasi, billing, atau multi-tenant.
- Bukan sistem pemahaman gambar/video/audio mentah di jalur utama.
- Bukan avatar real-time atau video call. Avatar adalah mock on-demand;
  SadTalker hanya jalur opsional.
- Bukan RAG, fine-tuning, atau model neural yang dilatih khusus untuk
  klasifikasi kepuasan pada iterasi ini.
- Bukan pengganti penilaian manusia: auto-switch tetap dapat diurungkan.

## 4. Pengguna dan peran

| Peran | Kebutuhan utama |
|---|---|
| Pengguna umum | Jawaban yang nyaman tanpa harus tahu istilah modalitas |
| Mahasiswa/peneliti | Analisis teknis, dokumen panjang, sitasi |
| Pengguna hands-free | Jawaban suara saat menyetir/memasak |
| Pencari konsultasi | Simulasi wawancara/refleksi dengan avatar |
| Peneliti/evaluator | Log keputusan, metrik, dan reproduksibilitas |
| Dosen pembimbing | Bukti metodologi, batasan, dan alasan pemilihan tools |

## 5. Alur pengguna utama

### 5.1 Rekomendasi awal (HITL)

1. Pengguna mengetik atau berbicara.
2. Frontend mengirim `text`, `input_modality`, dan `bandwidth` ke `/recommend`.
3. Backend mengekstrak konteks, menghitung skor per skenario, dan
   mengembalikan rekomendasi tanpa mengeksekusi.
4. Pengguna memilih **Setuju** atau **Tetap di mode ini**.
5. `/confirm` menjalankan jawaban pada modalitas yang dipilih dan menulis
   `evaluation_log`.

### 5.2 Eskalasi otomatis (revisi 3)

1. Setiap pesan baru dinilai terhadap jawaban asisten sebelumnya.
2. Qwen memberi label `satisfied`, `neutral`, atau `dissatisfied`.
3. Label `dissatisfied` menambah streak; `satisfied` mereset; `neutral`
   mempertahankan streak.
4. Jika streak mencapai **5**, sistem otomatis naik satu tingkat:
   `text → voice → avatar → text`.
5. Modalitas yang dinegasikan pengguna dilewati. Avatar dilewati saat
   `bandwidth=low`.
6. Frontend menampilkan pemberitahuan dan tombol **Kembali ke mode sebelumnya**.
7. Keputusan dicatat di `evaluation_log` dengan alasan auto-switch.

### 5.3 Perpindahan manual

1. Pengguna menekan tombol mode.
2. `/switch/request` membuat permintaan tertunda.
3. `/switch/confirm` menerapkan atau membatalkan.
4. Preferensi yang diterima menambah bobot historis kecil (+0.12).

## 6. Kebutuhan fungsional

| ID | Kebutuhan | Prioritas | Kriteria penerimaan |
|---|---|---|---|
| FR-01 | Ekstraksi `intent`, `urgency`, `situation`, `bandwidth` | Wajib | Semua field ada di respons; fallback heuristik saat LLM mati |
| FR-02 | Skor modalitas dari aturan berbobot | Wajib | `scores` dan `scenario_scores` konsisten (jumlahnya sama) |
| FR-03 | Skenario/tugas eksplisit | Wajib | `active_scenarios` memuat skenario yang aktif |
| FR-04 | Rekomendasi tanpa eksekusi | Wajib | `/recommend` tidak memanggil dispatch/TTS/avatar |
| FR-05 | Konfirmasi HITL | Wajib | `/confirm` menerima `accept`/`reject`; keputusan tercatat |
| FR-06 | Permintaan modalitas eksplisit | Wajib | Frasa "pindah ke suara/teks/avatar" memicu hard override rekomendasi |
| FR-07 | Negasi modalitas | Wajib | Modalitas yang dinegasikan tidak boleh menang |
| FR-08 | Klasifikasi kepuasan | Wajib | Qwen mengembalikan label + skor + alasan; fallback leksikon |
| FR-09 | Streak ketidakpuasan | Wajib | Bertambah pada `dissatisfied`, reset pada `satisfied` |
| FR-10 | Auto-switch setelah ambang | Wajib | 5 `dissatisfied` berturut-turut → naik satu tingkat |
| FR-11 | Hormati negasi & bandwidth | Wajib | Target auto-switch melewati modalitas terlarang/berat |
| FR-12 | Pemberitahuan & undo | Wajib | Respons memuat `auto_switch`; `/interaction/undo` mengembalikan mode |
| FR-13 | Log keputusan | Wajib | `evaluation_log` memuat from/to, alasan, sinyal interaksi |
| FR-14 | Switch manual | Sebaiknya | `/switch/request` + `/switch/confirm` konsisten |
| FR-15 | Riwayat & preferensi | Sebaiknya | Percakapan dan preferensi tersimpan per `conversation_id` |
| FR-16 | Evaluasi reproducible | Wajib | Runner hanya memakai API publik; hasil JSON + Markdown |

## 7. Kebutuhan non-fungsional

| ID | Kebutuhan | Target prototipe | Catatan |
|---|---|---|---|
| NFR-01 | Latensi rekomendasi | < 20 dtk di mesin lokal | Ekstraksi Qwen ~12 dtk; classifier kepuasan menambah satu panggilan |
| NFR-02 | Auditabilitas | 100% keputusan punya alasan | `reason`, `signals`, `scenario_scores` |
| NFR-03 | Privasi | Kredensial hanya server-side | Proxy same-origin; `.env` tidak dikirim ke browser |
| NFR-04 | Portabilitas DB | SQLite default, Postgres opsional | Adapter menerjemahkan placeholder & schema |
| NFR-05 | Ketahanan | LLM/TTS gagal tidak membuat 500 | Fallback teks dan `voice_error` |
| NFR-06 | Reproduksibilitas uji | Unit test deterministik | `python -m unittest discover -s tests` |
| NFR-07 | Aksesibilitas dasar | Bisa teks, suara, avatar | Voice input butuh Chrome/Edge |
| NFR-08 | Batas biaya | Nol biaya API pada default | Ollama + Edge-TTS lokal/gratis |

## 8. Data dan status

| Data | Lokasi | Retensi | Sensitivitas |
|---|---|---|---|
| Pesan & metadata | `messages` | Selama DB demo | Dapat berisi data pribadi |
| Preferensi | `preferences` | Selama DB demo | Rendah |
| State interaksi | `interaction_state` | Selama DB demo | Streak & label kepuasan |
| Log evaluasi | `evaluation_log` | Selama DB demo | Keputusan & konteks |
| Kredensial | `.env` server | Tidak di-commit | Tinggi |
| Data responden usability | di luar repo | Sesuai SOP | Tinggi |

Data usability asli **belum dikumpulkan**. Data dummy tidak boleh dimasukkan ke
repo, naskah, atau klaim hasil.

## 9. Batasan dan risiko

| Risiko | Dampak | Mitigasi |
|---|---|---|
| Qwen 3B salah menilai kepuasan | Auto-switch tidak perlu | Ambang 5x, negasi dihormati, undo, log alasan |
| Latensi dua panggilan LLM | Pengalaman lambat | Fallback leksikon; evaluasi performa terpisah |
| Auto-switch melanggar ekspektasi HITL | Kritik metodologi | Dinyatakan sebagai eksepsi terbatas, bukan jalur default |
| Label kepuasan bervariasi antar-run | Hasil tidak stabil | Suhu 0, skema JSON, fallback deterministik |
| Avatar mock tidak realistis | Persepsi kualitas | Dinyatakan eksplisit sebagai mock |
| Web Speech API terbatas | Tidak semua browser | Pesan error + input teks manual |
| Data uji in-sample | Akurasi terlihat terlalu tinggi | Batasan ditulis di poster, PPT, dan laporan |

## 10. Metrik evaluasi

| Metrik | Definisi |
|---|---|
| Akurasi rekomendasi | `recommended_modality == expected_modality` pada skenario berlabel |
| Akurasi switch | Deteksi switch sesuai label |
| HITL | Proporsi respons rekomendasi yang meminta konfirmasi |
| Eskalasi | Jumlah turn sampai auto-switch dan target yang dipilih |
| Ketahanan | Proporsi fallback saat LLM/TTS tidak tersedia |
| Latensi | Waktu `/recommend`, `/confirm`, dan total sesi |
| Usability | SUS/task success setelah sesi responden (belum dijalankan) |

## 11. Rencana rilis bertahap

| Tahap | Isi | Status |
|---|---|---|
| 1 | Rule engine + HITL + 18 skenario | selesai |
| 2 | Decision engine berbasis skenario | selesai |
| 3 | Klasifikasi kepuasan Qwen + eskalasi otomatis | selesai (prototipe) |
| 4 | Evaluasi eskalasi formal + usability | belum |
| 5 | Penulisan naskah & finalisasi poster/PPT | menunggu identitas & data |

## 12. Traceability revisi bimbingan

| Revisi | Implementasi | Bukti |
|---|---|---|
| Skenario/bobot + sentiment analysis | `engine._scenario_items`, `interaction.py`, `scenario_scores` | `docs/decision-engine.md`, unit test |
| Level/titik eskalasi (5x) | `interaction.evaluate_interaction`, `next_escalation_modality` | `interaction_state`, API smoke test |
| PRD & arsitektur | dokumen ini + `docs/arsitektur.md` | tabel perbandingan tools |
| Inisiatif sistem | auto-switch + notifikasi + undo | `/interaction/undo`, `evaluation_log` |
| Pertimbangan neural network | dibahas di arsitektur & decision engine | keputusan: Qwen + aturan; neural future work |
