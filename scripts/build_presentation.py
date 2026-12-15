"""Bangun deck presentasi Proyek Individu DISIAI (16:9, 11 slide).

Jalankan dari root repo:

    python scripts/build_presentation.py

Output: docs/presentation/disiai-proyek-individu.pptx
"""

from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "presentation" / "disiai-proyek-individu.pptx"
ASSETS = ROOT / "docs" / "poster" / "assets"

# ---------------------------------------------------------------- palet
NAVY = RGBColor(0x21, 0x4D, 0x81)
NAVY_DARK = RGBColor(0x14, 0x22, 0x4C)
INK = RGBColor(0x18, 0x1D, 0x49)
BLUE = RGBColor(0x34, 0x77, 0xC6)
ORANGE = RGBColor(0xFF, 0xB4, 0x00)
BG = RGBColor(0xF3, 0xFA, 0xFF)
CARD = RGBColor(0xFF, 0xFF, 0xFF)
SOFT = RGBColor(0xE7, 0xF1, 0xFB)
LINE = RGBColor(0xD6, 0xE4, 0xF0)
MUTED = RGBColor(0x4D, 0x63, 0x78)
LIGHT_TXT = RGBColor(0xD7, 0xE6, 0xF8)
PALE_TXT = RGBColor(0xA9, 0xC0, 0xDE)

FONT = "Segoe UI"
W, H = 13.333, 7.5

prs = Presentation()
prs.slide_width = Inches(W)
prs.slide_height = Inches(H)
prs.core_properties.title = "DISIAI — Proyek Individu"
prs.core_properties.subject = "Chat multimodal adaptif dengan rekomendasi modalitas dan kendali pengguna"
prs.core_properties.author = "[Nama Mahasiswa]"

BLANK = prs.slide_layouts[6]


# ---------------------------------------------------------------- util
def shadow(shape, blur=150000, dist=45000, alpha=11000):
    """Shadow halus ala kartu."""
    spPr = shape._element.spPr
    for old in spPr.findall(qn("a:effectLst")):
        spPr.remove(old)
    xml = (
        '<a:effectLst xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
        f'<a:outerShdw blurRad="{blur}" dist="{dist}" dir="5400000" rotWithShape="0">'
        f'<a:srgbClr val="181D49"><a:alpha val="{alpha}"/></a:srgbClr>'
        "</a:outerShdw></a:effectLst>"
    )
    from lxml import etree

    spPr.append(etree.fromstring(xml))


def rect(slide, x, y, w, h, fill, radius=None, line=None, line_w=1.0,
         shape_type=None, rot=0):
    kind = shape_type or (MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE)
    shp = slide.shapes.add_shape(kind, Inches(x), Inches(y), Inches(w), Inches(h))
    if radius is not None and kind == MSO_SHAPE.ROUNDED_RECTANGLE:
        shp.adjustments[0] = radius
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill
    if line is None:
        shp.line.fill.background()
    else:
        shp.line.color.rgb = line
        shp.line.width = Pt(line_w)
    shp.shadow.inherit = False
    if rot:
        shp.rotation = rot
    return shp


def text(slide, x, y, w, h, s, size=14, bold=False, color=INK, align=PP_ALIGN.LEFT,
         anchor=MSO_ANCHOR.TOP, line=1.05, space=0, spc=None, font=FONT, italic=False):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    lines = s.split("\n")
    for i, ln in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = line
        if space:
            p.space_after = Pt(space)
        r = p.add_run()
        r.text = ln
        f = r.font
        f.name, f.size, f.bold, f.italic = font, Pt(size), bold, italic
        f.color.rgb = color
        if spc is not None:
            r._r.get_or_add_rPr().set("spc", str(int(spc)))
    return tb


def bullets(slide, x, y, w, h, items, size=13, color=MUTED, gap=8, bullet_color="FFB400",
            line=1.18, bold_lead=True):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for i, item in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(gap)
        p.line_spacing = line
        pPr = p._p.get_or_add_pPr()
        pPr.set("marL", str(int(0.24 * 914400)))
        pPr.set("indent", str(int(-0.24 * 914400)))
        buClr = pPr.makeelement(qn("a:buClr"), {})
        srgb = buClr.makeelement(qn("a:srgbClr"), {"val": bullet_color})
        buClr.append(srgb)
        pPr.append(buClr)
        pPr.append(pPr.makeelement(qn("a:buFont"), {"typeface": "Arial"}))
        pPr.append(pPr.makeelement(qn("a:buChar"), {"char": "•"}))
        if isinstance(item, tuple):
            lead, rest = item
            r = p.add_run()
            r.text = lead
            r.font.name, r.font.size, r.font.bold = FONT, Pt(size), bold_lead
            r.font.color.rgb = NAVY
            r2 = p.add_run()
            r2.text = rest
            r2.font.name, r2.font.size = FONT, Pt(size)
            r2.font.color.rgb = color
        else:
            r = p.add_run()
            r.text = item
            r.font.name, r.font.size = FONT, Pt(size)
            r.font.color.rgb = color
    return tb


