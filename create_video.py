import os
import sys
import json
import logging
import textwrap
import tempfile
import requests
import numpy as np
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

VIDEO_W, VIDEO_H = 1080, 1920
FONT_SIZE = 56
CAPTION_LINE_WIDTH = 28  # chars per line


# ---------------------------------------------------------------------------
# Keyword mapping for Pexels search
# ---------------------------------------------------------------------------
NICHE_KEYWORDS = {
    "Personal Finance for 20s and 30s": ["money", "savings", "investment", "wealth"],
    "AI Tools for Side Hustles": ["technology laptop", "ai digital", "computer work", "smartphone"],
    "Productivity Systems": ["productivity planning", "notebook desk", "organized work", "focus"],
    "Career Growth and Interview Skills": ["business professional", "interview office", "career success", "meeting"],
    "Budget Tech and Digital Tools": ["smartphone technology", "tech gadget", "digital tools", "computer"],
}


# ---------------------------------------------------------------------------
# TTS
# ---------------------------------------------------------------------------
def generate_tts(text: str, out_path: str) -> float:
    """Generate TTS audio. Returns duration in seconds."""
    elevenlabs_key = os.environ.get("ELEVENLABS_API_KEY")

    if elevenlabs_key:
        return _elevenlabs_tts(text, out_path, elevenlabs_key)
    return _gtts(text, out_path)


def _gtts(text: str, out_path: str) -> float:
    from gtts import gTTS
    tts = gTTS(text=text, lang="en", slow=False)
    tts.save(out_path)
    logger.info(f"gTTS audio saved to {out_path}")
    return _mp3_duration(out_path)


def _elevenlabs_tts(text: str, out_path: str, api_key: str) -> float:
    voice_id = "21m00Tcm4TlvDq8ikWAM"  # Rachel — clear, natural
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
    headers = {"xi-api-key": api_key, "Content-Type": "application/json"}
    body = {
        "text": text,
        "model_id": "eleven_monolingual_v1",
        "voice_settings": {"stability": 0.5, "similarity_boost": 0.75},
    }
    r = requests.post(url, json=body, headers=headers, timeout=60)
    if r.status_code != 200:
        logger.warning(f"ElevenLabs failed ({r.status_code}), falling back to gTTS")
        return _gtts(text, out_path)
    with open(out_path, "wb") as f:
        f.write(r.content)
    logger.info(f"ElevenLabs TTS saved to {out_path}")
    return _mp3_duration(out_path)


def _mp3_duration(path: str) -> float:
    try:
        from mutagen.mp3 import MP3
        return MP3(path).info.length
    except Exception:
        pass
    # Fallback: estimate from file size (128kbps)
    size = os.path.getsize(path)
    duration = size / (128 * 1024 / 8)
    logger.info(f"Estimated audio duration: {duration:.1f}s")
    return max(duration, 25.0)


# ---------------------------------------------------------------------------
# Pexels video download
# ---------------------------------------------------------------------------
def fetch_pexels_clips(niche: str, target_duration: float) -> list:
    api_key = os.environ.get("PEXELS_API_KEY")
    if not api_key:
        logger.warning("PEXELS_API_KEY not set — using blank background")
        return []

    keywords = NICHE_KEYWORDS.get(niche, ["business technology"])
    clips = []
    total_duration = 0.0
    seen_ids = set()

    for keyword in keywords:
        if total_duration >= target_duration:
            break
        try:
            resp = requests.get(
                "https://api.pexels.com/videos/search",
                headers={"Authorization": api_key},
                params={"query": keyword, "orientation": "portrait", "size": "medium", "per_page": 5},
                timeout=20,
            )
            resp.raise_for_status()
            videos = resp.json().get("videos", [])
        except Exception as e:
            logger.warning(f"Pexels search failed for '{keyword}': {e}")
            continue

        for video in videos:
            if total_duration >= target_duration:
                break
            vid_id = video.get("id")
            if vid_id in seen_ids:
                continue
            seen_ids.add(vid_id)

            # Pick best portrait file (height >= width)
            best = _pick_video_file(video.get("video_files", []))
            if not best:
                continue

            clip_path = _download_clip(best["link"], vid_id)
            if not clip_path:
                continue

            clip_dur = _clip_duration(clip_path)
            clips.append({"path": clip_path, "duration": clip_dur})
            total_duration += clip_dur
            logger.info(f"Downloaded clip {vid_id} ({clip_dur:.1f}s), total: {total_duration:.1f}s")

    return clips


