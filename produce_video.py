"""
Produces a vertical 1080x1920 short-form video:
  1. Loads output/script.json
  2. Generates TTS audio via gTTS (or ElevenLabs if ELEVENLABS_API_KEY is set)
  3. Downloads a portrait stock clip from Pexels matching the niche
  4. Composes: background clip + TTS audio + burned-in captions
  5. Saves output/final_video.mp4
"""
import os
import sys
import json
import textwrap
import logging
import requests
import tempfile

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

VIDEO_W, VIDEO_H = 1080, 1920
OUTPUT_PATH = "output/final_video.mp4"
AUDIO_PATH = "output/voiceover.mp3"

NICHE_SEARCH_TERMS = {
    "Personal Finance for 20s and 30s": "money finances budgeting savings",
    "AI Tools for Side Hustles": "laptop technology coding computer",
    "Productivity Systems": "productivity desk work focus",
    "Career Growth and Interview Skills": "interview job career office",
    "Budget Tech and Digital Tools": "technology gadgets digital screen",
}


# ---------------------------------------------------------------------------
# Script loading
# ---------------------------------------------------------------------------

def load_script() -> dict:
    path = "output/script.json"
    if not os.path.exists(path):
        logger.error(f"Script file not found: {path}. Run generate_content.py first.")
        sys.exit(1)
    with open(path) as f:
        return json.load(f)


# ---------------------------------------------------------------------------
# TTS
# ---------------------------------------------------------------------------

def generate_tts_elevenlabs(text: str, out_path: str) -> None:
    api_key = os.environ.get("ELEVENLABS_API_KEY")
    voice_id = os.environ.get("ELEVENLABS_VOICE_ID", "EXAVITQu4vr4xnSDxMaL")  # default: Bella
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
    headers = {"xi-api-key": api_key, "Content-Type": "application/json"}
    payload = {
        "text": text,
        "model_id": "eleven_monolingual_v1",
        "voice_settings": {"stability": 0.5, "similarity_boost": 0.75},
    }
    logger.info("Generating TTS via ElevenLabs...")
    r = requests.post(url, headers=headers, json=payload, timeout=60)
    r.raise_for_status()
    with open(out_path, "wb") as f:
        f.write(r.content)
    logger.info(f"ElevenLabs TTS saved to {out_path}")


def generate_tts_gtts(text: str, out_path: str) -> None:
    from gtts import gTTS
    logger.info("Generating TTS via gTTS...")
    tts = gTTS(text=text, lang="en", slow=False)
    tts.save(out_path)
    logger.info(f"gTTS audio saved to {out_path}")


def generate_tts(text: str, out_path: str) -> None:
    if os.environ.get("ELEVENLABS_API_KEY"):
        try:
            generate_tts_elevenlabs(text, out_path)
            return
        except Exception as e:
            logger.warning(f"ElevenLabs TTS failed ({e}), falling back to gTTS")
    generate_tts_gtts(text, out_path)


# ---------------------------------------------------------------------------
# Pexels stock video
# ---------------------------------------------------------------------------

def search_pexels_video(query: str, out_path: str) -> str:
    api_key = os.environ.get("PEXELS_API_KEY")
    if not api_key:
        logger.error("PEXELS_API_KEY environment variable is not set")
        sys.exit(1)

    logger.info(f"Searching Pexels for portrait video: '{query}'")
    url = "https://api.pexels.com/videos/search"
    params = {"query": query, "orientation": "portrait", "size": "medium", "per_page": 5}
    headers = {"Authorization": api_key}

    r = requests.get(url, headers=headers, params=params, timeout=30)
    r.raise_for_status()
    data = r.json()

    videos = data.get("videos", [])
    if not videos:
        logger.error(f"No Pexels videos found for query: '{query}'")
        sys.exit(1)

    # Pick the first video with an HD or FHD file
    chosen_url = None
    for video in videos:
        for vf in sorted(video.get("video_files", []), key=lambda x: x.get("width", 0), reverse=True):
            if vf.get("width", 0) >= 720 and vf.get("file_type") == "video/mp4":
                chosen_url = vf["link"]
                break
        if chosen_url:
            break

    if not chosen_url:
        # Fallback: take whatever is available
        chosen_url = videos[0]["video_files"][0]["link"]

    logger.info(f"Downloading Pexels clip: {chosen_url}")
    r = requests.get(chosen_url, stream=True, timeout=120)
    r.raise_for_status()
    with open(out_path, "wb") as f:
        for chunk in r.iter_content(chunk_size=1024 * 64):
            f.write(chunk)
    logger.info(f"Pexels clip saved to {out_path}")
    return out_path


