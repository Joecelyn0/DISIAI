"""Susun video demo DISIAI dari screenshot alur prototipe.

Dependensi (di luar runtime aplikasi):
    pip install pillow imageio imageio-ffmpeg

Contoh:
    python scripts/build_demo_video.py --shots <folder-screenshot> \
        --out docs/demo/demo-disiai-slideshow.mp4

Screenshot diurutkan berdasarkan nama file (01.jpeg, 02.jpeg, ...).
Video tidak memakai narasi; teks penjelasan sudah dicetak di panel kanan.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import imageio.v2 as imageio
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1920, 1080
FPS = 30
FADE_SEC = 0.6

CREAM = (250, 247, 239, 255)
INK = (35, 45, 66, 255)
MUTED = (104, 112, 128, 255)
BLUE = (68, 102, 190, 255)
BLUE_DARK = (45, 74, 145, 255)
BLUE_SOFT = (234, 241, 255, 255)
YELLOW = (242, 214, 111, 255)
LINE = (226, 222, 211, 255)
WHITE = (255, 255, 255, 255)

FONT_DIR = Path("C:/Windows/Fonts")
FONT_FILES = {
    "regular": "segoeui.ttf",
    "bold": "segoeuib.ttf",
    "light": "segoeuil.ttf",
}

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_OUT = BASE_DIR / "docs" / "demo" / "demo-disiai-slideshow.mp4"

SLIDES = [
    {
        "kind": "title",
    },
    {
        "kind": "shot",
        "file": "01.jpeg",
        "step": "01",
        "title": "Mulai percakapan",
        "body": (
            "Pengguna memilih mode awal lewat kartu modalitas. Teks, suara, "
            "dan avatar tersedia dalam satu antarmuka."
        ),
        "tag": "Titik awal",
    },
    {
        "kind": "shot",
        "file": "02.jpeg",
        "step": "02",
        "title": "Wizard konteks",
        "body": (
            "Wizard menanyakan kebutuhan, situasi, urgensi, bandwidth, dan "
            "preferensi mengetik. Hasilnya rekomendasi teks beserta alasannya."
        ),
        "tag": "Rekomendasi",
    },
    {
        "kind": "shot",
        "file": "03.jpeg",
        "step": "03",
        "title": "Mode teks",
        "body": (
            "Pesan teknis diproses di mode teks. Respons panjang dan "
            "terstruktur lebih nyaman dibaca ulang."
        ),
        "tag": "T01 · analisis kode",
    },
    {
        "kind": "shot",
        "file": "04.jpeg",
        "step": "04",
        "title": "Deteksi perpindahan",
        "body": (
            "Konteks berubah: pengguna sedang menyetir dan butuh jawaban "
            "cepat. Engine merekomendasikan suara, tetapi belum memindahkan mode."
        ),
        "tag": "HITL · menunggu persetujuan",
    },
    {
        "kind": "shot",
        "file": "05.jpeg",
        "step": "05",
        "title": "Suara setelah disetujui",
        "body": (
            "Perpindahan baru dijalankan setelah pengguna menekan Setuju. "
            "Jawaban dibacakan lewat audio."
        ),
        "tag": "HITL · diterima",
    },
    {
        "kind": "shot",
        "file": "06.jpeg",
        "step": "06",
        "title": "Rekomendasi avatar",
        "body": (
            "Kebutuhan interpersonal dan simulasi wawancara terdeteksi. "
            "Avatar disarankan untuk interaksi yang lebih personal."
        ),
        "tag": "HITL · menunggu persetujuan",
    },
    {
        "kind": "shot",
        "file": "07.jpeg",
        "step": "07",
        "title": "Avatar mock on-demand",
        "body": (
            "Setelah disetujui, avatar menampilkan respons. Video avatar masih "
            "mock, bukan video call real-time."
        ),
        "tag": "HITL · diterima · mock",
    },
    {
        "kind": "shot",
        "file": "08.jpeg",
        "step": "08",
        "title": "Pengguna menolak",
        "body": (
            "Sistem menyarankan suara, tetapi pengguna memilih tetap di avatar. "
            "Rekomendasi tidak dieksekusi."
        ),
        "tag": "HITL · ditolak",
    },
    {
        "kind": "shot",
        "file": "09.jpeg",
        "step": "09",
        "title": "Tetap di mode aktif",
        "body": (
            "Penolakan tercatat di evaluation_log. Tidak ada perpindahan "
            "modalitas yang dijalankan."
        ),
        "tag": "HITL · ditolak",
    },
    {
        "kind": "metrics",
    },
    {
        "kind": "closing",
    },
]

DURATIONS = [4.0, 4.5, 5.0, 5.0, 5.5, 4.6, 5.0, 5.0, 5.0, 4.6, 6.5, 5.2]


def font(size: int, weight: str = "regular") -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_DIR / FONT_FILES[weight]), size)


def wrap_text(
    draw: ImageDraw.ImageDraw, text: str, face: ImageFont.FreeTypeFont, max_width: int
) -> list[str]:
    lines: list[str] = []
    for paragraph in text.split("\n"):
        words = paragraph.split()
        if not words:
            lines.append("")
            continue
        line = words[0]
        for word in words[1:]:
            candidate = f"{line} {word}"
            if draw.textlength(candidate, font=face) <= max_width:
                line = candidate
            else:
                lines.append(line)
                line = word
        lines.append(line)
    return lines


def fit_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    max_width: int,
    max_height: int,
    start_size: int,
    min_size: int,
    weight: str,
    leading: float,
) -> tuple[ImageFont.FreeTypeFont, list[str], int]:
    for size in range(start_size, min_size - 1, -2):
        face = font(size, weight)
        lines = wrap_text(draw, text, face, max_width)
        line_height = int(size * leading)
        if len(lines) * line_height <= max_height:
            return face, lines, line_height
    face = font(min_size, weight)
    return face, wrap_text(draw, text, face, max_width), int(min_size * leading)


def make_base() -> Image.Image:
    base = Image.new("RGBA", (W, H), CREAM)
    decor = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    deco = ImageDraw.Draw(decor)
    deco.ellipse((-380, -460, 900, 520), fill=BLUE[:3] + (26,))
    deco.ellipse((1460, 660, 2380, 1480), fill=YELLOW[:3] + (70,))
    deco.ellipse((1240, -320, 1940, 280), fill=BLUE[:3] + (14,))
    decor = decor.filter(ImageFilter.GaussianBlur(110))
    base.alpha_composite(decor)

    grid = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    grid_draw = ImageDraw.Draw(grid)
    for x in range(0, W, 64):
        grid_draw.line([(x, 0), (x, H)], fill=(38, 51, 78, 6), width=1)
    for y in range(0, H, 64):
        grid_draw.line([(0, y), (W, y)], fill=(38, 51, 78, 6), width=1)
    base.alpha_composite(grid)
    return base


def draw_header(
    base: Image.Image, draw: ImageDraw.ImageDraw, number: int, total: int
) -> None:
    draw.text((90, 46), "DISIAI", font=font(30, "bold"), fill=INK)
    draw.text(
        (92, 84),
        "Adaptive Interface Middleware",
        font=font(15, "regular"),
        fill=MUTED,
    )

    label = "DEMO PROTOTIPE"
    label_font = font(13, "bold")
    label_w = int(draw.textlength(label, font=label_font)) + 34
    draw.rounded_rectangle(
        [W - 90 - label_w, 50, W - 90, 86], radius=18, fill=BLUE_SOFT
    )
    draw.text(
        (W - 90 - label_w / 2, 68),
        label,
        font=label_font,
        fill=BLUE_DARK,
        anchor="mm",
    )
    draw.text(
        (W - 90, 106),
        "5 Desember 2026",
        font=font(13, "regular"),
        fill=MUTED,
        anchor="ra",
    )
    draw.text(
        (W - 90, 1042),
        f"{number:02d} / {total:02d}",
        font=font(15, "bold"),
        fill=MUTED,
        anchor="ra",
    )


def rounded(im: Image.Image, radius: int) -> Image.Image:
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [0, 0, im.width - 1, im.height - 1], radius=radius, fill=255
    )
    out = im.convert("RGBA")
    out.putalpha(mask)
    return out


def add_shadow(
    base: Image.Image,
    box: tuple[int, int, int, int],
    radius: int = 18,
    blur: int = 24,
    alpha: int = 55,
    offset: tuple[int, int] = (0, 16),
) -> None:
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shadow_draw = ImageDraw.Draw(layer)
    x0, y0, x1, y1 = box
    shadow_draw.rounded_rectangle(
        [x0 + offset[0], y0 + offset[1], x1 + offset[0], y1 + offset[1]],
        radius=radius,
        fill=(25, 33, 52, alpha),
    )
    layer = layer.filter(ImageFilter.GaussianBlur(blur))
    base.alpha_composite(layer)


def draw_pills(
    draw: ImageDraw.ImageDraw, x: int, y: int, labels: list[str]
) -> None:
    cursor = x
    for label in labels:
        face = font(14, "bold")
        width = int(draw.textlength(label, font=face)) + 52
        draw.rounded_rectangle(
            [cursor, y, cursor + width, y + 40], radius=20, fill=WHITE
        )
        draw.rounded_rectangle(
            [cursor, y, cursor + width, y + 40], radius=20, outline=LINE, width=1
        )
        draw.ellipse(
            [cursor + 16, y + 14, cursor + 28, y + 26], fill=BLUE
        )
        draw.text(
            (cursor + 38, y + 20), label, font=face, fill=INK, anchor="lm"
        )
        cursor += width + 12


def build_title(base: Image.Image, draw: ImageDraw.ImageDraw, shots: Path) -> None:
    draw.text(
        (132, 240),
        "PROTOTIPE SKRIPSI  ·  2026",
        font=font(18, "bold"),
        fill=BLUE_DARK,
    )
    draw.text((126, 278), "DISIAI", font=font(148, "bold"), fill=INK)
    draw.rounded_rectangle([136, 458, 326, 470], radius=6, fill=YELLOW)

    subtitle = "Memilih modalitas percakapan\nteks, suara, atau avatar secara adaptif."
    draw.multiline_text(
        (136, 506),
        subtitle,
        font=font(38, "regular"),
        fill=INK,
        spacing=10,
    )
    draw.text(
        (138, 628),
        "Middleware yang mendeteksi konteks, memberi rekomendasi,\n"
        "dan tetap menunggu persetujuan pengguna.",
        font=font(21, "regular"),
        fill=MUTED,
        spacing=10,
    )
    draw_pills(draw, 138, 748, ["TEKS", "SUARA", "AVATAR"])

    draw.text(
        (136, 996),
        "Tangkapan layar asli dari prototipe yang berjalan",
        font=font(15, "regular"),
        fill=MUTED,
    )

    hero_path = shots / "04.jpeg"
    if hero_path.exists():
        hero = Image.open(hero_path).convert("RGB").resize((760, 532), Image.LANCZOS)
        hero = rounded(hero, 12)
        pad = 9
        frame_w, frame_h = hero.width + pad * 2, hero.height + pad * 2
        frame = Image.new("RGBA", (frame_w, frame_h), WHITE)
        frame.putalpha(rounded(Image.new("RGB", (frame_w, frame_h), (255, 255, 255)), 20).getchannel("A"))
        frame.alpha_composite(hero, (pad, pad))
        fx, fy = 1046, 214
        add_shadow(base, (fx, fy, fx + frame_w, fy + frame_h), radius=22, blur=30, alpha=70)
        base.alpha_composite(frame, (fx, fy))
        draw.rounded_rectangle(
            [fx, fy, fx + frame_w - 1, fy + frame_h - 1],
            radius=20,
            outline=LINE,
            width=1,
        )
        draw.text(
            (fx, fy + frame_h + 34),
            "Rekomendasi modalitas beserta alasan dan skor",
            font=font(17, "regular"),
            fill=MUTED,
        )


def build_shot(
    base: Image.Image,
    draw: ImageDraw.ImageDraw,
    slide: dict,
    shots: Path,
) -> None:
    shot_path = shots / slide["file"]
    if not shot_path.exists():
        raise SystemExit(f"Screenshot tidak ditemukan: {shot_path}")
    shot = Image.open(shot_path).convert("RGB").resize((1250, 875), Image.LANCZOS)
    shot = rounded(shot, 14)

    x0, y0 = 90, 142
    add_shadow(base, (x0, y0, x0 + 1250, y0 + 875), radius=16, blur=26, alpha=52)
    base.alpha_composite(shot, (x0, y0))
    draw.rounded_rectangle(
        [x0, y0, x0 + 1249, y0 + 874], radius=14, outline=LINE, width=1
    )

    px, py, pw = 1400, 150, 430
    draw.text(
        (px, py),
        f"LANGKAH {slide['step']}",
        font=font(15, "bold"),
        fill=BLUE,
    )
    title_face, title_lines, title_lh = fit_text(
        draw,
        slide["title"],
        pw,
        150,
        start_size=42,
        min_size=30,
        weight="bold",
        leading=1.14,
    )
    ty = py + 34
    for line in title_lines:
        draw.text((px, ty), line, font=title_face, fill=INK)
        ty += title_lh
    ty += 14
    draw.rounded_rectangle([px, ty, px + 58, ty + 6], radius=3, fill=YELLOW)
    ty += 30

    body_top = ty
    body_face, body_lines, body_lh = fit_text(
        draw,
        slide["body"],
        pw,
        1017 - body_top - 95,
        start_size=23,
        min_size=18,
        weight="regular",
        leading=1.5,
    )
    for line in body_lines:
        draw.text((px, ty), line, font=body_face, fill=MUTED)
        ty += body_lh

    tag = slide["tag"]
    tag_face = font(15, "bold")
    tag_w = int(draw.textlength(tag, font=tag_face)) + 34
    tag_y = 968
    draw.rounded_rectangle(
        [px, tag_y, px + tag_w, tag_y + 44], radius=22, fill=BLUE_SOFT
    )
    draw.text(
        (px + tag_w / 2, tag_y + 22),
        tag,
        font=tag_face,
        fill=BLUE_DARK,
        anchor="mm",
    )

    draw.text(
        (90, 1038),
        "Tangkapan layar prototipe  ·  data percakapan sintetis",
        font=font(14, "regular"),
        fill=MUTED,
    )


def build_metrics(base: Image.Image, draw: ImageDraw.ImageDraw) -> None:
    draw.text(
        (130, 168),
        "HASIL EVALUASI  ·  18 SKENARIO",
        font=font(17, "bold"),
        fill=BLUE_DARK,
    )
    draw.text(
        (126, 206),
        "Rekomendasi akurat, keputusan tetap di pengguna",
        font=font(48, "bold"),
        fill=INK,
    )

    stats = [
        ("100%", "Akurasi rekomendasi & deteksi switch", "15 dari 15 skenario berlabel"),
        ("18/18", "Keputusan HITL sesuai eksekusi", "Tidak ada perpindahan otomatis"),
        ("72,2%", "Rekomendasi diterima", "13 dari 18 percobaan"),
    ]
    card_w, card_h = 540, 258
    gap = 40
    x = 130
    y = 330
    for value, label, note in stats:
        draw.rounded_rectangle(
            [x, y, x + card_w, y + card_h], radius=24, fill=WHITE
        )
        draw.rounded_rectangle(
            [x, y, x + card_w, y + card_h], radius=24, outline=LINE, width=1
        )
        draw.text((x + 36, y + 36), value, font=font(78, "bold"), fill=BLUE_DARK)
        label_face, label_lines, label_lh = fit_text(
            draw, label, card_w - 72, 90, 21, 17, "bold", 1.35
        )
        ly = y + 140
        for line in label_lines:
            draw.text((x + 36, ly), line, font=label_face, fill=INK)
            ly += label_lh
        draw.text((x + 36, y + card_h - 42), note, font=font(15, "regular"), fill=MUTED)
        x += card_w + gap

    draw.line([(130, 656), (1790, 656)], fill=LINE, width=1)

    extras = [
        ("13,3%", "Baseline statis tanpa switch", "2 dari 15"),
        ("12,0 dtk", "Rata-rata latensi rekomendasi", "n = 18"),
        ("26,2 dtk", "Rata-rata latensi konfirmasi", "n = 18"),
    ]
    x = 130
    for value, label, note in extras:
        draw.text((x, 704), value, font=font(38, "bold"), fill=INK)
        draw.text((x, 758), label, font=font(17, "regular"), fill=MUTED)
        draw.text((x, 786), note, font=font(14, "regular"), fill=MUTED)
        x += 555

    draw.rounded_rectangle([130, 872, 1790, 956], radius=18, fill=BLUE_SOFT)
    draw.text(
        (160, 898),
        "Sumber: evaluation/results/latest.md (2 Desember 2026). Evaluasi performa masih in-sample;",
        font=font(16, "regular"),
        fill=BLUE_DARK,
    )
    draw.text(
        (160, 924),
        "usability testing dengan pengguna belum dijalankan.",
        font=font(16, "regular"),
        fill=BLUE_DARK,
    )


def build_closing(base: Image.Image, draw: ImageDraw.ImageDraw) -> None:
    draw.text(
        (130, 172),
        "PENUTUP",
        font=font(17, "bold"),
        fill=BLUE_DARK,
    )
    draw.text(
        (126, 210),
        "Keterbatasan dan langkah berikutnya",
        font=font(52, "bold"),
        fill=INK,
    )

    items = [
        "Evaluasi performa masih in-sample: 15 skenario berlabel.",
        "Usability testing dengan responden belum dijalankan.",
        "Avatar masih mock on-demand, bukan video call real-time.",
        "Rencana: uji pengguna, perluas skenario, dan integrasi avatar.",
    ]
    y = 332
    for index, item in enumerate(items, start=1):
        draw.ellipse([132, y + 6, 164, y + 38], fill=BLUE_SOFT)
        draw.text(
            (148, y + 22),
            str(index),
            font=font(15, "bold"),
            fill=BLUE_DARK,
            anchor="mm",
        )
        draw.text((186, y), item, font=font(25, "regular"), fill=INK)
        y += 78

    draw.line([(130, 720), (1790, 720)], fill=LINE, width=1)
    draw.text((126, 770), "Terima kasih.", font=font(84, "bold"), fill=INK)
    draw.text(
        (132, 890),
        "DISIAI  ·  Demo prototipe skripsi  ·  Desember 2026",
        font=font(18, "regular"),
        fill=MUTED,
    )
    draw.text(
        (132, 926),
        "Prototipe: Next.js + FastAPI + engine aturan + LLM lokal.",
        font=font(18, "regular"),
        fill=MUTED,
    )

    draw.rounded_rectangle([1290, 780, 1790, 930], radius=24, fill=WHITE)
    draw.rounded_rectangle(
        [1290, 780, 1790, 930], radius=24, outline=LINE, width=1
    )
    draw.text(
        (1320, 806),
        "Cek mandiri",
        font=font(15, "bold"),
        fill=BLUE_DARK,
    )
    draw.text(
        (1320, 838),
        "15/15 rekomendasi benar\n18/18 keputusan HITL patuh",
        font=font(18, "regular"),
        fill=INK,
        spacing=8,
    )


def build_slide(slide: dict, shots: Path, base: Image.Image, number: int) -> Image.Image:
    canvas = base.copy()
    draw = ImageDraw.Draw(canvas)
    draw_header(canvas, draw, number, len(SLIDES))

    kind = slide["kind"]
    if kind == "title":
        build_title(canvas, draw, shots)
    elif kind == "shot":
        build_shot(canvas, draw, slide, shots)
    elif kind == "metrics":
        build_metrics(canvas, draw)
    elif kind == "closing":
        build_closing(canvas, draw)
    else:
        raise SystemExit(f"Jenis slide tidak dikenal: {kind}")
    return canvas.convert("RGB")


def encode(
    images: list[Image.Image],
    durations: list[float],
    out_path: Path,
    fps: int,
) -> int:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    writer = imageio.get_writer(
        str(out_path),
        fps=fps,
        codec="libx264",
        quality=8,
        pixelformat="yuv420p",
        macro_block_size=1,
        ffmpeg_params=["-preset", "veryfast", "-crf", "20", "-movflags", "+faststart"],
    )
    fade_frames = max(1, round(FADE_SEC * fps))
    previous: Image.Image | None = None
    total = 0
    try:
        for image, duration in zip(images, durations):
            frames = max(1, round(duration * fps))
            if previous is None:
                for _ in range(frames):
                    writer.append_data(np.asarray(image))
                    total += 1
            else:
                for index in range(fade_frames):
                    alpha = (index + 1) / fade_frames
                    blended = Image.blend(previous, image, alpha)
                    writer.append_data(np.asarray(blended))
                    total += 1
                for _ in range(max(0, frames - fade_frames)):
                    writer.append_data(np.asarray(image))
                    total += 1
            previous = image
    finally:
        writer.close()
    return total


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shots", required=True, type=Path, help="Folder screenshot 01..09")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="Path MP4 output")
    parser.add_argument("--still-dir", type=Path, default=None, help="Simpan PNG tiap slide")
    parser.add_argument("--fps", type=int, default=FPS)
    args = parser.parse_args()

    shots = args.shots.resolve()
    base = make_base()
    images = [
        build_slide(slide, shots, base, index)
        for index, slide in enumerate(SLIDES, start=1)
    ]

    if args.still_dir:
        args.still_dir.mkdir(parents=True, exist_ok=True)
        for index, image in enumerate(images, start=1):
            image.save(args.still_dir / f"slide-{index:02d}.png")

    total = encode(images, DURATIONS, args.out.resolve(), args.fps)
    print(f"Video: {args.out.resolve()}")
    print(f"Durasi: {total / args.fps:.1f} detik ({total} frame @ {args.fps} fps)")


if __name__ == "__main__":
    main()