def _pick_video_file(files: list) -> dict | None:
    portrait = [f for f in files if f.get("height", 0) >= f.get("width", 1) and f.get("file_type") == "video/mp4"]
    if portrait:
        return max(portrait, key=lambda f: f.get("height", 0))
    # Fallback: pick lowest-res mp4 (will be cropped)
    mp4s = [f for f in files if f.get("file_type") == "video/mp4"]
    if mp4s:
        return min(mp4s, key=lambda f: f.get("height", 9999))
    return None


def _download_clip(url: str, vid_id: int) -> str | None:
    os.makedirs("output/clips", exist_ok=True)
    path = f"output/clips/clip_{vid_id}.mp4"
    try:
        with requests.get(url, stream=True, timeout=60) as r:
            r.raise_for_status()
            with open(path, "wb") as f:
                for chunk in r.iter_content(chunk_size=8192):
                    f.write(chunk)
        return path
    except Exception as e:
        logger.warning(f"Failed to download clip {vid_id}: {e}")
        return None


def _clip_duration(path: str) -> float:
    try:
        from moviepy.editor import VideoFileClip
        with VideoFileClip(path) as c:
            return c.duration
    except Exception:
        return 8.0


# ---------------------------------------------------------------------------
# Caption frame generator
# ---------------------------------------------------------------------------
def _load_font(size: int) -> ImageFont.FreeTypeFont:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/ubuntu/Ubuntu-B.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def make_caption_frame(text: str, w: int, h: int) -> np.ndarray:
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    font = _load_font(FONT_SIZE)

    lines = textwrap.wrap(text, width=CAPTION_LINE_WIDTH)
    line_h = FONT_SIZE + 12
    block_h = len(lines) * line_h + 20
    y_start = h - block_h - 120  # above brand bar

    # Semi-transparent background pill
    draw.rectangle([(30, y_start - 10), (w - 30, y_start + block_h)], fill=(0, 0, 0, 180))

    for i, line in enumerate(lines):
        bbox = draw.textbbox((0, 0), line, font=font)
        x = (w - (bbox[2] - bbox[0])) // 2
        y = y_start + i * line_h
        # Drop shadow
        draw.text((x + 2, y + 2), line, font=font, fill=(0, 0, 0, 200))
        draw.text((x, y), line, font=font, fill="white")

    # Brand bar at bottom
    brand_font = _load_font(32)
    brand = "Future of Work and Money"
    bbbox = draw.textbbox((0, 0), brand, font=brand_font)
    bx = (w - (bbbox[2] - bbbox[0])) // 2
    draw.rectangle([(0, h - 90), (w, h)], fill=(10, 10, 10, 220))
    draw.text((bx, h - 65), brand, font=brand_font, fill=(255, 215, 0))  # gold

    return np.array(img)


