"""
Upload output/final_video.mp4 to YouTube Shorts.
Reads metadata from output/script.json produced by generate_script.py.
Uses niche_templates for category-specific tags.
"""

import json
import logging
import os
import sys

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

from niche_templates import get_description, get_niche, get_tags_list

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

VIDEO_PATH = "output/final_video.mp4"
SCRIPT_PATH = "output/script.json"


def load_metadata() -> dict:
    if not os.path.exists(SCRIPT_PATH):
        log.warning("%s not found, using fallback metadata", SCRIPT_PATH)
        return {
            "title": "How to Build Wealth in Your 20s #Shorts",
            "description": "Future of Work and Money — daily tips.",
            "hashtags_full": "#personalfinance #Shorts",
            "weekday": 0,
        }

    try:
        with open(SCRIPT_PATH) as f:
            data = json.load(f)
        log.info("Loaded metadata from %s", SCRIPT_PATH)
        return data
    except (json.JSONDecodeError, OSError) as exc:
        log.error("Failed to read %s: %s", SCRIPT_PATH, exc)
        sys.exit(1)


def authenticate() -> object:
    required = ["YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN"]
    missing = [v for v in required if not os.getenv(v)]
    if missing:
        log.error("Missing env vars: %s", ", ".join(missing))
        sys.exit(1)

    try:
        creds = Credentials(
            token=None,
            refresh_token=os.getenv("YOUTUBE_REFRESH_TOKEN"),
            token_uri="https://oauth2.googleapis.com/token",
            client_id=os.getenv("YOUTUBE_CLIENT_ID"),
            client_secret=os.getenv("YOUTUBE_CLIENT_SECRET"),
            scopes=["https://www.googleapis.com/auth/youtube.upload"],
        )
        creds.refresh(Request())
        log.info("YouTube authentication successful")
        return build("youtube", "v3", credentials=creds)
    except Exception as exc:
        log.error("Authentication failed: %s", exc)
        sys.exit(1)


def upload(youtube, meta: dict) -> str:
    if not os.path.exists(VIDEO_PATH):
        log.error("Video file not found: %s", VIDEO_PATH)
        sys.exit(1)

    size_mb = os.path.getsize(VIDEO_PATH) / 1_048_576
    if size_mb == 0:
        log.error("Video file is empty")
        sys.exit(1)
    log.info("Uploading %.1f MB → YouTube…", size_mb)

    weekday = meta.get("weekday", 0)
    niche = get_niche(weekday)
    tags = get_tags_list(niche)

    description = get_description(
        niche=niche,
        caption=meta.get("caption", ""),
        hashtags=meta.get("hashtags_full", ""),
    )

    try:
        request = youtube.videos().insert(
            part="snippet,status",
            body={
                "snippet": {
                    "title": meta["title"],
                    "description": description,
                    "tags": tags,
                    "categoryId": "27",  # Education
                },
                "status": {
                    "privacyStatus": "public",
                    "selfDeclaredMadeForKids": False,
                },
            },
            media_body=MediaFileUpload(VIDEO_PATH, chunksize=-1, resumable=True),
        )
        response = request.execute()
        video_id = response["id"]
        url = f"https://youtube.com/shorts/{video_id}"
        log.info("Uploaded successfully: %s", url)
        return url
    except HttpError as exc:
        log.error("YouTube API error: %s", exc.content)
        sys.exit(1)
    except Exception as exc:
        log.error("Upload failed: %s", exc)
        sys.exit(1)


def main() -> None:
    meta = load_metadata()
    youtube = authenticate()
    upload(youtube, meta)


if __name__ == "__main__":
    main()
