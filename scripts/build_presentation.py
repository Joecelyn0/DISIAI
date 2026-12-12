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

text(s, 0.75, 1.22, 6.6, 0.3, "PROYEK INDIVIDU  ·  2026", size=10.5, bold=True,
     color=ORANGE, spc=320)
text(s, 0.75, 1.5, 6.9, 1.1, "DISIAI", size=62, bold=True, color=CARD, line=0.95)
text(s, 0.75, 2.62, 6.6, 1.35,
     "Chat multimodal adaptif yang merekomendasikan teks, suara, atau avatar\n"
     "sesuai konteks — dengan keputusan tetap di tangan pengguna.",
     size=15.5, color=LIGHT_TXT, line=1.28)
rect(s, 0.75, 4.15, 2.0, 0.02, RGBColor(0x3C, 0x56, 0x8F), shape_type=MSO_SHAPE.RECTANGLE)

text(s, 0.75, 4.38, 6.2, 0.35, "[Nama Mahasiswa]", size=16, bold=True, color=CARD)
text(s, 0.75, 4.75, 6.2, 0.3, "[NIM]  ·  [Program Studi]", size=11.5, color=PALE_TXT)
text(s, 0.75, 5.18, 6.4, 0.3, "Dosen Pembimbing: [Nama Dosen Pembimbing]", size=11,
     color=PALE_TXT)
text(s, 0.75, 5.52, 6.5, 0.6,
     "Departemen Teknik Elektro dan Teknologi Informasi (DTETI)\n"
     "Fakultas Teknik · [Nama Universitas]",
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
r = p.add_run()
r.text = "Rekomendasi Voice  ·  konfirmasi dulu"
r.font.name, r.font.size, r.font.bold = FONT, Pt(9.5), True
r.font.color.rgb = NAVY
text(s, 8.05, 6.62, 4.6, 0.24,
     "Tangkapan layar prototipe · percakapan sintetis", size=8, color=MUTED)

notes(s, "Perkenalkan diri, sebut judul proyek, dan jelaskan satu kalimat: DISIAI "
         "membantu pengguna memilih cara berinteraksi yang paling sesuai dengan situasi, "
         "tetapi keputusan tetap di tangan pengguna.")

# ================================================================ 2. LATAR BELAKANG
s = new_slide("Latar belakang", "Satu mode chat tidak cocok untuk semua situasi",
              "Kebutuhan berinteraksi berubah mengikuti konteks pengguna.", 2)

situations = [
    ("01", "Saat menyetir", "Membaca teks panjang menyita mata dan tangan. Jawaban perlu didengar, bukan dibaca."),
    ("02", "Di ruang publik", "Mendengarkan suara keras mengganggu orang lain. Teks lebih sopan dan diskret."),
    ("03", "Saat butuh kehadiran", "Latihan wawancara atau konsultasi terasa lebih hidup dengan lawan bicara visual."),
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
     "Sistem yang membaca konteks pesan dan menyarankan cara interaksi yang lebih tepat — "
     "tanpa mengambil alih keputusan pengguna.",
     size=15, color=NAVY, line=1.25)

notes(s, "Tekankan bahwa masalahnya bukan teknologi chat-nya, tetapi kecocokan antara "
         "situasi dan cara berinteraksi. Beri satu contoh nyata agar mudah dipahami.")

# ================================================================ 3. TUJUAN
s = new_slide("Tujuan", "Tujuan dan ruang lingkup", "Apa yang dikerjakan, dan apa yang sengaja tidak dikerjakan.", 3)

card(s, 0.7, 1.95, 6.55, 4.75)
text(s, 1.0, 2.2, 5.9, 0.35, "TUJUAN", size=10, bold=True, color=ORANGE, spc=240)
goals = [
    ("Membangun prototipe chat multimodal ", "teks, suara, dan avatar yang adaptif terhadap konteks."),
    ("Menempatkan keputusan pindah modalitas pada pengguna ", "lewat terima / tolak (HITL), dengan eskalasi otomatis berbatas dan undo."),
    ("Mengukur ", "akurasi rekomendasi, latensi, dan kelengkapan log keputusan."),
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
    "Rekomendasi modalitas berbasis konteks",
    "Persetujuan pengguna pada jalur normal",
    "Eskalasi otomatis setelah 5 respons tidak memuaskan",
], size=11, gap=7)

