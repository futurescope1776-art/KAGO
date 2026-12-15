"""
Step 1: Generate script JSON for today's niche using OpenAI.
Outputs output/script.json with keys: niche, hook, title, body_lines, caption, hashtags, tags.
"""

import json
import os
import sys
import logging
from datetime import datetime
from pathlib import Path

from openai import OpenAI

from niche_templates import (
    get_todays_niche,
    build_title,
    build_description,
    build_tags,
    get_niche_meta,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY")
if not OPENAI_API_KEY:
    log.error("OPENAI_API_KEY not set")
    sys.exit(1)

client = OpenAI(api_key=OPENAI_API_KEY)

SYSTEM_PROMPT = """You are a viral YouTube Shorts scriptwriter for the channel 'Future of Work and Money'.
Your audience is ambitious people in their 20s and 30s. You write short, punchy, high-value scripts.
Always respond with valid JSON only — no markdown, no code fences."""

USER_PROMPT_TEMPLATE = """Write a 45-second YouTube Shorts script for the niche: "{niche}".

Return JSON with EXACTLY these keys:
- hook: One punchy sentence (under 10 words) that stops the scroll. Start with a number or bold claim.
- body_lines: Array of 4-6 short sentences (the main tips/content). Each under 15 words.
- cta: One closing call-to-action sentence (follow for more, etc.).
- caption: 2-3 sentence Instagram/YouTube caption summarizing the value.
- hashtags: 8-10 relevant hashtags as a single space-separated string (include #Shorts).

Today's niche focus: {niche}
Brand voice: direct, energetic, no fluff, data-backed where possible.
Do NOT use filler phrases like "in this video" or "today we'll learn"."""


def generate_script(niche: str) -> dict:
    log.info(f"Generating script for niche: {niche}")
    prompt = USER_PROMPT_TEMPLATE.format(niche=niche)

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
        temperature=0.85,
        max_tokens=600,
        response_format={"type": "json_object"},
    )

    raw = response.choices[0].message.content
    log.info("OpenAI response received")

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        log.error(f"Failed to parse OpenAI JSON: {e}\nRaw: {raw}")
        sys.exit(1)

    required = {"hook", "body_lines", "cta", "caption", "hashtags"}
    missing = required - set(data.keys())
    if missing:
        log.error(f"OpenAI response missing keys: {missing}\nGot: {list(data.keys())}")
        sys.exit(1)

    title = build_title(niche, data["hook"])
    description = build_description(niche, data["caption"], data["hashtags"])
    tags = build_tags(niche)

    script = {
        "niche": niche,
        "weekday": datetime.utcnow().strftime("%A"),
        "hook": data["hook"],
        "body_lines": data["body_lines"],
        "cta": data["cta"],
        "title": title,
        "caption": data["caption"],
        "hashtags": data["hashtags"],
        "description": description,
        "tags": tags,
    }
    return script


def main():
    niche = get_todays_niche()
    log.info(f"Today ({datetime.utcnow().strftime('%A')}) niche: {niche}")

    script = generate_script(niche)

    Path("output").mkdir(exist_ok=True)
    out_path = "output/script.json"
    with open(out_path, "w") as f:
        json.dump(script, f, indent=2)

    log.info(f"Script saved to {out_path}")
    log.info(f"Title: {script['title']}")
    log.info(f"Hook: {script['hook']}")


if __name__ == "__main__":
    main()
