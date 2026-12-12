# DISIAI - Hasil Evaluasi Eskalasi Otomatis

- Waktu: `2026-12-11T04:59:12+00:00`
- Backend: `http://127.0.0.1:8000`
- Mode classifier: `false`
- Database: `sqlite`
- Ambang: 5 respons tidak memuaskan
- Sumber penilaian: heuristic, none

## Ringkasan

| Metrik | Nilai |
| --- | --- |
| Kasus lulus | 3/3 |
| Turn auto-switch | [5, 5] |

## Kasus

| Kasus | Switch diamati | Target | Turn | Lulus |
| --- | --- | --- | --- | --- |
| text_to_voice | ya | voice | 5 | ya |
| satisfied_resets_streak | tidak | - | - | ya |
| negation_skips_voice | ya | avatar | 5 | ya |

## Detail turn

### text_to_voice

Lima respons tidak memuaskan berturut-turut pada mode text harus memicu auto-switch ke voice pada turn kelima, mencatat evaluation_log, dan dapat diurungkan.

| Turn | Label | Streak | Auto-switch | Target | HITL |
| --- | --- | --- | --- | --- | --- |
| 0 | neutral | 0 | - | text | ya |
| 1 | dissatisfied | 1 | - | text | ya |
| 2 | dissatisfied | 2 | - | text | ya |
| 3 | dissatisfied | 3 | - | text | ya |
| 4 | dissatisfied | 4 | - | text | ya |
| 5 | dissatisfied | 0 | text->voice | voice | tidak |

Undo: `Eskalasi otomatis dibatalkan. Mode kembali ke text.` state=`text`

### satisfied_resets_streak

Tiga ketidakpuasan, satu kepuasan, lalu tiga ketidakpuasan tidak boleh memicu switch karena streak direset oleh kepuasan.

| Turn | Label | Streak | Auto-switch | Target | HITL |
| --- | --- | --- | --- | --- | --- |
| 0 | neutral | 0 | - | text | ya |
| 1 | dissatisfied | 1 | - | text | ya |
| 2 | dissatisfied | 2 | - | text | ya |
| 3 | dissatisfied | 3 | - | text | ya |
| 4 | satisfied | 0 | - | text | ya |
| 5 | dissatisfied | 1 | - | text | ya |
| 6 | dissatisfied | 2 | - | text | ya |
| 7 | dissatisfied | 3 | - | text | ya |

### negation_skips_voice

Lima ketidakpuasan yang sekaligus menegasikan suara harus melewati voice dan naik ke avatar pada bandwidth tinggi.

| Turn | Label | Streak | Auto-switch | Target | HITL |
| --- | --- | --- | --- | --- | --- |
| 0 | neutral | 0 | - | text | ya |
| 1 | dissatisfied | 1 | - | text | ya |
| 2 | dissatisfied | 2 | - | text | ya |
| 3 | dissatisfied | 3 | - | text | ya |
| 4 | dissatisfied | 4 | - | text | ya |
| 5 | dissatisfied | 0 | text->avatar | avatar | tidak |