card(s, 7.55, 4.42, 5.08, 2.28)
text(s, 7.85, 4.63, 4.5, 0.3, "TIDAK TERMASUK", size=9.5, bold=True, color=ORANGE, spc=240)
bullets(s, 7.85, 4.95, 4.5, 1.5, [
    "Perpindahan modalitas tanpa ambang, notifikasi, atau undo",
    "RAG atau fine-tuning model",
    "Avatar real-time / video call",
], size=11, gap=7, bullet_color="FF9A00")

notes(s, "Penting untuk menyebut batas ruang lingkup sejak awal: auto-switch hanya "
         "satu tingkat setelah ambang, disertai notifikasi dan undo; avatar tetap mock.")

# ================================================================ 4. SOLUSI
s = new_slide("Solusi", "Tiga modalitas, satu alur keputusan",
              "Pengguna memutuskan; sistem dapat naik satu tingkat setelah ambang.", 4)

mods = [
    ("TEKS", "Jawaban panjang, teknis, dan perlu dibaca ulang.", BLUE),
    ("SUARA", "Cepat, hands-free, cocok saat tangan dan mata terbatas.", NAVY),
    ("AVATAR", "Lebih personal untuk wawancara, konsultasi, atau refleksi.", ORANGE),
]
for i, (name, desc, col) in enumerate(mods):
    x = 0.7 + i * 4.07
    card(s, x, 1.95, 3.72, 2.0)
    rect(s, x, 1.95, 0.1, 2.0, col, radius=0.5)
    text(s, x + 0.32, 2.22, 1.6, 0.5, name, size=22, bold=True, color=col, spc=80)
    text(s, x + 0.32, 2.85, 3.05, 0.95, desc, size=11.5, color=MUTED, line=1.3)

text(s, 0.7, 4.3, 6.0, 0.28, "ALUR KEPUTUSAN (HITL)", size=9.5, bold=True,
     color=ORANGE, spc=240)

steps = [
    ("Rekomendasi sistem", "modalitas + alasan + keyakinan", SOFT, NAVY),
    ("Terima / Tolak", "pengguna memutuskan", CARD, NAVY),
    ("Eksekusi + log", "jawaban, media, evaluation_log", SOFT, NAVY),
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
     "Rekomendasi dijalankan setelah pengguna menekan terima. Eksepsi: lima respons tidak memuaskan "
     "memicu auto-switch satu tingkat, dengan notifikasi dan undo.",
     size=11.5, color=MUTED, line=1.25)

notes(s, "Jelaskan tiga modalitas dengan satu contoh masing-masing, lalu tegaskan alur "
         "HITL: rekomendasi → terima/tolak → eksekusi dan pencatatan. Sebut auto-switch "
         "sebagai eksepsi berbatas, bukan jalur utama.")

# ================================================================ 5. ARSITEKTUR
s = new_slide("Arsitektur", "Arsitektur dan tech stack",
              "Satu layanan FastAPI menjadi backend sekaligus middleware.", 5)

