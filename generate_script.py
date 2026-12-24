"""
Generate a YouTube Shorts script using OpenAI GPT based on today's niche.
Saves output/script.json.
"""

import json
import logging
import os
import sys
from datetime import datetime

from openai import OpenAI

from niche_templates import get_hashtags, get_niche, get_title

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

SYSTEM_PROMPT = """\
You are a viral YouTube Shorts scriptwriter for the channel "Future of Work and Money".
Brand voice: energetic, credible, conversational — like a sharp friend who's figured out the game.
Target audience: people in their 20s and 30s who want to build wealth, grow their careers, and work smarter.
"""

USER_PROMPT_TEMPLATE = """\
Today's niche: {niche_name}
Hook inspiration: {hook}
Context: {context}

Write a punchy 45-55 second YouTube Short script. Requirements:
- First 2 seconds: attention-grabbing hook that creates curiosity or shock
- 3 clear, actionable points (numbered or distinct)
- Closing CTA: "Follow for daily tips on the future of work and money"
- Conversational, no fluff, no filler words
- Total voiceover script: 100-130 words (fits ~50 seconds at natural pace)

Return ONLY valid JSON — no markdown fences, no commentary outside the JSON:
{{
  "title": "compelling title under 85 chars, no hashtags",
  "hook": "opening 1-2 sentences only",
  "points": ["point 1", "point 2", "point 3"],
  "cta": "closing call to action sentence",
  "script": "complete voiceover script as one string with natural punctuation",
  "caption": "one punchy social caption sentence (no hashtags)",
  "hashtags": "10 relevant hashtags starting with #"
}}
"""


def generate_script(niche: dict, client: OpenAI) -> dict:
    prompt = USER_PROMPT_TEMPLATE.format(
        niche_name=niche["name"],
        hook=niche["hook"],
        context=niche["prompt_context"],
    )
    log.info("Calling OpenAI to generate script...")
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
        response_format={"type": "json_object"},
        temperature=0.85,
        max_tokens=600,
    )
    raw = response.choices[0].message.content
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        log.error("Failed to parse GPT response as JSON: %s\nRaw: %s", exc, raw)
        sys.exit(1)
    return data


def main() -> None:
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        log.error("OPENAI_API_KEY environment variable not set")
        sys.exit(1)

    client = OpenAI(api_key=api_key)
    weekday = datetime.now().weekday()  # 0=Mon … 6=Sun
    niche = get_niche(weekday)

    log.info("Weekday %d → niche: %s", weekday, niche["name"])

    script = generate_script(niche, client)

    # Enrich with niche metadata consumed by downstream steps
    script["niche"] = niche["name"]
    script["weekday"] = weekday
    script["bg_color"] = niche["bg_color"]
    script["accent_color"] = niche["accent_color"]
    script["hashtags_full"] = get_hashtags(niche)
    script["title"] = get_title(script.get("title", niche["name"]))

    os.makedirs("output", exist_ok=True)
    out_path = "output/script.json"
    with open(out_path, "w") as f:
        json.dump(script, f, indent=2)

    log.info("Script saved → %s", out_path)
    log.info("Title: %s", script["title"])
    log.info("Script (%d words): %s", len(script["script"].split()), script["script"][:120] + "…")


if __name__ == "__main__":
    main()
