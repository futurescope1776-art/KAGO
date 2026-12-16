import os
import json
import sys
import logging
from datetime import datetime
from openai import OpenAI

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

NICHE_ROTATION = {
    0: "Personal Finance for 20s and 30s",
    1: "AI Tools for Side Hustles",
    2: "Productivity Systems",
    3: "Career Growth and Interview Skills",
    4: "Budget Tech and Digital Tools",
    5: "Personal Finance for 20s and 30s",   # Saturday → MON niche
    6: "AI Tools for Side Hustles",           # Sunday → TUE niche
}

NICHE_HASHTAGS = {
    "Personal Finance for 20s and 30s": "#personalfinance #moneytips #budgeting #financialfreedom #millennialmoney #genz #moneymindset #savemoney",
    "AI Tools for Side Hustles": "#aitools #sidehustle #makemoneyonline #passiveincome #entrepreneur #chatgpt #aiproductivity #hustle",
    "Productivity Systems": "#productivity #timemanagement #focusmode #deepwork #studytok #productivityhacks #workflow #getthingsdone",
    "Career Growth and Interview Skills": "#careertips #interviewtips #jobsearch #careeradvice #getthejob #linkedintips #careergrowth #jobhunt",
    "Budget Tech and Digital Tools": "#budgettech #techdeals #digitaltools #techonbudget #productivitytools #techlife #savemoney #gadgets",
}

SYSTEM_PROMPT = """You are a viral social media content creator specializing in short-form video scripts for YouTube Shorts and Facebook Reels.
Your target audience is people in their 20s and 30s interested in finance, career, and productivity.
Create punchy, high-energy scripts that hook viewers in the first 2 seconds with a bold statement or question.
Every script must include a practical tip and end with a strong CTA.
Return ONLY valid JSON."""

def get_niche() -> str:
    weekday = datetime.now().weekday()  # 0=Monday
    niche = NICHE_ROTATION[weekday]
    day_name = datetime.now().strftime("%A")
    logger.info(f"Today is {day_name} (weekday={weekday}) → niche: {niche}")
    return niche


def generate_script(niche: str) -> dict:
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        logger.error("OPENAI_API_KEY environment variable is not set")
        sys.exit(1)

    client = OpenAI(api_key=api_key)

    prompt = f"""Create a viral 30-second YouTube Shorts / Facebook Reels script for the niche: "{niche}".

Brand: Future of Work and Money

Requirements:
- Hook in the FIRST 2 SECONDS — bold statement, shocking stat, or provocative question
- One specific, actionable practical tip (not vague advice)
- Clear CTA at the end (follow, save, comment, or share)
- Conversational, energetic tone — no corporate speak
- Max 90 words for voiceover (must fit 30 seconds)

Return a JSON object with exactly these fields:
{{
  "title": "Short catchy title for the video (max 60 chars, no hashtags)",
  "voiceover_text": "Full spoken script, 30 seconds max, hook + tip + CTA",
  "caption": "Post caption for YouTube/Facebook (1-2 sentences, engaging)",
  "hashtags": "10-15 relevant hashtags as a single space-separated string"
}}"""

    logger.info("Calling OpenAI API to generate script...")
    try:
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
    except Exception as e:
        logger.error(f"OpenAI API call failed: {e}")
        sys.exit(1)

    raw = response.choices[0].message.content
    try:
        script = json.loads(raw)
    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse OpenAI response as JSON: {e}\nRaw: {raw}")
        sys.exit(1)

    required_fields = ["title", "voiceover_text", "caption", "hashtags"]
    missing = [f for f in required_fields if f not in script]
    if missing:
        logger.error(f"Missing fields in script JSON: {missing}")
        sys.exit(1)

    # Merge niche-specific hashtags with generated ones
    niche_tags = NICHE_HASHTAGS.get(niche, "")
    combined_tags = f"{script['hashtags']} {niche_tags}".strip()
    script["hashtags"] = combined_tags
    script["niche"] = niche

    logger.info(f"Script generated — title: {script['title']}")
    return script


def save_outputs(script: dict, niche: str) -> None:
    os.makedirs("output", exist_ok=True)

    with open("output/script.json", "w") as f:
        json.dump(script, f, indent=2)
    logger.info("Saved output/script.json")

    caption_text = f"{script['caption']}\n\n{script['hashtags']}"
    with open("output/caption.txt", "w") as f:
        f.write(caption_text)
    logger.info("Saved output/caption.txt")

    # Save niche log for the pipeline
    log_entry = {
        "date": datetime.now().isoformat(),
        "weekday": datetime.now().strftime("%A"),
        "niche": niche,
        "title": script["title"],
    }
    log_path = "output/run_log.json"
    history = []
    if os.path.exists(log_path):
        try:
            with open(log_path) as f:
                history = json.load(f)
        except Exception:
            history = []
    history.append(log_entry)
    with open(log_path, "w") as f:
        json.dump(history, f, indent=2)
    logger.info(f"Logged run to {log_path}")


if __name__ == "__main__":
    niche = get_niche()
    script = generate_script(niche)
    save_outputs(script, niche)
    logger.info("Content generation complete.")