def bg(slide, color=BG):
    rect(slide, 0, 0, W, H, color, shape_type=MSO_SHAPE.RECTANGLE)


def header(slide, kicker, title, subtitle=None):
    rect(slide, 0.7, 0.46, 0.42, 0.42, ORANGE, radius=0.28)
    text(slide, 1.26, 0.44, 8.0, 0.24, kicker.upper(), size=9.5, bold=True,
         color=BLUE, spc=260)
    text(slide, 0.7, 0.82, 12.0, 0.72, title, size=29, bold=True, color=NAVY, line=1.0)
    if subtitle:
        text(slide, 0.7, 1.47, 11.6, 0.34, subtitle, size=12, color=MUTED, line=1.1)
    text(slide, 12.2, 0.44, 0.5, 0.3, "DISIAI", size=9, bold=True, color=PALE_TXT,
         align=PP_ALIGN.RIGHT, spc=160)


def footer(slide, n):
    rect(slide, 0.7, 6.96, 11.93, 0.012, LINE, shape_type=MSO_SHAPE.RECTANGLE)
    text(slide, 0.7, 7.06, 9.6, 0.24,
         "DISIAI · Proyek Individu · Departemen Teknik Elektro dan Teknologi Informasi (DTETI)",
         size=8, color=MUTED)
    text(slide, 11.9, 7.06, 0.73, 0.24, f"{n:02d}", size=8, bold=True, color=NAVY,
         align=PP_ALIGN.RIGHT)


def notes(slide, s):
    slide.notes_slide.notes_text_frame.text = s


def new_slide(kicker, title, subtitle=None, n=None):
    s = prs.slides.add_slide(BLANK)
    bg(s)
    header(s, kicker, title, subtitle)
    if n:
        footer(s, n)
    return s


def card(slide, x, y, w, h, fill=CARD, line=None, radius=0.06):
    shp = rect(slide, x, y, w, h, fill, radius=radius, line=line)
    shadow(shp)
    return shp


def chip(slide, x, y, w, h, s, fill=SOFT, color=NAVY, size=10, bold=True):
    shp = rect(slide, x, y, w, h, fill, radius=0.5)
    tf = shp.text_frame
    tf.margin_left = tf.margin_right = Inches(0.12)
    tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = s
    r.font.name, r.font.size, r.font.bold = FONT, Pt(size), bold
    r.font.color.rgb = color
    return shp


def picture_card(slide, path, x, y, w, h, caption=None, rot=0):
    c = card(slide, x, y, w, h)
    c.rotation = rot
    pad = 0.11
    pic_w = w - 2 * pad
    pic_h = h - 2 * pad - (0.42 if caption else 0)
    pic = slide.shapes.add_picture(str(path), Inches(x + pad), Inches(y + pad),
                                   Inches(pic_w), Inches(pic_h))
    # Kartu dan gambar punya pusat yang sama, jadi rotasi yang sama tetap sejajar.
    if rot:
        pic.rotation = rot
    if caption:
        text(slide, x + pad, y + h - 0.46, pic_w, 0.3, caption, size=9, color=MUTED)



# ================================================================ 1. COVER
s = prs.slides.add_slide(BLANK)
bg(s)
rect(s, 0, 0, 8.05, H, NAVY_DARK, shape_type=MSO_SHAPE.RECTANGLE)
rect(s, -1.6, 4.6, 6.4, 6.4, RGBColor(0x1C, 0x30, 0x66), shape_type=MSO_SHAPE.OVAL)
rect(s, 0.75, 1.02, 0.95, 0.09, ORANGE, shape_type=MSO_SHAPE.RECTANGLE)

text(s, 0.75, 1.22, 6.6, 0.3, "PROYEK INDIVIDU  -  2026", size=10.5, bold=True,
     color=ORANGE, spc=320)
text(s, 0.75, 1.5, 6.9, 1.1, "DISIAI", size=62, bold=True, color=CARD, line=0.95)
text(s, 0.75, 2.62, 6.6, 1.35,
     "Chat multimodal adaptif yang merekomendasikan teks, suara, atau avatar\n"
     "berdasarkan bandwidth dan kebisingan - keputusan tetap di tangan pengguna.",
     size=15.5, color=LIGHT_TXT, line=1.28)
