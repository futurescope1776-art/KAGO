"""
Generate a 1080x1920 vertical YouTube Short with voiceover and captions.

Pipeline:
  1. Load output/script.json
  2. Generate voiceover MP3 via OpenAI TTS
  3. Build a styled background + caption overlay with FFmpeg
  4. Save output/final_video.mp4
"""

import json
import logging
import os
import subprocess
import sys
from pathlib import Path

from openai import OpenAI

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

VIDEO_W, VIDEO_H = 1080, 1920
FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/ubuntu/Ubuntu-B.ttf",
]


def find_font() -> str | None:
    for path in FONT_CANDIDATES:
        if Path(path).exists():
            log.info("Using font: %s", path)
            return path
    log.warning("No bold font found in known paths; FFmpeg will use its default")
    return None


def ffmpeg_escape(text: str) -> str:
    """Escape text for FFmpeg drawtext filter."""
    return (
        text.replace("\\", "\\\\")
        .replace("'", "’")   # smart apostrophe avoids shell quoting issues
        .replace(":", "\\:")
        .replace("%", "\\%")
        .replace("[", "\\[")
        .replace("]", "\\]")
        .replace(",", "\\,")
    )


def get_audio_duration(path: str) -> float:
    result = subprocess.run(
        [
            "ffprobe", "-v", "quiet",
            "-print_format", "json",
            "-show_format", path,
        ],
        capture_output=True, text=True, check=True,
    )
    return float(json.loads(result.stdout)["format"]["duration"])


def generate_voiceover(script_text: str, out_path: str, client: OpenAI) -> None:
    log.info("Generating voiceover (%d words)…", len(script_text.split()))
    response = client.audio.speech.create(
        model="tts-1",
        voice="onyx",
        input=script_text,
        speed=1.05,
    )
    response.stream_to_file(out_path)
    log.info("Voiceover saved → %s", out_path)


def build_caption_segments(script: str, duration: float, words_per_line: int = 5) -> list[dict]:
    """Split script into short caption lines timed across the full duration."""
    words = script.split()
    lines: list[str] = []
    for i in range(0, len(words), words_per_line):
        lines.append(" ".join(words[i : i + words_per_line]))

    if not lines:
        return []

    # Reserve 1.5 s at the end for the brand tag
    usable = max(duration - 1.5, duration * 0.9)
    secs_per = usable / len(lines)

    segments = []
    for i, line in enumerate(lines):
        segments.append(
            {"text": line, "start": i * secs_per, "end": (i + 1) * secs_per}
        )
    return segments


def build_video_filter(
    title: str,
    segments: list[dict],
    duration: float,
    accent: str,
    font: str | None,
) -> str:
    """Build the FFmpeg -vf filtergraph string."""

    def dt(text, fontsize, color, x, y, start=None, end=None, box=False, alpha=1.0):
        esc = ffmpeg_escape(text)
        f = f"drawtext=text='{esc}':fontsize={fontsize}:fontcolor={color}@{alpha}:x={x}:y={y}"
        if font:
            f += f":fontfile='{font}'"
        if box:
            f += ":box=1:boxcolor=black@0.65:boxborderw=16"
        if start is not None and end is not None:
            f += f":enable='between(t,{start:.3f},{end:.3f})'"
        return f

    filters: list[str] = []

    # --- Top bar: niche / channel brand ---
    filters.append(
        dt(
            "FUTURE OF WORK + MONEY",
            fontsize=38,
            color="white",
            x="(w-text_w)/2",
            y="90",
            alpha=0.9,
        )
    )

    # --- Title (shown for first 3 s) ---
    short_title = title.replace(" #Shorts", "").strip()
    if len(short_title) > 55:
        short_title = short_title[:52] + "…"
    filters.append(
        dt(
            short_title,
            fontsize=52,
            color=accent,
            x="(w-text_w)/2",
            y="200",
            start=0,
            end=3.0,
            box=True,
        )
    )

    # --- Caption segments in the vertical centre ---
    for seg in segments:
        filters.append(
            dt(
                seg["text"],
                fontsize=64,
                color="white",
                x="(w-text_w)/2",
                y="(h-text_h)/2+80",
                start=seg["start"],
                end=seg["end"],
                box=True,
            )
        )

    # --- Bottom bar: follow CTA shown for last 3 s ---
    cta_start = max(0.0, duration - 3.5)
    filters.append(
        dt(
            "Follow for daily tips ↓",
            fontsize=44,
            color=accent,
            x="(w-text_w)/2",
            y=f"{VIDEO_H - 160}",
            start=cta_start,
            end=duration,
            box=True,
        )
    )

    return ",".join(filters)


def render_video(
    audio_path: str,
    out_path: str,
    vf: str,
    bg_color: str,
    duration: float,
) -> None:
    cmd = [
        "ffmpeg", "-y",
        # Background: solid colour for the niche theme
        "-f", "lavfi",
        "-i", f"color=c={bg_color}:s={VIDEO_W}x{VIDEO_H}:d={duration + 0.5}",
        # Voiceover
        "-i", audio_path,
        "-vf", vf,
        "-c:v", "libx264", "-preset", "fast", "-crf", "22",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k",
        "-shortest",
        "-movflags", "+faststart",
        out_path,
    ]
    log.info("Rendering video with FFmpeg…")
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        log.error("FFmpeg stderr:\n%s", result.stderr[-3000:])
        sys.exit(1)
    size_mb = Path(out_path).stat().st_size / 1_048_576
    log.info("Video saved → %s (%.1f MB)", out_path, size_mb)


def main() -> None:
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        log.error("OPENAI_API_KEY environment variable not set")
        sys.exit(1)

    script_path = "output/script.json"
    if not Path(script_path).exists():
        log.error("%s not found — run generate_script.py first", script_path)
        sys.exit(1)

    with open(script_path) as f:
        script = json.load(f)

    os.makedirs("output", exist_ok=True)

    client = OpenAI(api_key=api_key)
    audio_path = "output/voiceover.mp3"
    generate_voiceover(script["script"], audio_path, client)

    duration = get_audio_duration(audio_path)
    log.info("Audio duration: %.1f s", duration)

    segments = build_caption_segments(script["script"], duration, words_per_line=5)
    font = find_font()
    accent = script.get("accent_color", "gold")
    bg_color = script.get("bg_color", "0x0d0d2b")

    vf = build_video_filter(
        title=script.get("title", "Future of Work and Money #Shorts"),
        segments=segments,
        duration=duration,
        accent=accent,
        font=font,
    )

    render_video(
        audio_path=audio_path,
        out_path="output/final_video.mp4",
        vf=vf,
        bg_color=bg_color,
        duration=duration,
    )


if __name__ == "__main__":
    main()
