import os
import json
import sys
import logging
import random
import requests

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

TARGET_W, TARGET_H = 1080, 1920

NICHE_KEYWORDS = {
    "Personal Finance for 20s and 30s": ["money", "savings", "investing", "budget planning"],
    "AI Tools for Side Hustles":        ["technology", "computer work", "startup", "digital nomad"],
    "Productivity Systems":             ["productivity", "work desk", "planning", "focus study"],
    "Career Growth and Interview Skills": ["business meeting", "job interview", "office professional", "career"],
    "Budget Tech and Digital Tools":    ["smartphone", "laptop", "gadgets", "technology tools"],
}


def load_script():
    path = "output/script.json"
    if not os.path.exists(path):
        logger.error("output/script.json not found — run generate_content.py first")
        sys.exit(1)
    with open(path) as f:
        return json.load(f)


# ---------------------------------------------------------------------------
# TTS
# ---------------------------------------------------------------------------

def tts_elevenlabs(text, output_path, api_key):
    url = "https://api.elevenlabs.io/v1/text-to-speech/21m00Tcm4TlvDq8ikWAM"
    headers = {"xi-api-key": api_key, "Content-Type": "application/json"}
    payload = {
        "text": text,
        "model_id": "eleven_monolingual_v1",
        "voice_settings": {"stability": 0.6, "similarity_boost": 0.8},
    }
    r = requests.post(url, headers=headers, json=payload, timeout=60)
    r.raise_for_status()
    with open(output_path, "wb") as f:
        f.write(r.content)
    logger.info(f"ElevenLabs TTS → {output_path}")


def tts_gtts(text, output_path):
    from gtts import gTTS
    gTTS(text=text, lang="en", slow=False).save(output_path)
    logger.info(f"gTTS → {output_path}")


def generate_tts(text, output_path):
    key = os.getenv("ELEVENLABS_API_KEY")
    if key:
        try:
            tts_elevenlabs(text, output_path, key)
            return
        except Exception as e:
            logger.warning(f"ElevenLabs failed ({e}), falling back to gTTS")
    tts_gtts(text, output_path)


# ---------------------------------------------------------------------------
# Pexels stock clips
# ---------------------------------------------------------------------------

def fetch_pexels_clips(niche, count=3):
    api_key = os.getenv("PEXELS_API_KEY")
    if not api_key:
        logger.warning("PEXELS_API_KEY not set — skipping stock clips")
        return []

    keywords = NICHE_KEYWORDS.get(niche, ["business", "work"])
    query = random.choice(keywords)
    logger.info(f"Fetching Pexels clips for query: '{query}'")

    try:
        r = requests.get(
            "https://api.pexels.com/videos/search",
            headers={"Authorization": api_key},
            params={"query": query, "orientation": "portrait", "size": "medium", "per_page": 15},
            timeout=20,
        )
        r.raise_for_status()
        videos = r.json().get("videos", [])
    except Exception as e:
        logger.warning(f"Pexels request failed: {e}")
        return []

    links = []
    for video in videos:
        files = video.get("video_files", [])
        portrait = [f for f in files if f.get("width", 1) < f.get("height", 0)]
        candidates = portrait if portrait else files
        if not candidates:
            continue
        candidates.sort(key=lambda x: x.get("width", 0) * x.get("height", 0), reverse=True)
        links.append(candidates[0]["link"])
        if len(links) >= count:
            break

    logger.info(f"Found {len(links)} Pexels clip(s)")
    return links


def download_clip(url, path):
    try:
        r = requests.get(url, stream=True, timeout=60)
        r.raise_for_status()
        with open(path, "wb") as f:
            for chunk in r.iter_content(8192):
                f.write(chunk)
        return True
    except Exception as e:
        logger.warning(f"Download failed ({url}): {e}")
        return False


# ---------------------------------------------------------------------------
# Video production
# ---------------------------------------------------------------------------

