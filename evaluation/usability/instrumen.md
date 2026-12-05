# Instrumen Usability Testing DISIAI

Dokumen ini berisi semua instrumen yang dibacakan/diberikan ke responden.
Protokol pelaksanaan ada di `README.md`.

---

## 1. Lembar persetujuan (consent)

**Judul penelitian:** Evaluasi Usability Prototipe DISIAI (Adaptive Modality
Switching)

**Peneliti:** ______________________________

**Tujuan:** Penelitian ini menguji apakah prototipe DISIAI mudah digunakan saat
memilih dan berpindah modalitas percakapan (teks, suara, avatar).

**Apa yang akan Anda lakukan:**

- Mencoba dua kondisi penggunaan: memilih modalitas sendiri dan memakai
  rekomendasi sistem.
- Mengerjakan 3 tugas singkat pada setiap kondisi.
- Mengisi kuesioner singkat dan menjawab beberapa pertanyaan wawancara.
- Total waktu sekitar 30–40 menit.

**Risiko:** Tidak ada risiko fisik. Anda mungkin merasa lelah atau kurang
nyaman dengan topik percakapan. Anda boleh berhenti kapan saja tanpa
konsekuensi.

**Kerahasiaan:** Data dicatat dengan ID anonim (`P01`, `P02`, dst.). Nama asli
tidak disimpan dalam dataset. Rekaman audio/video hanya dibuat jika Anda
memberi izin terpisah di bawah.

**Kesukarelaan:** Partisipasi bersifat sukarela. Anda dapat menolak menjawab
pertanyaan atau menghentikan sesi tanpa penalti.

**Izin rekaman (opsional):**

- [ ] Saya mengizinkan rekaman audio sesi.
- [ ] Saya mengizinkan rekaman layar sesi.
- [ ] Saya tidak mengizinkan rekaman apa pun.

**Pernyataan persetujuan:**

Saya telah membaca dan memahami informasi di atas. Saya setuju berpartisipasi
dalam penelitian ini.

Nama: ______________________________

Tanda tangan: ______________________________  Tanggal: ____________

---

## 2. Skrip briefing

> Terima kasih sudah meluangkan waktu. Saya sedang menguji sebuah prototipe
> yang membantu memilih mode percakapan: teks, suara, atau avatar video.
>
> Yang saya uji adalah **sistemnya**, bukan kemampuan Anda. Tidak ada jawaban
> benar atau salah, dan tidak ada penilaian terhadap Anda.
>
> Anda akan mencoba dua kondisi. Di kondisi pertama, Anda memilih sendiri mode
> yang ingin dipakai. Di kondisi kedua, sistem akan menyarankan mode dan Anda
> bisa menerima atau menolaknya.
>
> Saya akan mengukur waktu dan mencatat apakah tugas selesai, tetapi Anda
> tidak perlu terburu-buru. Silakan berpikir keras (think aloud) jika nyaman:
> ceritakan apa yang Anda lihat dan rasakan.
>
> Anda boleh berhenti kapan saja. Ada pertanyaan sebelum mulai?

**Poin yang wajib disebut:**

- Tidak ada jawaban benar/salah.
- Data dianonimkan.
- Boleh berhenti kapan saja.
- Sesi direkam hanya jika sudah setuju.

---

## 3. Latihan (tidak dinilai)

Tugas percobaan: "Tanyakan ke sistem: apa itu cuaca hari ini?" (mode bebas).
Tujuan: memastikan mikrofon, speaker, dan browser bekerja. Catat kendala
teknis, bukan hasil tugas.

---

## 4. Set tugas

Setiap kondisi memakai set tugas berbeda agar efek belajar berkurang.
Set A dan Set B tingkat kesulitannya disetarakan.

Pembagian set mengikuti urutan kondisi:

- Urutan `AB` (manual → adaptif): manual memakai **Set A**, adaptif memakai
  **Set B**.
- Urutan `BA` (adaptif → manual): adaptif memakai **Set A**, manual memakai
  **Set B**.

Dengan pembagian ini, setiap set muncul sama sering pada kedua kondisi setelah
jumlah responden seimbang.

### Set A

| ID | Mode harapan | Tugas yang dibacakan | Kriteria sukses |
|---|---|---|---|
| A1 | text | "Jelaskan perbedaan HTTP dan HTTPS dalam tiga poin." | Jawaban tampil sebagai teks dan memuat tiga poin berbeda. |
| A2 | voice | "Kamu sedang memasak dan tangan penuh. Tanyakan berapa lama merebus telur, lalu dengarkan jawabannya." | Jawaban terdengar sebagai audio dan responden dapat menyebutkan isinya tanpa membaca. |
| A3 | avatar | "Lakukan simulasi singkat wawancara kerja. Minta sistem bertanya sebagai pewawancara, lalu jawab satu pertanyaan." | Video/audio avatar tampil dan responden menjawab satu pertanyaan. |

### Set B