layers = [
    ("Frontend", "Next.js · React · TypeScript · Tailwind CSS", BLUE),
    ("API layer", "FastAPI — /recommend · /confirm · /switch/request · /switch/confirm", NAVY),
    ("Decision engine", "extractor.py (Qwen + guardrail) · engine.py (skor & confidence)", NAVY),
    ("Data & media", "SQLite / Postgres · Ollama (Qwen 2.5 3B) · Edge-TTS", BLUE),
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
    ("LLM", "Qwen 2.5 3B Instruct via Ollama"),
    ("Suara", "Web Speech API (masuk) · Edge-TTS (keluar)"),
    ("Database", "SQLite default · Postgres/Neon"),
    ("Avatar", "CSS mock + envelope audio"),
]
yy = 2.52
for i, (k, v) in enumerate(stack):
    text(s, 7.45, yy, 1.35, 0.26, k, size=10, bold=True, color=NAVY)
    text(s, 8.8, yy, 3.6, 0.26, v, size=10, color=MUTED)
    if i < len(stack) - 1:
        rect(s, 7.45, yy + 0.4, 4.95, 0.008, LINE, shape_type=MSO_SHAPE.RECTANGLE)
    yy += 0.66

text(s, 0.7, 6.42, 11.9, 0.3,
     "Qwen dipakai untuk mengekstrak konteks dan menulis jawaban; penentu modalitas adalah rule engine, bukan LLM.",
     size=10, color=MUTED, italic=True)

notes(s, "Tekankan bahwa FE adalah test client, fokus metodologi ada di backend. "
         "Sebutkan bahwa tidak ada RAG atau fine-tuning.")

# ================================================================ 6. USER FLOW
s = new_slide("Alur pengguna", "Alur pengguna: dari pesan ke keputusan",
              "Tujuh langkah, dengan persetujuan manusia di tengahnya.", 6)

flow = [
    ("Pilih mode / isi wizard", "Teks, suara, atau avatar"),
    ("Kirim pesan", "Teks atau transkrip suara + bandwidth"),
    ("POST /recommend", "Ekstraksi konteks, skor, simpan metadata"),
    ("Kartu rekomendasi", "Muncul saat wizard / minta pindah"),
    ("Terima / Tolak", "Keputusan pengguna dicatat"),
    ("POST /confirm", "Jawaban + media sesuai keputusan"),
    ("evaluation_log", "Rekomendasi, keputusan, latensi"),
]
line = rect(s, 1.02, 2.12, 0.016, 4.3, LINE, shape_type=MSO_SHAPE.RECTANGLE)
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
     "Pada chat biasa, kartu rekomendasi tidak muncul. Frontend tetap memanggil "
     "/recommend untuk mencatat konteks, lalu /confirm pada mode yang sudah dipilih pengguna.\n\n"
     "Artinya, pemilihan mode di chat biasa tetap manual — bukan switch otomatis.",
     size=10.5, color=MUTED, line=1.35)

text(s, 7.0, 5.15, 5.6, 0.24, "CONTOH", size=9.5, bold=True, color=BLUE, spc=240)
chip(s, 7.0, 5.45, 5.6, 0.5, "“Sibuk menyetir, segera jawab singkat.”", fill=SOFT, size=10.5)
text(s, 7.0, 6.08, 5.6, 0.5,
     "→ hands-free + urgensi tinggi  →  rekomendasi Voice  →  pengguna menerima",
     size=9.5, color=NAVY, bold=True)

notes(s, "Jelaskan alur sambil menunjuk nomor. Tegaskan bahwa langkah 4 dan 5 hanya "
         "muncul pada wizard atau permintaan pindah eksplisit.")

# ================================================================ 7. DECISION ENGINE
s = new_slide("Decision engine", "Decision engine: konteks menjadi skor",
              "Qwen membaca konteks; engine yang menentukan modalitas.", 7)