rect(s, 0.75, 4.15, 2.0, 0.02, RGBColor(0x3C, 0x56, 0x8F), shape_type=MSO_SHAPE.RECTANGLE)

text(s, 0.75, 4.38, 6.2, 0.35, "[Nama Mahasiswa]", size=16, bold=True, color=CARD)
text(s, 0.75, 4.75, 6.2, 0.3, "[NIM]  -  [Program Studi]", size=11.5, color=PALE_TXT)
text(s, 0.75, 5.18, 6.4, 0.3, "Dosen Pembimbing: [Nama Dosen Pembimbing]", size=11,
     color=PALE_TXT)
text(s, 0.75, 5.52, 6.5, 0.6,
     "Departemen Teknik Elektro dan Teknologi Informasi (DTETI)\n"
     "Fakultas Teknik - [Nama Universitas]",
     size=10.5, color=PALE_TXT, line=1.4)

hero = ASSETS / "ui-voice.png"
ph = 4.3
pw = ph * 1.21
picture_card(s, hero, 8.0, 1.05, pw, ph, None, rot=-3)

c = card(s, 8.05, 5.85, 3.35, 0.6, CARD, radius=0.5)
c.rotation = -3
tbf = c.text_frame
tbf.margin_left = Inches(0.2)
tbf.vertical_anchor = MSO_ANCHOR.MIDDLE
p = tbf.paragraphs[0]
p.alignment = PP_ALIGN.LEFT
r = p.add_run()
r.text = "Rekomendasi Voice  -  konfirmasi dulu"
r.font.name, r.font.size, r.font.bold = FONT, Pt(9.5), True
r.font.color.rgb = NAVY
text(s, 8.05, 6.62, 4.6, 0.24,
     "Tangkapan layar prototipe - percakapan sintetis", size=8, color=MUTED)

notes(s, "Perkenalkan diri, sebut judul proyek, dan jelaskan satu kalimat: DISIAI "
         "merekomendasikan cara berinteraksi (teks/suara/avatar) berdasarkan bandwidth "
         "dan kebisingan, tetapi keputusan tetap di tangan pengguna.")

# ================================================================ 2. LATAR BELAKANG
s = new_slide("Latar belakang", "Satu mode chat tidak cocok untuk semua situasi",
              "Kebutuhan berinteraksi berubah mengikuti kondisi jaringan dan lingkungan.", 2)

situations = [
    ("01", "Koneksi lambat / bising", "Bandwidth kecil atau kebisingan tinggi membuat voice/avatar tidak nyaman; teks lebih aman."),
    ("02", "Koneksi sedang, cukup tenang", "Voice praktis saat tangan/mata terbatas dan kebisingan masih <= 65 dB."),
    ("03", "Koneksi cepat, tempat tenang", "Avatar cocok saat bandwidth > 4 Mbps dan kebisingan <= 50 dB untuk interaksi lebih ekspresif."),
]
for i, (num, head, body) in enumerate(situations):
    x = 0.7 + i * 4.07
    card(s, x, 1.95, 3.72, 2.5)
    rect(s, x, 1.95, 3.72, 0.09, BLUE, radius=0.5)
    text(s, x + 0.3, 2.2, 0.6, 0.4, num, size=20, bold=True, color=ORANGE)
    text(s, x + 0.3, 2.68, 3.1, 0.4, head, size=14.5, bold=True, color=NAVY)
    text(s, x + 0.3, 3.12, 3.12, 1.1, body, size=11, color=MUTED, line=1.32)

band = rect(s, 0.7, 4.85, 11.93, 1.75, SOFT, radius=0.05)
rect(s, 0.7, 4.85, 0.12, 1.75, ORANGE, shape_type=MSO_SHAPE.RECTANGLE)
text(s, 1.1, 5.06, 11.2, 0.28, "PELUANG", size=9.5, bold=True, color=ORANGE, spc=260)
text(s, 1.1, 5.38, 11.1, 1.05,
     "Sistem yang membaca bandwidth dan kebisingan lalu menyarankan modalitas yang lebih tepat - "
     "tanpa mengambil alih keputusan pengguna.",
     size=15, color=NAVY, line=1.25)

notes(s, "Tekankan masalah kecocokan modalitas dengan kondisi jaringan dan lingkungan. "
         "Bukan soal chat-nya ada/tidak, tapi modalitas mana yang paling layak saat itu.")

# ================================================================ 3. TUJUAN
s = new_slide("Tujuan", "Tujuan dan ruang lingkup", "Apa yang dikerjakan, dan apa yang sengaja tidak dikerjakan.", 3)