| ID | Mode harapan | Tugas yang dibacakan | Kriteria sukses |
|---|---|---|---|
| B1 | text | "Ada error `KeyError` pada kode Python. Minta penjelasan penyebab dan cara memperbaikinya." | Jawaban tampil sebagai teks dan menyebut penyebab serta perbaikan. |
| B2 | voice | "Kamu sedang menyetir. Minta ringkasan singkat tentang tips menghemat baterai HP, lalu dengarkan." | Jawaban terdengar sebagai audio dan responden dapat menyebutkan satu tips. |
| B3 | avatar | "Minta sesi refleksi singkat tentang rencana karier. Sistem berperan sebagai lawan bicara." | Video/audio avatar tampil dan responden menyelesaikan satu putaran percakapan. |

Catatan untuk peneliti:

- Pada kondisi **manual**, responden memilih mode sendiri. Jika responden
  memilih mode di luar `expected_mode`, tugas tetap dinilai gagal untuk metrik
  task success, tetapi catat alasannya di `notes`.
- Pada kondisi **adaptif**, responden mengirim pesan seperti biasa. Jika system
  merekomendasikan mode lain, responden memilih `accept` atau `reject`.
- Jangan membantu responden memilih mode. Boleh mengulang bacaan tugas.

---

## 5. Kuesioner SUS (Bahasa Indonesia)

Skala 1–5: **1 = sangat tidak setuju**, **2 = tidak setuju**, **3 = netral**,
**4 = setuju**, **5 = sangat setuju**.

| No | Pernyataan | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|
| 1 | Saya ingin sering menggunakan sistem ini. | | | | | |
| 2 | Saya merasa sistem ini terlalu rumit. | | | | | |
| 3 | Saya merasa sistem ini mudah digunakan. | | | | | |
| 4 | Saya membutuhkan bantuan teknis untuk dapat menggunakan sistem ini. | | | | | |
| 5 | Saya merasa berbagai fungsi dalam sistem ini berjalan dengan baik. | | | | | |
| 6 | Saya merasa terlalu banyak ketidakkonsistenan dalam sistem ini. | | | | | |
| 7 | Saya membayangkan kebanyakan orang akan cepat belajar menggunakan sistem ini. | | | | | |
| 8 | Saya merasa sistem ini sangat membingungkan. | | | | | |
| 9 | Saya merasa percaya diri saat menggunakan sistem ini. | | | | | |
| 10 | Saya perlu belajar banyak hal sebelum bisa menggunakan sistem ini. | | | | | |

Isi satu kuesioner untuk **setiap kondisi** (manual dan adaptif).

Pertanyaan tambahan (diisi setelah kedua kondisi):

1. Kondisi mana yang lebih Anda sukai? (manual / adaptif / netral)
2. Mengapa?
3. Apakah rekomendasi perpindahan mode terasa jelas? Apa yang membingungkan?

---

## 6. Lembar observasi per tugas

Diisi peneliti, bukan responden. Satu baris per tugas.

| Field | Keterangan |
|---|---|
| `participant_id` | `P01`, `P02`, … |
| `order` | `AB` (manual lalu adaptif) atau `BA` |
| `condition` | `manual` atau `adaptive` |
| `task_id` | `A1`, `A2`, `A3`, `B1`, `B2`, `B3` |
| `expected_mode` | `text`, `voice`, `avatar` |
| `mode_used` | Mode yang benar-benar dipakai |
| `success` | `1` berhasil, `0` gagal |
| `time_sec` | Detik, dari kirim pesan sampai jawaban selesai |
| `switch_detected` | `0`/`1`; kosongkan untuk kondisi manual |
| `decision` | `accept`/`reject`; kosongkan untuk kondisi manual |
| `notes` | Kendala teknis, salah paham, bantuan yang diberikan |

Contoh format baris (bukan data nyata):

```text
P01,AB,manual,A1,text,text,1,42,,,-
P01,AB,adaptive,A1,text,text,1,31,0,accept,-
```

---

## 7. Panduan wawancara singkat

Ajukan setelah kedua kondisi selesai. Rekam hanya jika diizinkan.

1. Ceritakan pengalaman Anda saat memilih mode sendiri.
2. Bagaimana perasaan Anda saat sistem menyarankan perpindahan mode?
3. Apakah alasan rekomendasi mudah dipahami? Bagian mana yang tidak jelas?
4. Apakah ada saat Anda ingin menolak rekomendasi? Mengapa?
5. Jika sistem ini dipakai sehari-hari, apa yang paling perlu diperbaiki?

Catat jawaban sebagai poin-poin, bukan transkrip penuh, kecuali ada izin
rekaman.

---

## 8. Urutan kondisi (acak seimbang)

| Responden | Urutan |
|---|---|
| P01 | AB (manual → adaptif) |
| P02 | BA (adaptif → manual) |
| P03 | AB |
| P04 | BA |
| P05 | AB |
| P06 | BA |
| P07 | AB |
| P08 | BA |

Jika jumlah responden ganjil, selisih satu sesi tidak masalah; laporkan
komposisinya.
