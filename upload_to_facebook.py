import json
import logging
import os
import sys

import requests

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def load_description():
    """Build Facebook Reel description from script.json, falling back to caption.txt."""
    script_path = "output/script.json"
    caption_path = "output/caption.txt"

    if os.path.exists(script_path):
        try:
            with open(script_path) as f:
                data = json.load(f)
            caption = data.get("caption", "")
            hashtags = data.get("hashtags", "")
            return f"{caption}\n\n{hashtags}\n\nFuture of Work and Money — building wealth for the next generation."
        except Exception as e:
            logger.warning(f"Could not read script.json: {e}")

    if os.path.exists(caption_path):
        try:
            with open(caption_path) as f:
                return f.read().strip()
        except Exception as e:
            logger.warning(f"Could not read caption.txt: {e}")

    return "Future of Work and Money #personalfinance #moneytok"


def main():
    page_id = os.getenv("FACEBOOK_PAGE_ID")
    token = os.getenv("FACEBOOK_ACCESS_TOKEN")

    if not page_id or not token:
        logger.error("FACEBOOK_PAGE_ID and FACEBOOK_ACCESS_TOKEN must be set")
        sys.exit(1)

    video_path = "output/final_video.mp4"
    if not os.path.exists(video_path):
        logger.error(f"Video file not found: {video_path}")
        sys.exit(1)

    description = load_description()
    logger.info(f"Uploading Facebook Reel ({os.path.getsize(video_path) / 1024 / 1024:.1f} MB)...")

    url = f"https://graph.facebook.com/v19.0/{page_id}/videos"
    try:
        with open(video_path, "rb") as f:
            r = requests.post(
                url,
                data={"description": description, "access_token": token},
                files={"source": f},
                timeout=300,
            )
        response = r.json()

        if "error" in response:
            logger.error(f"Facebook API error: {response['error']}")
            sys.exit(1)

        video_id = response.get("id", "unknown")
        logger.info(f"Facebook Reel uploaded successfully — video id: {video_id}")
    except requests.exceptions.RequestException as e:
        logger.error(f"Request failed: {e}")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
