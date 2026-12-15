"""
Step 2: Generate a 1080x1920 vertical video with TTS voiceover and burned-in captions.
Reads output/script.json, writes output/final_video.mp4.

Dependencies: moviepy, gTTS, Pillow, numpy
"""

import json
import logging
import math
import os
import sys
import textwrap
from pathlib import Path

import numpy as np
from gtts import gTTS
from moviepy.editor import (
    AudioFileClip,
    ColorClip,
    CompositeVideoClip,
    ImageClip,
    concatenate_videoclips,
)
from PIL import Image, ImageDraw, ImageFont

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

W, H = 1080, 1920
FPS = 30
BG_COLOR = (10, 10, 20)       # near-black background
ACCENT_COLOR = (0, 200, 150)  # teal accent
TEXT_COLOR = (255, 255, 255)
HOOK_COLOR = (255, 220, 50)   # gold for hook line
FONT_SIZE_HOOK = 72
FONT_SIZE_BODY = 52
FONT_SIZE_CTA = 46
LINE_SPACING = 1.3
CAPTION_BOX_ALPHA = 180       # caption background transparency


def load_script(path: str = "output/script.json") -> dict:
    if not os.path.exists(path):
        log.error(f"script.json not found at {path}. Run generate_script.py first.")
        sys.exit(1)
    with open(path) as f:
        return json.load(f)