def build_video(script, audio_path, downloaded_clips):
    from moviepy.editor import (
        AudioFileClip,
        ColorClip,
        CompositeVideoClip,
        TextClip,
        VideoFileClip,
        concatenate_videoclips,
    )

    audio = AudioFileClip(audio_path)
    total_dur = audio.duration + 0.5  # slight tail

    # --- background ---
    bg_clips = []
    if downloaded_clips:
        per_dur = total_dur / len(downloaded_clips)
        for cp in downloaded_clips:
            try:
                vc = VideoFileClip(cp, audio=False)
                # Crop to portrait 9:16
                if vc.w / vc.h > TARGET_W / TARGET_H:
                    vc = vc.resize(height=TARGET_H).crop(x_center=vc.w / 2, width=TARGET_W)
                else:
                    vc = vc.resize(width=TARGET_W).crop(y_center=vc.h / 2, height=TARGET_H)
                # Loop short clips
                if vc.duration < per_dur:
                    loops = int(per_dur / vc.duration) + 1
                    vc = concatenate_videoclips([vc] * loops)
                bg_clips.append(vc.subclip(0, per_dur))
            except Exception as e:
                logger.warning(f"Skipping clip {cp}: {e}")

    if bg_clips:
        background = concatenate_videoclips(bg_clips).subclip(0, total_dur)
    else:
        logger.info("Using solid-color background (no usable clips)")
        background = ColorClip(size=(TARGET_W, TARGET_H), color=(15, 15, 40), duration=total_dur)

    # --- captions: burn-in every ~6 words ---
    words = script["voiceover_text"].split()
    chunk_size = 6
    chunks = [" ".join(words[i : i + chunk_size]) for i in range(0, len(words), chunk_size)]
    t_per_chunk = audio.duration / max(len(chunks), 1)

    caption_layers = []
    for i, chunk in enumerate(chunks):
        try:
            txt = (
                TextClip(
                    chunk,
                    fontsize=58,
                    color="white",
                    stroke_color="black",
                    stroke_width=3,
                    font="DejaVu-Sans-Bold",
                    size=(TARGET_W - 80, None),
                    method="caption",
                )
                .set_position(("center", int(TARGET_H * 0.72)))
                .set_start(i * t_per_chunk)
                .set_duration(t_per_chunk)
            )
            caption_layers.append(txt)
        except Exception as e:
            logger.warning(f"Caption chunk {i} skipped: {e}")

    # --- brand watermark ---
    try:
        brand = (
            TextClip(
                "Future of Work and Money",
                fontsize=30,
                color="white",
                stroke_color="black",
                stroke_width=1,
                font="DejaVu-Sans",
            )
            .set_position(("center", 55))
            .set_duration(total_dur)
        )
        caption_layers.append(brand)
    except Exception as e:
        logger.warning(f"Brand watermark skipped: {e}")

    final = (
        CompositeVideoClip([background] + caption_layers, size=(TARGET_W, TARGET_H))
        .set_audio(audio)
        .set_duration(total_dur)
    )

    out = "output/final_video.mp4"
    logger.info(f"Rendering → {out}")
    final.write_videofile(out, fps=30, codec="libx264", audio_codec="aac", preset="fast", threads=4)
    logger.info(f"Saved {out}")
    return out


def main():
    os.makedirs("output", exist_ok=True)
    os.makedirs("output/clips", exist_ok=True)

    script = load_script()
    niche = script.get("niche", "Personal Finance for 20s and 30s")

    audio_path = "output/voiceover.mp3"
    generate_tts(script["voiceover_text"], audio_path)

    clip_urls = fetch_pexels_clips(niche, count=3)
    downloaded = []
    for i, url in enumerate(clip_urls):
        path = f"output/clips/clip_{i}.mp4"
        if download_clip(url, path):
            downloaded.append(path)

    build_video(script, audio_path, downloaded)


if __name__ == "__main__":
    main()
