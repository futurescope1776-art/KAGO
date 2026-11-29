import os
import json
import sys
import logging
import requests

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

VIDEO_WIDTH = 1080
VIDEO_HEIGHT = 1920
TARGET_DURATION = 30

NICHE_KEYWORDS = {
    "Personal Finance for 20s and 30s": "money saving finance budget millennial",
    "AI Tools for Side Hustles": "artificial intelligence laptop technology work freelance",
    "Productivity Systems": "productivity planning focus work desk calendar",
    "Career Growth and Interview Skills": "professional office career job interview success",
    "Budget Tech and Digital Tools": "technology gadgets phone laptop digital tools",
}


def load_script():
    with open("output/script.json") as f:
        return json.load(f)


# ---------------------------------------------------------------------------
# TTS
# ---------------------------------------------------------------------------

def generate_tts(text, output_path):
    eleven_key = os.environ.get("ELEVENLABS_API_KEY")
    if eleven_key:
        try:
            return _elevenlabs_tts(text, output_path, eleven_key)
        except Exception as e:
            logger.warning(f"ElevenLabs failed ({e}), falling back to gTTS")
    return _gtts(text, output_path)


def _elevenlabs_tts(text, output_path, api_key):
    voice_id = "21m00Tcm4TlvDq8ikWAM"  # Rachel
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
    r = requests.post(
        url,
        json={
            "text": text,
            "model_id": "eleven_monolingual_v1",
            "voice_settings": {"stability": 0.5, "similarity_boost": 0.75},
        },
        headers={"xi-api-key": api_key, "Content-Type": "application/json"},
        timeout=60,
    )
    r.raise_for_status()
    with open(output_path, "wb") as f:
        f.write(r.content)
    logger.info(f"ElevenLabs TTS → {output_path}")
    return output_path


def _gtts(text, output_path):
    from gtts import gTTS
    gTTS(text=text, lang="en", slow=False).save(output_path)
    logger.info(f"gTTS → {output_path}")
    return output_path


# ---------------------------------------------------------------------------
# Pexels
# ---------------------------------------------------------------------------

def fetch_pexels_clips(niche, num_clips=3):
    api_key = os.environ.get("PEXELS_API_KEY")
    if not api_key:
        logger.warning("PEXELS_API_KEY not set — skipping clip download")
        return []

    keywords = NICHE_KEYWORDS.get(niche, "business money technology")
    r = requests.get(
        "https://api.pexels.com/videos/search",
        headers={"Authorization": api_key},
        params={"query": keywords, "orientation": "portrait", "per_page": num_clips * 3, "size": "medium"},
        timeout=30,
    )
    r.raise_for_status()

    urls = []
    for video in r.json().get("videos", []):
        files = video.get("video_files", [])
        # Prefer files with width >= 720
        chosen = next((f for f in files if f.get("width", 0) >= 720), None) or (files[0] if files else None)
        if chosen:
            urls.append(chosen["link"])
        if len(urls) >= num_clips:
            break

    logger.info(f"Pexels: {len(urls)} clip URLs for '{niche}'")
    return urls


def download_clip(url, path):
    r = requests.get(url, stream=True, timeout=90)
    r.raise_for_status()
    with open(path, "wb") as f:
        for chunk in r.iter_content(8192):
            f.write(chunk)
    return path


# ---------------------------------------------------------------------------
# Video assembly
# ---------------------------------------------------------------------------