card(s, 0.7, 1.95, 6.55, 4.75)
text(s, 1.0, 2.2, 5.9, 0.35, "TUJUAN", size=10, bold=True, color=ORANGE, spc=240)
goals = [
    ("Membangun prototipe chat multimodal ", "teks, suara, dan avatar yang adaptif terhadap kondisi sensor."),
    ("Menerapkan aturan mutlak bandwidth x kebisingan ", "untuk memberi rekomendasi/inisiatif pindah modalitas dengan persetujuan pengguna (HITL)."),
    ("Menguji konformansi logika ", "dengan skenario penggunaan dan mendokumentasikan performa serta status usability."),
]
yy = 2.62
for i, (lead, rest) in enumerate(goals):
    circle = rect(s, 1.0, yy, 0.46, 0.46, NAVY, shape_type=MSO_SHAPE.OVAL)
    tf = circle.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = str(i + 1)
    r.font.name, r.font.size, r.font.bold = FONT, Pt(13), True
    r.font.color.rgb = CARD
    text(s, 1.68, yy - 0.02, 5.25, 1.1, lead + rest, size=12.5, color=MUTED, line=1.3)
    yy += 1.28

card(s, 7.55, 1.95, 5.08, 2.25)
text(s, 7.85, 2.16, 4.5, 0.3, "TERMASUK", size=9.5, bold=True, color=BLUE, spc=240)
bullets(s, 7.85, 2.48, 4.5, 1.5, [
    "Sensor bandwidth (Mbps) dan kebisingan (dB)",
    "Rekomendasi modalitas + konfirmasi pengguna",
    "Logika deterministik + bukti uji skenario",
], size=11, gap=7)

card(s, 7.55, 4.42, 5.08, 2.28)
text(s, 7.85, 4.63, 4.5, 0.3, "TIDAK TERMASUK", size=9.5, bold=True, color=ORANGE, spc=240)
bullets(s, 7.85, 4.95, 4.5, 1.5, [
    "RAG / fine-tuning model",
    "Avatar real-time / video call",
    "Usability testing responden (belum dijalankan)",
], size=11, gap=7, bullet_color="FF9A00")

notes(s, "Sebut batas ruang lingkup: fokus pada sensor bandwidth+kebisingan, rule engine deterministik, "
         "dan HITL. Qwen hanya untuk menjawab, bukan menilai kepuasan/konteks.")

# ================================================================ 4. SOLUSI
s = new_slide("Solusi", "Tiga modalitas, satu aturan keputusan",
              "Sensor dibaca, modalitas direkomendasikan, pengguna tetap memutuskan.", 4)

mods = [
    ("TEKS", "Aman saat bandwidth <= 2 Mbps atau kebisingan > 65 dB.", BLUE),
    ("SUARA", "Dipakai saat bandwidth > 2 Mbps dan kebisingan <= 65 dB (di luar syarat Avatar).", NAVY),
    ("AVATAR", "Dipakai saat bandwidth > 4 Mbps dan kebisingan <= 50 dB.", ORANGE),
]
for i, (name, desc, col) in enumerate(mods):
    x = 0.7 + i * 4.07
    card(s, x, 1.95, 3.72, 2.0)
    rect(s, x, 1.95, 0.1, 2.0, col, radius=0.5)
    text(s, x + 0.32, 2.22, 1.6, 0.5, name, size=22, bold=True, color=col, spc=80)
    text(s, x + 0.32, 2.85, 3.05, 0.95, desc, size=11.5, color=MUTED, line=1.3)

text(s, 0.7, 4.3, 6.0, 0.28, "ALUR KEPUTUSAN", size=9.5, bold=True,
     color=ORANGE, spc=240)

steps = [
    ("Baca sensor", "bandwidth (Mbps) + kebisingan (dB)", SOFT, NAVY),
    ("Rekomendasi / inisiatif", "aturan mutlak + alasan", CARD, NAVY),
    ("Konfirmasi + eksekusi", "terima/tolak, lalu jawaban AI", SOFT, NAVY),
]
xs = [0.7, 4.86, 9.02]
for i, (head, sub, fill, col) in enumerate(steps):
    b = rect(s, xs[i], 4.62, 3.3, 1.05, fill, radius=0.12, line=LINE, line_w=1)
    if i == 1:
        shadow(b)
    text(s, xs[i] + 0.22, 4.78, 2.9, 0.3, head, size=12, bold=True, color=col)
    text(s, xs[i] + 0.22, 5.1, 2.9, 0.35, sub, size=9.5, color=MUTED)
for xa in (4.12, 8.28):
    rect(s, xa, 4.95, 0.6, 0.4, ORANGE, shape_type=MSO_SHAPE.RIGHT_ARROW)

