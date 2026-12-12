#!/usr/bin/env python3
"""Bangun aset video segmen hasil evaluasi (2:05-2:35) untuk video proyek.

Visual: motion graphics 1920x1080, 30 fps, 30 detik, memuat angka nyata dari
``evaluation/results/latest.json`` (run 2026-12-02) plus potongan poster dan
tangkapan layar prototipe. Narasi opsional memakai Edge-TTS ``id-ID-GadisNeural``.

Jalankan dari root repo:

    python scripts/build_results_clip.py

Output:
    docs/demo/results-segment-2m05-2m35.mp4         (dengan narasi)
    docs/demo/results-segment-2m05-2m35-silent.mp4  (tanpa audio, untuk voice-over)
    docs/demo/results-segment-preview.png           (contact sheet 6 frame)

Dependensi di luar runtime aplikasi:
    pip install pillow numpy edge-tts imageio-ffmpeg
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import math
import os
import shutil
import subprocess
import tempfile
import wave
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "docs" / "demo"
ASSETS = ROOT / "docs" / "poster" / "assets"
POSTER = ROOT / "docs" / "poster" / "poster-a4.png"
FONT_DIR = ROOT / "docs" / "poster" / "assets" / "fonts"

W, H, FPS, DUR = 1920, 1080, 30, 30.0
N_FRAMES = int(DUR * FPS)

# ---------------------------------------------------------------- palet poster
NAVY = (33, 77, 129)
NAVY_DARK = (20, 34, 76)
BLUE = (52, 119, 198)
ORANGE = (255, 180, 0)
BG = (243, 250, 255)
INK = (24, 29, 73)
MUTED = (77, 99, 120)
PALE = (120, 145, 175)
LINE = (214, 228, 240)
SOFT = (231, 241, 251)
WHITE = (255, 255, 255)

VOICE = "id-ID-GadisNeural"
RATE = "+8%"

# Narasi: kalimat pertama sesuai naskah, sisanya fakta dari latest.json.
NARRATION = [
    "Hasil pengujian awal: lima belas dari lima belas rekomendasi sesuai skenario uji.",
    "Delapan belas dari delapan belas keputusan tercatat.",
    "Rata-rata rekomendasi memakan sekitar dua belas detik.",
    "Sebagai pembanding, sistem tanpa perpindahan hanya benar tiga belas koma tiga persen.",
    "Angka ini masih uji awal, bukan generalisasi.",
]
# Mulai bicara tiap kalimat (detik). Sengaja diberi jeda agar visual terbaca.
VOICE_AT = [0.5, 7.6, 11.85, 16.45, 23.4]

# Awal tiap adegan visual. Sedikit mendahului narasi.
SCENE_AT = [0.0, 7.4, 11.7, 16.3, 23.2]
XFADE = 0.45


# ---------------------------------------------------------------- font
@lru_cache(maxsize=None)
def mont(size: int, weight: str = "Bold") -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(FONT_DIR / "Montserrat.ttf"), size)
    try:
        f.set_variation_by_name(weight)
    except Exception:
        pass
    return f


POPPINS = {
    "regular": "Poppins-Regular.ttf",
    "medium": "Poppins-Medium.ttf",
    "semibold": "Poppins-SemiBold.ttf",
    "bold": "Poppins-Bold.ttf",
    "extrabold": "Poppins-ExtraBold.ttf",
}


@lru_cache(maxsize=None)
def poppins(size: int, weight: str = "regular") -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_DIR / POPPINS[weight]), size)


_MEASURE = ImageDraw.Draw(Image.new("RGB", (8, 8)))


def tw(text: str, font: ImageFont.FreeTypeFont) -> float:
    return _MEASURE.textlength(text, font=font)


def fit(text: str, font_fn, size: int, max_w: float, min_size: int = 14):
    """Kecilkan ukuran font sampai teks muat dalam max_w."""
    while size > min_size and tw(text, font_fn(size)) > max_w:
        size -= 2
    return font_fn(size)


def ease_out(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def ease_io(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 0.5 - 0.5 * math.cos(math.pi * x)


def clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def num_id(v: float, dec: int = 0) -> str:
    s = f"{v:,.{dec}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


# ---------------------------------------------------------------- gambar dasar
def decorative_base() -> Image.Image:
    img = Image.new("RGBA", (W, H), BG + (255,))
    d = ImageDraw.Draw(img, "RGBA")
    d.ellipse((1450, -360, 2310, 500), fill=(52, 119, 198, 18))
    d.ellipse((-380, 650, 430, 1460), fill=(255, 180, 0, 26))
    d.ellipse((1600, 820, 1900, 1120), fill=(33, 77, 129, 10))
    return img


def draw_header_footer(img: Image.Image) -> None:
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((110, 66, 126, 82), radius=4, fill=ORANGE)
    d.text((140, 58), "DISIAI", font=mont(26, "Bold"), fill=NAVY, anchor="lt")

    x = 110
    f = poppins(16, "semibold")
    for ch in "HASIL PENGUJIAN AWAL":
        d.text((x, 68), ch, font=f, fill=PALE, anchor="lt")
        x += d.textlength(ch, font=f) + 2.4

    d.line((110, 978, 1810, 978), fill=LINE, width=2)
    d.text((110, 994),
           "Sumber: evaluation/results/latest.json  ·  run 2 Desember 2026  ·  data in-sample",
           font=poppins(17), fill=MUTED, anchor="lt")
    d.text((1810, 994), "Proyek Individu  ·  DTETI", font=poppins(17),
           fill=MUTED, anchor="rt")


def draw_progress(img: Image.Image, t: float) -> None:
    d = ImageDraw.Draw(img)
    w = int(W * clamp(t / DUR))
    if w:
        d.rectangle((0, H - 6, w, H), fill=ORANGE)
    d.rectangle((w, H - 6, W, H), fill=(226, 236, 246))


# ---------------------------------------------------------------- komponen
def kicker(d: ImageDraw.ImageDraw, x: float, y: float, s: str) -> None:
    f = poppins(20, "semibold")
    cx = x
    for ch in s:
        d.text((cx, y), ch, font=f, fill=ORANGE, anchor="lt")
        cx += d.textlength(ch, font=f) + 2.0


def chip(d: ImageDraw.ImageDraw, x: float, y: float, s: str,
         fg=NAVY, bg=SOFT, size: int = 22) -> tuple[float, float]:
    f = poppins(size, "semibold")
    w = tw(s, f) + 44
    h = size + 26
    d.rounded_rectangle((x, y, x + w, y + h), radius=h / 2, fill=bg)
    d.text((x + w / 2, y + h / 2), s, font=f, fill=fg, anchor="mm")
    return w, h


def check(d: ImageDraw.ImageDraw, cx: float, cy: float, s: float, color=WHITE,
          width: int = 4) -> None:
    d.line([(cx - s * 0.42, cy + s * 0.02),
            (cx - s * 0.10, cy + s * 0.34),
            (cx + s * 0.46, cy - s * 0.34)],
           fill=color, width=width, joint="curve")


def scene_a(t: float) -> Image.Image:
    """15/15 rekomendasi, ring 100% (in-sample)."""
    L = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(L)

    kicker(d, 110, 156, "AKURASI ROUTING")
    d.text((110, 196), "Rekomendasi sesuai konteks",
           font=mont(58, "Bold"), fill=NAVY, anchor="lt")
    d.text((110, 276), "15 skenario berlabel, diuji pada run 2 Desember 2026",
           font=poppins(26), fill=MUTED, anchor="lt")

    p = ease_out((t - 0.9) / 1.5)
    n = int(round(15 * p))
    d.text((110, 360), f"{n}/15", font=mont(300, "Bold"), fill=NAVY, anchor="lt")

    d.text((110, 606), "rekomendasi sesuai skenario uji",
           font=poppins(34, "semibold"), fill=INK, anchor="lt")
    chip(d, 110, 676, "in-sample · bukan generalisasi", fg=NAVY, bg=(255, 243, 214))

    # ring 100%
    cx, cy, r = 1475, 490, 175
    box = (cx - r, cy - r, cx + r, cy + r)
    d.arc(box, start=0, end=360, fill=LINE, width=26)
    if p > 0:
        d.arc(box, start=-90, end=-90 + 360 * p, fill=NAVY, width=26)
        ang = math.radians(-90 + 360 * p)
        tx, ty = cx + r * math.cos(ang), cy + r * math.sin(ang)
        d.ellipse((tx - 13, ty - 13, tx + 13, ty + 13), fill=ORANGE)
    d.text((cx, cy - 12), f"{int(round(100 * p))}%", font=mont(92, "Bold"),
           fill=NAVY, anchor="mm")
    d.text((cx, cy + 62), "cocok", font=poppins(26), fill=MUTED, anchor="mm")
    return L


def scene_b(t: float) -> Image.Image:
    """18/18 keputusan HITL tercatat."""
    L = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(L)

    kicker(d, 110, 156, "HUMAN-IN-THE-LOOP")
    d.text((110, 196), "Setiap keputusan tercatat",
           font=mont(58, "Bold"), fill=NAVY, anchor="lt")
    d.text((110, 276), "Tidak ada perpindahan modalitas tanpa persetujuan pengguna",
           font=poppins(26), fill=MUTED, anchor="lt")

    p = ease_out((t - 0.5) / 1.5)
    n = int(round(18 * p))
    d.text((110, 360), f"{n}/18", font=mont(300, "Bold"), fill=NAVY, anchor="lt")
    d.text((110, 606), "keputusan tercatat",
           font=poppins(34, "semibold"), fill=INK, anchor="lt")
    d.text((110, 660), "13 diterima  ·  5 ditolak dengan sengaja",
           font=poppins(24), fill=MUTED, anchor="lt")
    chip(d, 110, 716, "evaluation_log · 18 baris", fg=NAVY, bg=SOFT)

    # kartu grid 18 titik
    d.rounded_rectangle((1100, 318, 1760, 700), radius=24, fill=WHITE, outline=LINE, width=2)
    d.text((1130, 340), "18 keputusan", font=poppins(20, "semibold"),
           fill=MUTED, anchor="lt")
    d.text((1730, 340), "6 × 3", font=poppins(20), fill=PALE, anchor="rt")

    start_x, start_y, gap = 1170, 420, 96
    for i in range(18):
        col, row = i % 6, i // 6
        cx, cy = start_x + col * gap, start_y + row * gap
        if i < n:
            d.ellipse((cx - 27, cy - 27, cx + 27, cy + 27), fill=NAVY)
            check(d, cx, cy, 22, width=4)
        else:
            d.ellipse((cx - 27, cy - 27, cx + 27, cy + 27), fill=SOFT)
    d.text((1730, 672), "tanpa switching otonom", font=poppins(18),
           fill=MUTED, anchor="rt")
    return L


def scene_c(t: float) -> Image.Image:
    """Latensi /recommend."""
    L = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(L)

    kicker(d, 110, 156, "LATENSI")
    d.text((110, 196), "Waktu rekomendasi",
           font=mont(58, "Bold"), fill=NAVY, anchor="lt")
    d.text((110, 276), "Diukur dari klien pada 18 skenario",
           font=poppins(26), fill=MUTED, anchor="lt")

    p = ease_out((t - 0.4) / 1.4)
    val = 11.96 * p
    big = num_id(val, 2) + " dtk"
    d.text((110, 368), big, font=mont(210, "Bold"), fill=NAVY, anchor="lt")
    d.text((110, 620), "rata-rata /recommend",
           font=poppins(34, "semibold"), fill=INK, anchor="lt")
    d.text((110, 676), "median 11,72 dtk  ·  p95 17,14 dtk  ·  maks 19,96 dtk",
           font=poppins(23), fill=MUTED, anchor="lt")

    d.rounded_rectangle((1120, 330, 1780, 760), radius=24, fill=WHITE,
                        outline=LINE, width=2)
    d.text((1150, 352), "SEBARAN WAKTU (DETIK)", font=poppins(18, "semibold"),
           fill=MUTED, anchor="lt")

    rows = [("median", 11.72, BLUE), ("p95", 17.14, (126, 170, 222)),
            ("maks", 19.96, (190, 210, 232))]
    maxv = 20.0
    y = 410
    for label, v, col in rows:
        d.text((1150, y), label, font=poppins(22, "semibold"), fill=INK, anchor="lt")
        d.text((1720, y), num_id(v, 2), font=poppins(22, "semibold"),
               fill=NAVY, anchor="rt")
        d.rounded_rectangle((1150, y + 38, 1720, y + 66), radius=14, fill=SOFT)
        bw = (1720 - 1150) * (v / maxv) * p
        if bw > 2:
            d.rounded_rectangle((1150, y + 38, 1150 + bw, y + 66), radius=14, fill=col)
        y += 104
    return L


def scene_d(t: float) -> Image.Image:
    """Perbandingan baseline statis."""
    L = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(L)

    kicker(d, 110, 156, "PEMBANDING")
    d.text((110, 196), "Dibanding sistem statis",
           font=mont(58, "Bold"), fill=NAVY, anchor="lt")
    d.text((110, 276), "Akurasi modalitas pada 15 skenario berlabel yang sama",
           font=poppins(26), fill=MUTED, anchor="lt")
    d.rounded_rectangle((1570, 200, 1770, 244), radius=22, fill=(255, 243, 214))
    d.text((1670, 222), "in-sample", font=poppins(19, "semibold"),
           fill=NAVY, anchor="mm")

    bars = [
        ("Tanpa switch (pertahankan mode)", 13.3, (201, 214, 228)),
        ("Satu modalitas saja", 33.3, (157, 194, 232)),
        ("DISIAI (adaptif)", 100.0, NAVY),
    ]
    x0, x1 = 610, 1570
    y = 392
    for i, (label, pct, col) in enumerate(bars):
        bold = "semibold" if i == 2 else "regular"
        col_txt = NAVY if i == 2 else INK
        d.text((110, y + 24), label, font=poppins(24, bold), fill=col_txt, anchor="lt")
        d.rounded_rectangle((x0, y, x1, y + 54), radius=27, fill=SOFT)
        p = ease_out((t - 0.5 - i * 0.22) / 1.1)
        bw = (x1 - x0) * (pct / 100) * p
        if bw > 2:
            d.rounded_rectangle((x0, y, x0 + bw, y + 54), radius=27, fill=col)
        d.text((1740, y + 27), num_id(pct * p, 1) + "%", font=poppins(27, "semibold"),
               fill=NAVY, anchor="rm")
        y += 140

    d.text((110, 842),
           "Sistem statis tidak memanggil engine, sehingga tidak punya latensi rekomendasi.",
           font=poppins(20), fill=MUTED, anchor="lt")
    return L


def _image_card(d: ImageDraw.ImageDraw, img: Image.Image, box, radius=16, pad=8):
    x0, y0, x1, y1 = box
    d.rounded_rectangle((x0, y0, x1, y1), radius=radius, fill=WHITE,
                        outline=LINE, width=2)
    inner = img.copy()
    iw, ih = x1 - x0 - 2 * pad, y1 - y0 - 2 * pad
    inner.thumbnail((iw, ih), Image.LANCZOS)
    px = x0 + pad + (iw - inner.width) // 2
    py = y0 + pad + (ih - inner.height) // 2
    return inner, (px, py)


def scene_e(t: float) -> Image.Image:
    """Potongan poster + tangkapan layar prototipe + catatan in-sample."""
    L = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(L)

    kicker(d, 110, 156, "CATATAN")
    d.text((110, 196), "Angka awal, bukan generalisasi",
           font=mont(58, "Bold"), fill=NAVY, anchor="lt")
    d.text((110, 276), "Evaluasi masih in-sample; usability testing belum dijalankan.",
           font=poppins(26), fill=MUTED, anchor="lt")

    # poster A4
    poster = Image.open(POSTER).convert("RGBA")
    d.rounded_rectangle((108, 318, 572, 950), radius=20, fill=WHITE,
                        outline=LINE, width=2)
    poster.thumbnail((440, 608), Image.LANCZOS)
    L.alpha_composite(poster, (120, 330))

    # tiga tangkapan layar
    shots = [("ui-voice.png", "Voice"), ("ui-avatar.png", "Avatar"),
             ("ui-text.png", "Teks")]
    x = 648
    for fn, label in shots:
        img = Image.open(ASSETS / fn).convert("RGBA")
        card = (x, 336, x + 316, 600)
        inner, pos = _image_card(d, img, card)
        L.alpha_composite(inner, pos)
        d.text((x + 158, 616), label, font=poppins(18, "semibold"),
               fill=NAVY, anchor="mt")
        x += 344

    d.text((648, 656), "Tangkapan layar prototipe · percakapan sintetis",
           font=poppins(19), fill=MUTED, anchor="lt")

    bullets = [
        "15 skenario berlabel — masih in-sample",
        "Usability testing dengan pengguna belum dijalankan",
    ]
    y = 726
    for b in bullets:
        d.ellipse((650, y + 9, 662, y + 21), fill=ORANGE)
        d.text((678, y), b, font=poppins(23), fill=INK, anchor="lt")
        y += 48
    return L


SCENES = [scene_a, scene_b, scene_c, scene_d, scene_e]


def scene_at(i: int, t: float) -> Image.Image:
    layer = SCENES[i](t)
    # animasi masuk: konten naik sedikit
    off = int(round(18 * (1 - ease_out(t / 0.55))))
    if off:
        shifted = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        shifted.paste(layer, (0, off))
        layer = shifted
    return layer


def with_alpha(img: Image.Image, k: float) -> Image.Image:
    out = img.copy()
    a = out.getchannel("A").point(lambda v: int(v * k))
    out.putalpha(a)
    return out


def frame_at(t: float, base: Image.Image) -> Image.Image:
    img = base.copy()
    i = 0
    for j, s in enumerate(SCENE_AT):
        if t >= s:
            i = j
    if i > 0 and t - SCENE_AT[i] < XFADE:
        k = ease_io((t - SCENE_AT[i]) / XFADE)
        prev = scene_at(i - 1, SCENE_AT[i] - SCENE_AT[i - 1])
        img = Image.alpha_composite(img, with_alpha(prev, 1 - k))
        img = Image.alpha_composite(img, with_alpha(scene_at(i, t - SCENE_AT[i]), k))
    else:
        k = 1.0 if i > 0 else clamp(t / 0.5)
        img = Image.alpha_composite(img, with_alpha(scene_at(i, t - SCENE_AT[i]), k))
    draw_progress(img, t)
    return img.convert("RGB")


# ---------------------------------------------------------------- audio
def ffmpeg_exe() -> str:
    import imageio_ffmpeg

    return imageio_ffmpeg.get_ffmpeg_exe()


def tts_line(text: str, out_mp3: Path) -> None:
    import edge_tts

    async def run():
        com = edge_tts.Communicate(text, VOICE, rate=RATE)
        await com.save(str(out_mp3))

    asyncio.run(run())


def decode_mp3(path: Path, sr: int = 48000) -> np.ndarray:
    p = subprocess.run(
        [ffmpeg_exe(), "-v", "error", "-i", str(path), "-f", "s16le",
         "-ac", "1", "-ar", str(sr), "-"],
        capture_output=True, check=True,
    )
    return np.frombuffer(p.stdout, dtype=np.int16).astype(np.float32) / 32768.0


def pad_track(n: int, sr: int = 48000) -> np.ndarray:
    """Pad akor lembut, sangat pelan, sebagai pengisi jeda narasi."""
    chords = [
        [130.81, 164.81, 196.00, 246.94],   # Cmaj7
        [110.00, 130.81, 164.81, 196.00],   # Am7
        [87.31, 110.00, 130.81, 164.81],    # Fmaj7
        [98.00, 123.47, 146.83, 196.00],    # G
    ]
    t = np.arange(n) / sr
    seg = DUR / len(chords)
    fade = 1.6
    out = np.zeros(n, dtype=np.float32)
    for i, chord in enumerate(chords):
        start, end = i * seg, (i + 1) * seg
        # amplop raised-cosine; akor bersebelahan bertumpang tindih 1,6 dtk
        u = np.clip((t - (start - fade / 2)) / fade, 0, 1)
        v = np.clip((t - (end - fade / 2)) / fade, 0, 1)
        u = u * u * (3 - 2 * u)
        v = v * v * (3 - 2 * v)
        env = u * (1 - v)
        for f0 in chord:
            for k, amp in ((1, 1.0), (2, 0.22), (3, 0.08)):
                out += env * amp * np.sin(2 * math.pi * f0 * k * t + 0.7 * i)
    out /= max(1e-6, np.max(np.abs(out)))
    out *= 0.055
    out *= 0.9 + 0.1 * np.sin(2 * math.pi * 0.07 * t)
    # fade masuk/keluar
    fi, fo = int(1.0 * sr), int(1.2 * sr)
    out[:fi] *= np.linspace(0, 1, fi)
    out[-fo:] *= np.linspace(1, 0, fo)
    return out


def build_audio(out_wav: Path, work: Path) -> list[float]:
    sr = 48000
    n = int(DUR * sr)
    mix = pad_track(n, sr)
    durations = []
    for i, text in enumerate(NARRATION, 1):
        h = hashlib.md5(text.encode("utf-8")).hexdigest()[:10]
        mp3 = work / f"line{i}-{h}.mp3"
        if not mp3.exists() or mp3.stat().st_size < 1000:
            tts_line(text, mp3)
        data = decode_mp3(mp3, sr)
        durations.append(len(data) / sr)
        start = int(VOICE_AT[i - 1] * sr)
        end = min(n, start + len(data))
        mix[start:end] += data[: end - start]

    peak = float(np.max(np.abs(mix))) or 1.0
    mix *= 0.89 / peak
    pcm = np.clip(mix * 32767, -32768, 32767).astype(np.int16)
    stereo = np.column_stack([pcm, pcm])
    with wave.open(str(out_wav), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(stereo.tobytes())
    return durations


# ---------------------------------------------------------------- render
def render_video(out_mp4: Path) -> None:
    base = decorative_base()
    draw_header_footer(base)

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ffmpeg_exe(), "-y", "-v", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
        "-i", "-", "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "19",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    try:
        for i in range(N_FRAMES):
            frame = frame_at(i / FPS, base)
            proc.stdin.write(frame.tobytes())
            if i % 90 == 0:
                print(f"  frame {i}/{N_FRAMES}", flush=True)
    finally:
        proc.stdin.close()
        proc.wait()
    if proc.returncode != 0:
        raise RuntimeError("ffmpeg gagal merender video")


def mux(voice_mp4: Path, video: Path, audio: Path) -> None:
    subprocess.run(
        [ffmpeg_exe(), "-y", "-v", "error", "-i", str(video), "-i", str(audio),
         "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest",
         "-movflags", "+faststart", str(voice_mp4)],
        check=True,
    )


def contact_sheet(out_png: Path) -> None:
    base = decorative_base()
    draw_header_footer(base)
    times = [1.2, 4.8, 9.4, 13.8, 19.8, 27.0]
    tw, th = 620, 349
    sheet = Image.new("RGB", (3 * tw + 40, 2 * th + 30), BG)
    for i, t in enumerate(times):
        im = frame_at(t, base).resize((tw, th), Image.LANCZOS)
        sheet.paste(im, (10 + (i % 3) * (tw + 10), 10 + (i // 3) * (th + 10)))
    sheet.save(out_png, optimize=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out-dir", type=Path, default=DEMO)
    ap.add_argument("--no-voice", action="store_true",
                    help="lewati TTS, hanya buat versi tanpa audio")
    args = ap.parse_args()

    out_dir = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    voiced = out_dir / "results-segment-2m05-2m35.mp4"
    silent = out_dir / "results-segment-2m05-2m35-silent.mp4"
    preview = out_dir / "results-segment-preview.png"

    work = Path(os.environ.get("LOCALAPPDATA", tempfile.gettempdir())) / "Temp" / "opencode" / "results-clip"
    work.mkdir(parents=True, exist_ok=True)

    print("1/4 render video (tanpa audio) ...", flush=True)
    master = work / "master.mp4"
    render_video(master)
    shutil.copyfile(master, silent)
    print(f"OK (silent): {silent}")

    print("2/4 contact sheet ...", flush=True)
    contact_sheet(preview)
    print(f"OK (preview): {preview}")

    if args.no_voice:
        return

    print("3/4 sintesis narasi ...", flush=True)
    try:
        wav = work / "mix.wav"
        durations = build_audio(wav, work)
        for i, d in enumerate(durations, 1):
            print(f"  kalimat {i}: {d:.2f} dtk", flush=True)
        print("4/4 mux audio ...", flush=True)
        mux(voiced, master, wav)
    except Exception as exc:  # TTS butuh internet; versi silent tetap ada
        print(f"PERINGATAN: narasi gagal ({exc}); hanya versi silent yang dibuat.")
        return
    print(f"OK: {voiced}")


if __name__ == "__main__":
    main()