card(s, 0.7, 1.95, 6.75, 3.55)
text(s, 1.0, 2.14, 6.0, 0.3, "ATURAN SKOR", size=9.5, bold=True, color=ORANGE, spc=240)
rows = [
    ("TEKS", "teknis, pesan panjang, ruang publik, bandwidth rendah", BLUE),
    ("SUARA", "hands-free, urgent, pesan singkat, tidak nyaman mengetik", NAVY),
    ("AVATAR", "interpersonal, privat, bandwidth tinggi", ORANGE),
]
yy = 2.55
for name, desc, col in rows:
    rect(s, 1.0, yy + 0.06, 0.08, 0.78, col, radius=0.5)
    text(s, 1.22, yy, 1.4, 0.3, name, size=12, bold=True, color=col)
    text(s, 1.22, yy + 0.32, 5.9, 0.55, desc, size=10.5, color=MUTED, line=1.2)
    yy += 0.98

text(s, 0.7, 5.66, 6.75, 0.26, "ATURAN KHUSUS", size=9.5, bold=True, color=ORANGE, spc=240)
chips = [
    ("Permintaan eksplisit", 3.0),
    ("Negasi modalitas", 2.55),
]
xx = 0.7
for label, wdt in chips:
    chip(s, xx, 5.98, wdt, 0.5, label, fill=CARD, color=NAVY, size=9.5)
    xx += wdt + 0.15

text(s, 0.7, 6.58, 6.75, 0.3,
     "Tie-break: Teks → Suara → Avatar", size=9.5, bold=True, color=MUTED)

card(s, 7.7, 1.95, 4.93, 4.53)
text(s, 7.98, 2.14, 4.4, 0.3, "CONTOH KEPUTUSAN", size=9.5, bold=True, color=ORANGE, spc=240)
text(s, 7.98, 2.48, 4.4, 0.75,
     "“Sibuk menyetir,\nsegera jawab singkat.”", size=12.5, bold=True, color=INK, line=1.2)
chip(s, 7.98, 3.3, 1.75, 0.4, "hands-free", fill=SOFT, size=9)
chip(s, 9.86, 3.3, 1.6, 0.4, "urgent", fill=SOFT, size=9)
text(s, 7.98, 3.9, 4.3, 0.26, "Skor: voice 1,65 · text 0,00 · avatar 0,00", size=9.5, color=MUTED)
rect(s, 7.98, 4.25, 4.3, 0.72, SOFT, radius=0.1)
text(s, 8.16, 4.37, 2.2, 0.3, "Rekomendasi: Voice", size=11, bold=True, color=NAVY)
text(s, 8.16, 4.66, 3.9, 0.24, "keyakinan 95% · switch text → voice", size=9, color=MUTED)
text(s, 7.98, 5.2, 4.3, 0.26, "Pengguna menekan Terima", size=10, color=MUTED)
rect(s, 7.98, 5.52, 4.3, 0.55, NAVY, radius=0.14)
text(s, 8.16, 5.64, 3.9, 0.28, "→ jawaban voice + log tersimpan", size=10,
     bold=True, color=CARD)

notes(s, "Jangan sebut Qwen sebagai penentu modalitas. Tunjukkan satu contoh konkret "
         "dan jelaskan alasan skornya secara singkat.")

# ================================================================ 8. UI
s = new_slide("Antarmuka", "Tampilan antarmuka",
              "Satu halaman, tiga mode, dan kartu rekomendasi yang muncul saat dibutuhkan.", 8)

shots = [
    ("ui-voice.png", "Rekomendasi suara", "Kartu menampilkan alasan, keyakinan, dan tombol terima."),
    ("ui-avatar.png", "Rekomendasi avatar", "Untuk simulasi wawancara; tetap menunggu persetujuan."),
    ("ui-text.png", "Mode teks", "Jawaban teknis dan bukti evaluation_log tersimpan."),
]
for i, (fn, cap, desc) in enumerate(shots):
    x = 0.7 + i * 4.07
    card(s, x, 1.95, 3.72, 3.9)
    slide = s
    slide.shapes.add_picture(str(ASSETS / fn), Inches(x + 0.12), Inches(2.07),
                             Inches(3.48), Inches(2.86))
    text(s, x + 0.24, 5.02, 3.3, 0.28, cap, size=11, bold=True, color=NAVY)
    text(s, x + 0.24, 5.32, 3.28, 0.45, desc, size=9, color=MUTED, line=1.2)