text(s, 0.7, 5.95, 11.9, 0.55,
     "Saat chat dimulai / 'Bantu pilih mode', sistem mengecek sensor dan memberi rekomendasi. "
     "Perpindahan modalitas tetap menunggu konfirmasi pengguna (HITL).",
     size=11.5, color=MUTED, line=1.25)

notes(s, "Tunjukkan pemetaan sederhana: sensor -> aturan mutlak -> rekomendasi. "
         "Tekankan HITL: sistem boleh mengusulkan/inisiatif, tapi eksekusi setelah konfirmasi.")

# ================================================================ 5. ARSITEKTUR
s = new_slide("Arsitektur", "Arsitektur dan tech stack",
              "Frontend membaca sensor; backend menerapkan aturan mutlak dan menghasilkan jawaban.", 5)

layers = [
    ("Frontend", "Next.js - Web Audio API (dB) + Browser Network Information API (downlink)", BLUE),
    ("API layer", "FastAPI - /recommend - /confirm - /api/disiai/* proxy", NAVY),
    ("Decision engine", "extractor.py (normalisasi sensor) - engine.py (aturan mutlak bandwidth x noise)", NAVY),
    ("Data & AI", "SQLite/Postgres - Qwen 2.5 3B (jawaban) - Edge-TTS / avatar mock", BLUE),
]
y = 1.95
for name, sub, col in layers:
    b = rect(s, 0.7, y, 6.05, 0.82, col, radius=0.1)
    text(s, 0.95, y + 0.13, 5.6, 0.28, name, size=12.5, bold=True, color=CARD)
    text(s, 0.95, y + 0.43, 5.6, 0.26, sub, size=9.5, color=RGBColor(0xD9, 0xE7, 0xF8))
    y += 1.1
for ya in (2.77, 3.87, 4.97):
    rect(s, 3.55, ya, 0.36, 0.28, ORANGE, shape_type=MSO_SHAPE.DOWN_ARROW)

card(s, 7.15, 1.95, 5.48, 4.72)
text(s, 7.45, 2.14, 4.8, 0.3, "TECH STACK", size=9.5, bold=True, color=ORANGE, spc=240)
stack = [
    ("Frontend", "Next.js, React, TypeScript, Tailwind"),
    ("Backend", "FastAPI, Uvicorn, Pydantic"),
    ("Sensor BW", "navigator.connection.downlink / speedtest-cli"),
    ("Sensor noise", "Web Audio API (getUserMedia + AnalyserNode)"),
    ("LLM", "Qwen 2.5 3B via Ollama (jawaban saja)"),
    ("Output", "Edge-TTS, avatar mock, SQLite/Postgres log"),
]
yy = 2.52
for i, (k, v) in enumerate(stack):
    text(s, 7.45, yy, 1.35, 0.26, k, size=10, bold=True, color=NAVY)
    text(s, 8.8, yy, 3.6, 0.26, v, size=10, color=MUTED)
    if i < len(stack) - 1:
        rect(s, 7.45, yy + 0.4, 4.95, 0.008, LINE, shape_type=MSO_SHAPE.RECTANGLE)
    yy += 0.66

text(s, 0.7, 6.42, 11.9, 0.3,
     "Qwen dipakai untuk menghasilkan jawaban AI; penentu modalitas adalah rule engine bandwidth x kebisingan.",
     size=10, color=MUTED, italic=True)

notes(s, "Tekankan pemisahan tanggung jawab: sensor -> rule engine -> rekomendasi; Qwen hanya generasi jawaban.")

# ================================================================ 6. USER FLOW
s = new_slide("Alur pengguna", "Alur pengguna: dari sensor ke modalitas",
              "Saat masuk/chat pertama, sistem mengecek kondisi lalu memberi rekomendasi.", 6)

flow = [
    ("Masuk / mulai chat", "Frontend minta izin mic (untuk sampling dB)"),
    ("Baca sensor", "downlink Mbps + kebisingan dB"),
    ("POST /recommend", "Engine normalisasi + aturan mutlak"),
    ("Kartu rekomendasi", "Tampil saat 'Bantu pilih mode' / inisiatif"),
    ("Terima / Tolak", "Pengguna memutuskan (HITL)"),
    ("POST /confirm", "Jawaban AI + media sesuai modalitas"),
    ("Log tersimpan", "Konteks sensor, rekomendasi, keputusan"),
]
yy = 1.98
for i, (head, sub) in enumerate(flow):
    circ = rect(s, 0.85, yy + 0.04, 0.36, 0.36, NAVY if i not in (3, 4) else ORANGE,
                shape_type=MSO_SHAPE.OVAL)
    tf = circ.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = str(i + 1)
    r.font.name, r.font.size, r.font.bold = FONT, Pt(10), True
    r.font.color.rgb = CARD
    text(s, 1.42, yy, 5.1, 0.28, head, size=12, bold=True, color=NAVY)
    text(s, 1.42, yy + 0.28, 5.2, 0.24, sub, size=9.5, color=MUTED)
    yy += 0.62

