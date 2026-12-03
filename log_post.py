import os
import json
import datetime
import logging

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


def load_json(path: str, default: dict) -> dict:
    try:
        if os.path.exists(path):
            with open(path) as f:
                return json.load(f)
    except Exception as e:
        logger.warning(f"Could not read {path}: {e}")
    return default


def main():
    script = load_json("output/script.json", {})
    youtube = load_json("output/youtube_result.json", {})
    facebook = load_json("output/facebook_result.json", {})

    now = datetime.datetime.utcnow()
    entry = {
        "posted_at_utc": now.isoformat(),
        "weekday": now.strftime("%A"),
        "niche": script.get("niche", "Unknown"),
        "niche_short": script.get("niche_short", "Unknown"),
        "title": script.get("title", "Unknown"),
        "youtube_url": youtube.get("url", "not uploaded"),
        "youtube_video_id": youtube.get("video_id", ""),
        "facebook_post_id": facebook.get("post_id", "not uploaded"),
        "caption": script.get("caption", ""),
        "hashtags": script.get("hashtags", ""),
    }

    os.makedirs("output", exist_ok=True)
    log_path = "output/post_log.json"

    history = []
    if os.path.exists(log_path):
        try:
            with open(log_path) as f:
                existing = json.load(f)
            history = existing if isinstance(existing, list) else [existing]
        except Exception:
            pass

    history.append(entry)

    with open(log_path, "w") as f:
        json.dump(history, f, indent=2)

    logger.info("Post log updated:")
    print(json.dumps(entry, indent=2))


if __name__ == "__main__":
    main()