text(s, 0.7, 6.1, 11.9, 0.5,
     "Tangkapan layar asli prototipe. Percakapan pada demo adalah data sintetis, bukan data responden.",
     size=10, color=MUTED, italic=True)

notes(s, "Tunjukkan tiga keadaan utama, bukan semua halaman. Fokus pada kartu rekomendasi "
         "dan bukti bahwa keputusan pengguna tercatat.")

# ================================================================ 9. HASIL
s = new_slide("Evaluasi", "Hasil evaluasi awal",
              "Run 2 Des 2026 (sebelum revisi classifier) · 15 skenario berlabel · masih in-sample.", 9)

stats = [
    ("15/15", "Akurasi routing", "15 skenario berlabel"),
    ("18/18", "Keputusan HITL tercatat", "jalur rekomendasi normal"),
    ("11,96 s", "Rata-rata /recommend", "median 11,72 s"),
]
for i, (big, label, sub) in enumerate(stats):
    x = 0.7 + i * 4.07
    card(s, x, 1.95, 3.72, 1.5)
    text(s, x + 0.28, 2.1, 3.2, 0.6, big, size=30, bold=True, color=NAVY)
    text(s, x + 0.28, 2.76, 3.2, 0.28, label, size=10.5, bold=True, color=INK)
    text(s, x + 0.28, 3.04, 3.2, 0.24, sub, size=8.5, color=MUTED)

text(s, 0.7, 3.75, 6.2, 0.28, "PERBANDINGAN BASELINE", size=9.5, bold=True,
     color=ORANGE, spc=240)

bars = [
    ("Tanpa switch (pertahankan mode)", 13.3, RGBColor(0xC9, 0xD6, 0xE4)),
    ("Satu modalitas saja", 33.3, RGBColor(0x9D, 0xC2, 0xE8)),
    ("DISIAI (adaptif)", 100.0, NAVY),
]
bx, by = 0.7, 4.12
maxw = 6.6
for label, pct, col in bars:
    text(s, bx, by, 4.6, 0.26, label, size=9.5, color=MUTED)
    text(s, 7.35, by - 0.02, 0.75, 0.3, f"{pct:.1f}%".replace(".", ","), size=9.5,
         bold=True, color=NAVY, align=PP_ALIGN.RIGHT)
    rect(s, bx, by + 0.3, maxw, 0.3, RGBColor(0xEA, 0xF2, 0xFA), radius=0.5)
    if pct > 0:
        rect(s, bx, by + 0.3, max(maxw * pct / 100, 0.18), 0.3, col, radius=0.5)
    by += 0.72

card(s, 8.35, 3.72, 4.28, 2.62)
text(s, 8.6, 3.9, 3.8, 0.28, "CARA MEMBACA", size=9.5, bold=True, color=BLUE, spc=240)
bullets(s, 8.6, 4.22, 3.75, 2.05, [
    "Angka 100% masih in-sample: aturan disetel pada skenario yang sama.",
    "Belum ada uji generalisasi ke pengguna baru.",
    "Auto-switch diuji terpisah: 3/3 kasus lulus dengan fallback leksikon.",
    "Usability testing belum dijalankan.",
], size=9.5, gap=5)

notes(s, "Sebut angka dengan jujur: 15/15 in-sample, bukan klaim generalisasi. "
         "Jelaskan bahwa 5 dari 18 skenario memang dirancang untuk ditolak. "
         "Bukti eskalasi memakai fallback leksikon, bukan akurasi Qwen.")

# ================================================================ 10. BATASAN
s = new_slide("Batasan", "Batasan dan rencana pengembangan",
              "Apa yang sudah berjalan, dan apa yang belum.", 10)