card(s, 7.0, 1.95, 5.62, 2.9)
text(s, 7.3, 2.16, 5.0, 0.3, "CATATAN PENTING", size=9.5, bold=True, color=ORANGE, spc=240)
text(s, 7.3, 2.5, 5.0, 2.1,
     "Parameter keputusan hanya bandwidth dan kebisingan. "
     "Sistem dapat memberi inisiatif saat kondisi berubah, tetapi tetap menunggu konfirmasi pengguna.\n\n"
     "Qwen 2.5 (Ollama) dipakai untuk menghasilkan jawaban, bukan menilai kepuasan respons.",
     size=10.5, color=MUTED, line=1.35)

text(s, 7.0, 5.15, 5.6, 0.24, "CONTOH", size=9.5, bold=True, color=BLUE, spc=240)
chip(s, 7.0, 5.45, 5.6, 0.5, "BW 3 Mbps, noise 58 dB -> rekomendasi Voice", fill=SOFT, size=10.5)
text(s, 7.0, 6.08, 5.6, 0.5,
     "-> kombinasi valid (di luar Text/Avatar mutlak) -> pengguna menerima",
     size=9.5, color=NAVY, bold=True)

notes(s, "Jelaskan alur sensor ke rekomendasi. Sebut bahwa 'Bantu pilih mode' tetap ada; sensor dipakai saat masuk/mulai chat.")

# ================================================================ 7. DECISION ENGINE
s = new_slide("Decision engine", "Aturan mutlak bandwidth x kebisingan",
              "Deterministik: input sensor sama menghasilkan rekomendasi yang sama.", 7)

card(s, 0.7, 1.95, 6.75, 4.8)
text(s, 1.0, 2.14, 6.0, 0.3, "ATURAN BATAS MUTLAK", size=9.5, bold=True, color=ORANGE, spc=240)
rows = [
    ("TEKS", "Bandwidth <= 2,0 Mbps ATAU kebisingan > 65,0 dB", BLUE),
    ("AVATAR", "Bandwidth > 4,0 Mbps DAN kebisingan <= 50,0 dB", ORANGE),
    ("SUARA", "Bandwidth > 2,0 Mbps DAN kebisingan <= 65,0 dB (di luar syarat Avatar)", NAVY),
]
yy = 2.55
for name, desc, col in rows:
    rect(s, 1.0, yy + 0.06, 0.08, 0.78, col, radius=0.5)
    text(s, 1.22, yy, 1.4, 0.3, name, size=12, bold=True, color=col)
    text(s, 1.22, yy + 0.32, 5.9, 0.55, desc, size=10.5, color=MUTED, line=1.2)
    yy += 0.98

text(s, 1.0, 5.45, 6.0, 0.3, "KATEGORI SENSOR", size=9.5, bold=True, color=BLUE, spc=240)
text(s, 1.0, 5.8, 6.2, 0.9,
     "Bandwidth: lambat <=2,0; sedang >2,0-4,0; cepat >4,0 Mbps\n"
     "Kebisingan: tenang <=50,0; sedang >50,0-65,0; bising >65,0 dB",
     size=10.5, color=MUTED, line=1.3)

card(s, 7.7, 1.95, 4.93, 4.8)
text(s, 7.98, 2.14, 4.4, 0.3, "CONTOH KEPUTUSAN", size=9.5, bold=True, color=ORANGE, spc=240)
text(s, 7.98, 2.48, 4.4, 0.75,
     "Koneksi sedang, tempat sedang\n(3 Mbps, 58 dB)", size=12.5, bold=True, color=INK, line=1.2)
chip(s, 7.98, 3.35, 1.65, 0.4, "BW sedang", fill=SOFT, size=9)
chip(s, 9.76, 3.35, 1.65, 0.4, "noise sedang", fill=SOFT, size=9)
text(s, 7.98, 3.95, 4.3, 0.26, "Bukan Text mutlak, bukan Avatar mutlak", size=9.5, color=MUTED)
rect(s, 7.98, 4.3, 4.3, 0.72, SOFT, radius=0.1)
text(s, 8.16, 4.42, 2.4, 0.3, "Rekomendasi: Voice", size=11, bold=True, color=NAVY)
text(s, 8.16, 4.72, 3.9, 0.24, "rule: voice_balanced (confidence 1.0)", size=9, color=MUTED)
text(s, 7.98, 5.25, 4.3, 0.26, "Pengguna menekan Terima", size=10, color=MUTED)
rect(s, 7.98, 5.58, 4.3, 0.55, NAVY, radius=0.14)
text(s, 8.16, 5.7, 3.9, 0.28, "-> mode voice + jawaban AI", size=10, bold=True, color=CARD)