def try_load_font(size: int) -> ImageFont.FreeTypeFont:
    """Try system fonts; fall back to PIL default."""
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/ubuntu/Ubuntu-B.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def make_text_image(
    text: str,
    font_size: int,
    color: tuple,
    max_width: int = W - 80,
    align: str = "center",
) -> np.ndarray:
    """Render wrapped text onto a transparent RGBA image. Returns numpy array."""
    font = try_load_font(font_size)
    wrapped = textwrap.fill(text, width=max(10, max_width // (font_size // 2)))

    # Measure total size
    dummy = Image.new("RGBA", (1, 1))
    draw = ImageDraw.Draw(dummy)
    bbox = draw.multiline_textbbox((0, 0), wrapped, font=font, spacing=int(font_size * (LINE_SPACING - 1)))
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]

    img = Image.new("RGBA", (tw + 20, th + 20), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.multiline_text(
        (10, 10),
        wrapped,
        font=font,
        fill=(*color, 255),
        align=align,
        spacing=int(font_size * (LINE_SPACING - 1)),
    )
    return np.array(img)


def make_slide_frame(
    text: str,
    font_size: int,
    text_color: tuple,
    bg_color: tuple = BG_COLOR,
    niche: str = "",
    show_brand: bool = True,
) -> np.ndarray:
    """Render a full 1080x1920 frame as numpy array (RGB)."""
    img = Image.new("RGB", (W, H), bg_color)
    draw = ImageDraw.Draw(img)

    # Gradient-like top bar
    for y in range(80):
        alpha_ratio = y / 80
        r = int(ACCENT_COLOR[0] * (1 - alpha_ratio) + bg_color[0] * alpha_ratio)
        g = int(ACCENT_COLOR[1] * (1 - alpha_ratio) + bg_color[1] * alpha_ratio)
        b = int(ACCENT_COLOR[2] * (1 - alpha_ratio) + bg_color[2] * alpha_ratio)
        draw.line([(0, y), (W, y)], fill=(r, g, b))

    # Brand watermark
    if show_brand:
        brand_font = try_load_font(32)
        brand_text = "Future of Work & Money"
        draw.text((40, 24), brand_text, font=brand_font, fill=(255, 255, 255, 220))

    # Niche pill
    if niche:
        niche_font = try_load_font(28)
        niche_short = niche[:30]
        niche_bbox = draw.textbbox((0, 0), niche_short, font=niche_font)
        nw = niche_bbox[2] - niche_bbox[0] + 24
        draw.rounded_rectangle([W - nw - 20, 18, W - 20, 56], radius=12, fill=ACCENT_COLOR)
        draw.text((W - nw - 8, 22), niche_short, font=niche_font, fill=(10, 10, 20))

    # Main text centered vertically
    text_img_arr = make_text_image(text, font_size, text_color)
    text_img = Image.fromarray(text_img_arr, "RGBA")
    tx = max(0, (W - text_img.width) // 2)
    ty = max(100, (H - text_img.height) // 2)
    img.paste(text_img, (tx, ty), text_img)

    # Bottom accent bar
    draw.rectangle([(0, H - 6), (W, H)], fill=ACCENT_COLOR)

    return np.array(img)


def build_slide_clip(text: str, duration: float, font_size: int, text_color: tuple, niche: str = "") -> ColorClip:
    frame = make_slide_frame(text, font_size, text_color, niche=niche)
    clip = ImageClip(frame).set_duration(duration).set_fps(FPS)
    return clip


def generate_tts(text: str, path: str) -> None:
    """Generate MP3 voiceover via gTTS."""
    tts = gTTS(text=text, lang="en", slow=False)
    tts.save(path)
    log.info(f"TTS saved: {path}")


def estimate_duration(text: str, wpm: int = 150) -> float:
    """Rough duration in seconds for spoken text."""
    words = len(text.split())
    return max(2.0, (words / wpm) * 60 + 0.5)


def make_caption_overlay(text: str, video_width: int = W) -> np.ndarray:
    """Return an RGBA image with caption text on a semi-transparent bar."""
    font_size = 44
    font = try_load_font(font_size)
    wrapped = textwrap.fill(text, width=28)

    dummy = Image.new("RGBA", (1, 1))
    draw = ImageDraw.Draw(dummy)
    bbox = draw.multiline_textbbox((0, 0), wrapped, font=font, spacing=8)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]

    bar_h = th + 40
    img = Image.new("RGBA", (video_width, bar_h), (0, 0, 0, CAPTION_BOX_ALPHA))
    draw = ImageDraw.Draw(img)
    tx = (video_width - tw) // 2
    draw.multiline_text((tx, 20), wrapped, font=font, fill=(255, 255, 255, 255), align="center", spacing=8)
    return np.array(img)


def build_video(script: dict, output_path: str = "output/final_video.mp4") -> None:
    Path("output").mkdir(exist_ok=True)
    niche = script.get("niche", "")
    hook = script["hook"]
    body_lines = script["body_lines"]
    cta = script["cta"]

    # --- Build voiceover script text ---
    spoken_parts = [hook] + body_lines + [cta]
    full_spoken = " ".join(spoken_parts)

    # Generate TTS audio
    tts_path = "output/voiceover.mp3"
    generate_tts(full_spoken, tts_path)
    audio_clip = AudioFileClip(tts_path)
    total_audio_duration = audio_clip.duration

    # Allocate time per section proportionally by word count
    all_texts = [hook] + body_lines + [cta]
    word_counts = [len(t.split()) for t in all_texts]
    total_words = sum(word_counts)
    durations = [(wc / total_words) * total_audio_duration for wc in word_counts]
    durations = [max(d, 1.5) for d in durations]

    # Build slide clips
    slides = []

    # Hook slide
    slides.append(build_slide_clip(hook, durations[0], FONT_SIZE_HOOK, HOOK_COLOR, niche=niche))

    # Body slides
    for i, line in enumerate(body_lines):
        idx = i + 1
        dur = durations[idx] if idx < len(durations) else 2.5
        slides.append(build_slide_clip(f"✓ {line}", dur, FONT_SIZE_BODY, TEXT_COLOR, niche=niche))

    # CTA slide
    slides.append(build_slide_clip(cta, durations[-1], FONT_SIZE_CTA, ACCENT_COLOR, niche=niche))

    # Concatenate slides
    video = concatenate_videoclips(slides, method="compose")

    # Attach audio
    if audio_clip.duration > video.duration:
        audio_clip = audio_clip.subclip(0, video.duration)
    elif audio_clip.duration < video.duration:
        video = video.subclip(0, audio_clip.duration)

    final = video.set_audio(audio_clip)

    log.info(f"Rendering {output_path} ({W}x{H}, {final.duration:.1f}s) ...")
    final.write_videofile(
        output_path,
        fps=FPS,
        codec="libx264",
        audio_codec="aac",
        preset="fast",
        threads=2,
        logger=None,
    )
    log.info(f"Video saved: {output_path}")

    audio_clip.close()
    final.close()


def main():
    script = load_script()
    build_video(script)


if __name__ == "__main__":
    main()