# ---------------------------------------------------------------------------
# Video assembly
# ---------------------------------------------------------------------------
def build_video(clips: list, audio_path: str, audio_duration: float, script: dict):
    from moviepy.editor import (
        VideoFileClip, AudioFileClip, ImageClip, ColorClip,
        CompositeVideoClip, concatenate_videoclips,
    )

    voiceover_text = script.get("voiceover_text", "")
    total_dur = audio_duration + 0.5  # slight tail

    # Build background video track
    if clips:
        processed = []
        accumulated = 0.0
        for clip_info in clips:
            remaining = total_dur - accumulated
            if remaining <= 0:
                break
            try:
                vc = VideoFileClip(clip_info["path"]).without_audio()
                # Crop/resize to 1080x1920
                vc = _fit_to_portrait(vc)
                use_dur = min(vc.duration, remaining)
                vc = vc.subclip(0, use_dur)
                processed.append(vc)
                accumulated += use_dur
            except Exception as e:
                logger.warning(f"Skipping clip {clip_info['path']}: {e}")

        if processed:
            if accumulated < total_dur:
                # Loop last clip to fill remaining time
                last = processed[-1]
                extra = total_dur - accumulated
                loops = int(extra / last.duration) + 1
                from moviepy.editor import concatenate_videoclips as cc
                filler = cc([last] * loops).subclip(0, extra)
                processed.append(filler)
            bg = concatenate_videoclips(processed, method="compose")
        else:
            bg = ColorClip(size=(VIDEO_W, VIDEO_H), color=(15, 15, 30), duration=total_dur)
    else:
        bg = ColorClip(size=(VIDEO_W, VIDEO_H), color=(15, 15, 30), duration=total_dur)

    bg = bg.set_duration(total_dur).resize((VIDEO_W, VIDEO_H))

    # Build caption overlay clips (split text into ~5-word chunks, stagger timing)
    words = voiceover_text.split()
    chunk_size = 5
    chunks = [" ".join(words[i:i + chunk_size]) for i in range(0, len(words), chunk_size)]
    chunk_dur = audio_duration / max(len(chunks), 1)

    caption_clips = []
    for idx, chunk in enumerate(chunks):
        frame = make_caption_frame(chunk, VIDEO_W, VIDEO_H)
        ic = (
            ImageClip(frame, ismask=False)
            .set_start(idx * chunk_dur)
            .set_duration(chunk_dur)
        )
        caption_clips.append(ic)

    # Brand/niche header bar at top
    niche_short = script.get("niche_short", "Future of Work and Money")
    header_frame = _make_header_frame(niche_short, VIDEO_W)
    header_clip = ImageClip(header_frame, ismask=False).set_duration(total_dur)

    # Composite
    layers = [bg] + caption_clips + [header_clip]
    final = CompositeVideoClip(layers, size=(VIDEO_W, VIDEO_H))

    # Add audio
    audio = AudioFileClip(audio_path).set_duration(total_dur)
    final = final.set_audio(audio)

    os.makedirs("output", exist_ok=True)
    out_path = "output/final_video.mp4"
    logger.info(f"Rendering video to {out_path} ({total_dur:.1f}s)...")
    final.write_videofile(
        out_path,
        fps=30,
        codec="libx264",
        audio_codec="aac",
        preset="fast",
        threads=2,
        logger=None,
    )
    logger.info(f"Video saved: {out_path}")
    return out_path


def _fit_to_portrait(clip) -> "VideoFileClip":
    """Crop/resize clip to VIDEO_W x VIDEO_H (portrait)."""
    from moviepy.editor import VideoFileClip
    w, h = clip.size
    target_ratio = VIDEO_W / VIDEO_H
    clip_ratio = w / h

    if clip_ratio > target_ratio:
        # Wider than portrait target — crop sides
        new_w = int(h * target_ratio)
        x1 = (w - new_w) // 2
        clip = clip.crop(x1=x1, x2=x1 + new_w)
    elif clip_ratio < target_ratio:
        # Taller than portrait — crop top/bottom
        new_h = int(w / target_ratio)
        y1 = (h - new_h) // 2
        clip = clip.crop(y1=y1, y2=y1 + new_h)

    return clip.resize((VIDEO_W, VIDEO_H))


def _make_header_frame(niche_short: str, w: int) -> np.ndarray:
    img = Image.new("RGBA", (w, 120), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rectangle([(0, 0), (w, 120)], fill=(10, 10, 10, 200))
    font = _load_font(36)
    bbox = draw.textbbox((0, 0), niche_short, font=font)
    x = (w - (bbox[2] - bbox[0])) // 2
    draw.text((x, 40), niche_short, font=font, fill=(255, 215, 0))
    return np.array(img)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    script_path = "output/script.json"
    if not os.path.exists(script_path):
        logger.error("output/script.json not found — run generate_content.py first")
        sys.exit(1)

    with open(script_path) as f:
        script = json.load(f)

    niche = script.get("niche", "Personal Finance for 20s and 30s")
    voiceover_text = script.get("voiceover_text", "")
    if not voiceover_text:
        logger.error("voiceover_text is empty in script.json")
        sys.exit(1)

    logger.info(f"Niche: {niche}")
    logger.info(f"Generating TTS for {len(voiceover_text.split())} words...")

    os.makedirs("output", exist_ok=True)
    audio_path = "output/voiceover.mp3"
    audio_duration = generate_tts(voiceover_text, audio_path)
    logger.info(f"Audio duration: {audio_duration:.1f}s")

    logger.info("Fetching Pexels stock clips...")
    clips = fetch_pexels_clips(niche, audio_duration)
    logger.info(f"Got {len(clips)} clip(s)")

    video_path = build_video(clips, audio_path, audio_duration, script)
    logger.info(f"Final video: {video_path}")