notes(s, "Jelaskan tabel aturan mutlak. Tekankan deterministik: bukan skor probabilistik, tapi aturan batas.")

# ================================================================ 8. UI
s = new_slide("Antarmuka", "Tampilan antarmuka",
              "Kartu rekomendasi menampilkan alasan sensor, target modalitas, dan tombol konfirmasi.", 8)

shots = [
    ("ui-voice.png", "Rekomendasi suara", "Contoh saat sistem menyarankan Voice."),
    ("ui-avatar.png", "Rekomendasi avatar", "Contoh saat kondisi cocok untuk Avatar."),
    ("ui-text.png", "Mode teks", "Contoh mode aman saat kondisi tidak mendukung voice/avatar."),
]
for i, (fn, cap, desc) in enumerate(shots):
    x = 0.7 + i * 4.07
    card(s, x, 1.95, 3.72, 3.9)
    s.shapes.add_picture(str(ASSETS / fn), Inches(x + 0.12), Inches(2.07),
                             Inches(3.48), Inches(2.86))
    text(s, x + 0.24, 5.02, 3.3, 0.28, cap, size=11, bold=True, color=NAVY)
    text(s, x + 0.24, 5.32, 3.28, 0.45, desc, size=9, color=MUTED, line=1.2)

text(s, 0.7, 6.1, 11.9, 0.5,
     "Tangkapan layar prototipe. Percakapan pada demo adalah data sintetis, bukan data responden.",
     size=10, color=MUTED, italic=True)

notes(s, "Tunjukkan bahwa UI menampilkan rekomendasi dan menunggu persetujuan. Jelaskan contoh sensor jika ada.")

# ================================================================ 9. HASIL
s = new_slide("Evaluasi", "Hasil pengujian (versi sensor bandwidth x kebisingan)",
              "Uji konformansi rule engine: 15 Des 2026 (skenario) + benchmark 13 Des 2026.", 9)

stats = [
    ("9/9", "Skenario penggunaan", "sesuai aturan mutlak"),
    ("27/27", "Deteksi switching", "3 mode aktif x 9 skenario"),
    ("9,89 us", "Latensi engine rata-rata", "median 9,40 us, P95 13,00 us"),
]
for i, (big, label, sub) in enumerate(stats):
    x = 0.7 + i * 4.07
    card(s, x, 1.95, 3.72, 1.5)
    text(s, x + 0.28, 2.1, 3.2, 0.6, big, size=30, bold=True, color=NAVY)
    text(s, x + 0.28, 2.76, 3.2, 0.28, label, size=10.5, bold=True, color=INK)
    text(s, x + 0.28, 3.04, 3.2, 0.24, sub, size=8.5, color=MUTED)

text(s, 0.7, 3.75, 6.2, 0.28, "RINGKASAN BUKTI", size=9.5, bold=True,
     color=ORANGE, spc=240)
card(s, 0.7, 4.1, 7.2, 2.25)
bullets(s, 1.0, 4.35, 6.6, 1.9, [
    ("22/22 ", "konformansi matriks+batas+sensor parsial (benchmark engine-only)."),
    ("66/66 ", "deteksi switch pada 22 kasus x 3 mode aktif."),
    ("100% ", "sesuai aturan yang didefinisikan (bukan akurasi empiris pengguna/sensor fisik)."),
], size=10.5, gap=8)

card(s, 8.15, 3.75, 4.48, 2.6)
text(s, 8.4, 3.95, 3.9, 0.28, "CARA MEMBACA", size=9.5, bold=True, color=BLUE, spc=240)
bullets(s, 8.4, 4.28, 3.95, 2.0, [
    "Ini konformansi logika terhadap aturan, bukan uji sensor fisik.",
    "Latensi adalah komputasi engine saja, bukan end-to-end.",
    "Usability testing responden belum dijalankan (n=0).",
], size=9.5, gap=6)

notes(s, "Sampaikan jujur: angka 100% adalah konformansi aturan deterministik. "
         "Latensi mikrodetik hanya fungsi engine, belum termasuk sensor/HTTP/LLM/TTS/UI.")

# ================================================================ 10. BATASAN
s = new_slide("Batasan", "Batasan dan rencana pengembangan",
              "Apa yang sudah dibuktikan, dan apa yang belum.", 10)