def build_video(script, audio_path, clip_paths, output_path):
    from moviepy.editor import (
        AudioFileClip,
        ColorClip,
        CompositeVideoClip,
        TextClip,
        VideoFileClip,
        concatenate_videoclips,
    )

    audio = AudioFileClip(audio_path)
    duration = min(audio.duration, TARGET_DURATION)

    # --- background clips ---
    bg_clips = []
    for path in clip_paths:
        try:
            clip = VideoFileClip(path, audio=False)
            # Crop to 9:16
            clip_ratio = clip.w / clip.h
            target_ratio = VIDEO_WIDTH / VIDEO_HEIGHT
            if clip_ratio > target_ratio:
                new_w = int(clip.h * target_ratio)
                x_mid = clip.w // 2
                clip = clip.crop(x1=x_mid - new_w // 2, x2=x_mid + new_w // 2)
            else:
                new_h = int(clip.w / target_ratio)
                y_mid = clip.h // 2
                clip = clip.crop(y1=y_mid - new_h // 2, y2=y_mid + new_h // 2)
            clip = clip.resize((VIDEO_WIDTH, VIDEO_HEIGHT))
            bg_clips.append(clip)
        except Exception as e:
            logger.warning(f"Skipping clip {path}: {e}")

    if not bg_clips:
        logger.warning("No background clips — using black fill")
        bg_clips = [ColorClip((VIDEO_WIDTH, VIDEO_HEIGHT), color=(10, 10, 20), duration=duration)]

    # Tile clips to cover full duration
    per_clip = duration / len(bg_clips)
    segments = []
    for clip in bg_clips:
        # Loop if shorter than per_clip
        if clip.duration < per_clip:
            loops = int(per_clip / clip.duration) + 1
            clip = concatenate_videoclips([clip] * loops)
        segments.append(clip.subclip(0, per_clip))

    background = concatenate_videoclips(segments, method="compose").set_duration(duration)

    # --- caption burn-in ---
    words = script["voiceover_text"].split()
    chunk_size = 5
    chunks = [" ".join(words[i : i + chunk_size]) for i in range(0, len(words), chunk_size)]
    chunk_dur = duration / len(chunks)

    text_clips = []
    for i, chunk in enumerate(chunks):
        txt = _make_text_clip(chunk, chunk_dur)
        if txt is not None:
            txt = txt.set_start(i * chunk_dur).set_position(("center", int(VIDEO_HEIGHT * 0.72)))
            text_clips.append(txt)

    final = CompositeVideoClip([background] + text_clips, size=(VIDEO_WIDTH, VIDEO_HEIGHT))
    final = final.set_duration(duration).set_audio(audio.set_duration(duration))

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    final.write_videofile(
        output_path,
        fps=30,
        codec="libx264",
        audio_codec="aac",
        preset="ultrafast",
        threads=4,
        logger=None,
    )
    logger.info(f"Video written → {output_path}")

    for c in bg_clips:
        c.close()
    audio.close()
    final.close()


def _make_text_clip(text, duration):
    from moviepy.editor import TextClip

    common_kwargs = dict(
        txt=text,
        fontsize=68,
        color="white",
        method="caption",
        size=(VIDEO_WIDTH - 100, None),
        align="center",
    )

    # Try with stroke (looks better), fall back to plain white
    for extra in [
        {"stroke_color": "black", "stroke_width": 3, "font": "DejaVu-Sans-Bold"},
        {"stroke_color": "black", "stroke_width": 3},
        {},
    ]:
        try:
            return TextClip(**common_kwargs, **extra).set_duration(duration)
        except Exception:
            continue

    logger.warning(f"Could not render text clip for: {text!r}")
    return None


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    script = load_script()
    niche = script.get("niche", "Personal Finance for 20s and 30s")
    logger.info(f"Producing video for niche: {niche}")

    os.makedirs("output/clips", exist_ok=True)

    audio_path = "output/voiceover.mp3"
    generate_tts(script["voiceover_text"], audio_path)

    clip_urls = fetch_pexels_clips(niche, num_clips=3)
    clip_paths = []
    for i, url in enumerate(clip_urls):
        path = f"output/clips/clip_{i}.mp4"
        try:
            download_clip(url, path)
            clip_paths.append(path)
        except Exception as e:
            logger.warning(f"Failed to download clip {i}: {e}")

    build_video(script, audio_path, clip_paths, "output/final_video.mp4")
    logger.info("Video production complete.")


if __name__ == "__main__":
    main()