# ---------------------------------------------------------------------------
# Video composition with MoviePy
# ---------------------------------------------------------------------------

def compose_video(bg_clip_path: str, audio_path: str, voiceover_text: str, out_path: str) -> None:
    from moviepy.editor import (
        VideoFileClip, AudioFileClip, TextClip, CompositeVideoClip, concatenate_videoclips
    )
    from moviepy.video.fx.all import resize, crop

    logger.info("Loading audio clip...")
    audio = AudioFileClip(audio_path)
    duration = audio.duration
    logger.info(f"Audio duration: {duration:.1f}s")

    logger.info("Loading background video clip...")
    bg = VideoFileClip(bg_clip_path, audio=False)

    # Loop if clip is shorter than audio
    if bg.duration < duration:
        loops = int(duration / bg.duration) + 1
        bg = concatenate_videoclips([bg] * loops)
    bg = bg.subclip(0, duration)

    # Resize/crop to 1080x1920 (portrait)
    bg_w, bg_h = bg.size
    target_ratio = VIDEO_W / VIDEO_H
    clip_ratio = bg_w / bg_h

    if clip_ratio > target_ratio:
        # Wider than target — scale to height then crop width
        bg = bg.fx(resize, height=VIDEO_H)
        bg = bg.fx(crop, x_center=bg.w / 2, width=VIDEO_W)
    else:
        bg = bg.fx(resize, width=VIDEO_W)
        bg = bg.fx(crop, y_center=bg.h / 2, height=VIDEO_H)

    logger.info(f"Background resized to {bg.size}")

    # --- Burn-in captions ---
    # Split voiceover into ~4-word chunks, timed evenly across duration
    words = voiceover_text.split()
    chunk_size = 4
    chunks = [" ".join(words[i:i + chunk_size]) for i in range(0, len(words), chunk_size)]
    chunk_duration = duration / max(len(chunks), 1)

    text_clips = []
    for idx, chunk in enumerate(chunks):
        wrapped = textwrap.fill(chunk, width=20)
        try:
            tc = TextClip(
                wrapped,
                fontsize=72,
                color="white",
                font="DejaVu-Sans-Bold",
                stroke_color="black",
                stroke_width=3,
                method="caption",
                size=(VIDEO_W - 80, None),
                align="center",
            )
        except Exception:
            # Fallback: simpler text if font not found
            tc = TextClip(
                wrapped,
                fontsize=64,
                color="white",
                stroke_color="black",
                stroke_width=2,
                method="label",
            )
        tc = tc.set_start(idx * chunk_duration).set_duration(chunk_duration)
        # Place captions in the lower third
        tc = tc.set_position(("center", int(VIDEO_H * 0.68)))
        text_clips.append(tc)

    logger.info(f"Created {len(text_clips)} caption segments")

    final = CompositeVideoClip([bg] + text_clips, size=(VIDEO_W, VIDEO_H))
    final = final.set_audio(audio)

    logger.info(f"Rendering final video to {out_path}...")
    final.write_videofile(
        out_path,
        fps=30,
        codec="libx264",
        audio_codec="aac",
        preset="fast",
        threads=4,
        logger=None,
    )
    logger.info(f"Video saved: {out_path}")

    # Cleanup clips
    audio.close()
    bg.close()
    final.close()


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    os.makedirs("output", exist_ok=True)

    script = load_script()
    niche = script.get("niche", "Personal Finance for 20s and 30s")
    voiceover_text = script.get("voiceover_text", "")
    if not voiceover_text:
        logger.error("voiceover_text is empty in script.json")
        sys.exit(1)

    logger.info(f"Niche: {niche}")
    logger.info(f"Voiceover ({len(voiceover_text)} chars): {voiceover_text[:80]}...")

    # 1. TTS
    generate_tts(voiceover_text, AUDIO_PATH)

    # 2. Pexels clip
    search_query = NICHE_SEARCH_TERMS.get(niche, niche)
    bg_clip_path = "output/bg_clip.mp4"
    search_pexels_video(search_query, bg_clip_path)

    # 3. Compose
    compose_video(bg_clip_path, AUDIO_PATH, voiceover_text, OUTPUT_PATH)

    logger.info("Video production complete.")
    logger.info(f"Output: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