card(s, 0.7, 1.95, 5.85, 4.7)
text(s, 1.0, 2.16, 5.2, 0.3, "BATASAN SAAT INI", size=9.5, bold=True, color=ORANGE, spc=240)
bullets(s, 1.0, 2.52, 5.25, 3.9, [
    ("Akurasi = konformansi aturan. ", "Belum membuktikan akurasi sensor fisik (dB SPL terkalibrasi/speedtest nyata)."),
    ("Latensi belum end-to-end. ", "Belum termasuk sampling mic, network test, HTTP, DB, Qwen, TTS, UI."),
    ("Usability belum dijalankan. ", "Belum ada SUS, task success, waktu tugas, atau preferensi responden."),
    ("Avatar masih mock. ", "Belum real-time/lip-sync penuh."),
], size=11, gap=10)

card(s, 6.78, 1.95, 5.85, 4.7)
text(s, 7.08, 2.16, 5.2, 0.3, "RENCANA LANJUT", size=9.5, bold=True, color=BLUE, spc=240)
bullets(s, 7.08, 2.52, 5.25, 3.9, [
    ("Uji end-to-end sensor ", "(browser downlink + mic dB + speedtest backend) dengan bukti screenshot/log."),
    ("Jalankan usability testing ", "dengan responden nyata dan analisis SUS/task metrics."),
    ("Uji latensi end-to-end ", "dari input sensor sampai jawaban tampil/terdengar."),
], size=11, gap=12, bullet_color="3477C6")

text(s, 0.7, 6.05, 11.9, 0.5,
     "Batasan disebut terbuka agar klaim tidak melebihi bukti yang tersedia.",
     size=10, color=MUTED, italic=True)

notes(s, "Jangan menutupi batasan. Bedakan konformansi logika, pengukuran sensor fisik, latensi end-to-end, dan usability.")

# ================================================================ 11. KESIMPULAN
s = new_slide("Kesimpulan", "Kesimpulan", "Tiga hal yang bisa dibawa pulang dari proyek ini.", 11)

points = [
    ("Aturan sensor berjalan. ", "Engine bandwidth x kebisingan merekomendasikan Text/Voice/Avatar sesuai 9/9 skenario uji."),
    ("Kendali tetap pada pengguna. ", "Rekomendasi/inisiatif muncul, tetapi perpindahan modalitas menunggu konfirmasi (HITL)."),
    ("Bukti dan batasan terdokumentasi. ", "Ada bukti konformansi + latensi engine; usability dan end-to-end sensor masih tahap berikutnya."),
]
yy = 2.0
for i, (lead, rest) in enumerate(points):
    card(s, 0.7, yy, 7.3, 1.35)
    text(s, 0.95, yy + 0.2, 0.7, 0.5, f"0{i + 1}", size=18, bold=True, color=ORANGE)
    text(s, 1.62, yy + 0.22, 6.1, 0.95, lead + rest, size=11.5, color=MUTED, line=1.3)
    yy += 1.55

panel = rect(s, 8.35, 1.95, 4.28, 4.55, NAVY_DARK, radius=0.05)
text(s, 8.65, 2.25, 3.7, 0.3, "TERIMA KASIH", size=10, bold=True, color=ORANGE, spc=300)
text(s, 8.65, 2.65, 3.7, 0.5, "DISIAI", size=30, bold=True, color=CARD)
text(s, 8.65, 3.25, 3.7, 0.3, "Proyek Individu - 2026", size=10, color=PALE_TXT)
rect(s, 8.65, 3.7, 1.6, 0.02, RGBColor(0x3C, 0x56, 0x8F), shape_type=MSO_SHAPE.RECTANGLE)
text(s, 8.65, 3.92, 3.7, 0.3, "[Nama Mahasiswa] - [NIM]", size=11, bold=True, color=CARD)
text(s, 8.65, 4.26, 3.7, 0.28, "[Program Studi]", size=9.5, color=PALE_TXT)
text(s, 8.65, 4.56, 3.7, 0.28, "Dosen Pembimbing: [Nama Dosen]", size=9, color=PALE_TXT)
text(s, 8.65, 4.86, 3.7, 0.6,
     "Departemen Teknik Elektro dan\nTeknologi Informasi (DTETI)",
     size=9, color=PALE_TXT, line=1.3)

notes(s, "Tutup dengan tiga poin: aturan sensor berjalan, HITL tetap, bukti ada tapi batasan jelas. "
         "Siapkan jawaban soal perbedaan konformansi aturan vs akurasi sensor fisik/usability.")

# ---------------------------------------------------------------- simpan
OUT.parent.mkdir(parents=True, exist_ok=True)
prs.save(OUT)
print(f"OK: {OUT} ({OUT.stat().st_size / 1024:.0f} KB, {len(prs.slides)} slides)")