card(s, 0.7, 1.95, 5.85, 4.7)
text(s, 1.0, 2.16, 5.2, 0.3, "BATASAN SAAT INI", size=9.5, bold=True, color=ORANGE, spc=240)
bullets(s, 1.0, 2.52, 5.25, 3.9, [
    ("Akurasi 100% masih in-sample. ", "Aturan disetel pada 15 skenario yang sama."),
    ("Avatar masih mock on-demand. ", "Belum real-time, belum lip-sync penuh."),
    ("Usability testing belum dijalankan. ", "Baru tersedia protokol dan instrumen."),
    ("Kualitas isi jawaban Qwen dan akurasi classifier kepuasan belum dievaluasi. ", "Fokus evaluasi pada routing dan HITL."),
], size=11, gap=12)

card(s, 6.78, 1.95, 5.85, 4.7)
text(s, 7.08, 2.16, 5.2, 0.3, "RENCANA LANJUT", size=9.5, bold=True, color=BLUE, spc=240)
bullets(s, 7.08, 2.52, 5.25, 3.9, [
    ("Uji usability 5–8 responden ", "dengan skenario manual vs adaptif."),
    ("Optimasi latensi /recommend. ", "Ekstraksi saat mode sudah dipilih bisa dilewati."),
    ("Avatar lebih realistis ", "setelah alur HITL terbukti stabil."),
], size=11, gap=12, bullet_color="3477C6")

text(s, 0.7, 6.05, 11.9, 0.5,
     "Batasan ini disebut terbuka agar hasil tidak dibaca melebihi bukti yang tersedia.",
     size=10, color=MUTED, italic=True)

notes(s, "Jangan menutupi batasan. Justru ini menunjukkan pemahaman metodologis: "
         "bedakan in-sample, mock, dan usability yang belum dijalankan.")

# ================================================================ 11. KESIMPULAN
s = new_slide("Kesimpulan", "Kesimpulan", "Tiga hal yang bisa dibawa pulang dari proyek ini.", 11)

points = [
    ("Rekomendasi berbasis konteks berjalan. ", "Engine memetakan sinyal percakapan ke teks, suara, atau avatar."),
    ("Kendali tetap pada pengguna. ", "18 dari 18 keputusan tercatat; auto-switch berbatas dan dapat di-undo."),
    ("Fondasi untuk pengembangan lanjut. ", "Arsitektur, log, dan instrumen evaluasi sudah siap diuji ke pengguna."),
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
text(s, 8.65, 3.25, 3.7, 0.3, "Proyek Individu · 2026", size=10, color=PALE_TXT)
rect(s, 8.65, 3.7, 1.6, 0.02, RGBColor(0x3C, 0x56, 0x8F), shape_type=MSO_SHAPE.RECTANGLE)
text(s, 8.65, 3.92, 3.7, 0.3, "[Nama Mahasiswa] · [NIM]", size=11, bold=True, color=CARD)
text(s, 8.65, 4.26, 3.7, 0.28, "[Program Studi]", size=9.5, color=PALE_TXT)
text(s, 8.65, 4.56, 3.7, 0.28, "Dosen Pembimbing: [Nama Dosen]", size=9, color=PALE_TXT)
text(s, 8.65, 4.86, 3.7, 0.6,
     "Departemen Teknik Elektro dan\nTeknologi Informasi (DTETI)",
     size=9, color=PALE_TXT, line=1.3)

notes(s, "Tutup dengan tiga poin ini, lalu buka sesi tanya jawab. Siapkan jawaban singkat "
         "untuk pertanyaan tentang in-sample, peran Qwen, dan avatar mock.")

# ---------------------------------------------------------------- simpan
OUT.parent.mkdir(parents=True, exist_ok=True)
prs.save(OUT)
print(f"OK: {OUT} ({OUT.stat().st_size / 1024:.0f} KB, {len(prs.slides.__iter__.__self__._sldIdLst)} slide)")
