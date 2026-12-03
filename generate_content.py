import os
import json
import sys
import logging
import datetime
from openai import OpenAI

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

NICHES = {
    0: "Personal Finance for 20s and 30s",
    1: "AI Tools for Side Hustles",
    2: "Productivity Systems",
    3: "Career Growth and Interview Skills",
    4: "Budget Tech and Digital Tools",
    5: "Personal Finance for 20s and 30s",   # Saturday → Monday niche
    6: "AI Tools for Side Hustles",           # Sunday → Tuesday niche
}

NICHE_SHORT = {
    "Personal Finance for 20s and 30s": "Personal Finance",
    "AI Tools for Side Hustles": "AI Side Hustles",
    "Productivity Systems": "Productivity",
    "Career Growth and Interview Skills": "Career Growth",
    "Budget Tech and Digital Tools": "Budget Tech",
}

NICHE_HASHTAGS = {
    "Personal Finance for 20s and 30s": "#personalfinance #moneytips #financialfreedom #savemoney #investing",
    "AI Tools for Side Hustles": "#aitools #sidehustle #makemoneyonline #passiveincome #artificialintelligence",
    "Productivity Systems": "#productivity #timemanagement #worksmarter #focustips #lifehacks",
    "Career Growth and Interview Skills": "#careergrowth #interviewtips #jobsearch #professionaldevelopment #career",
    "Budget Tech and Digital Tools": "#budgettech #techdeals #digitaltools #techreviews #gadgets",
}


def get_niche():
    weekday = datetime.datetime.now().weekday()
    niche = NICHES[weekday]
    logger.info(f"Weekday: {weekday} ({datetime.datetime.now().strftime('%A')}) → Niche: {niche}")
    return niche


def generate_script(niche: str) -> dict:
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        logger.error("OPENAI_API_KEY environment variable not set")
        sys.exit(1)

    client = OpenAI(api_key=api_key)

    prompt = f"""You are a viral short-form video scriptwriter for the YouTube/Facebook channel "Future of Work and Money".
Target audience: ambitious people in their 20s and 30s building wealth with AI and smart systems.
Today's niche: {niche}

Write a 30-second viral short video script. Requirements:
- Hook in the FIRST 2 SECONDS — surprising stat, bold claim, or question that stops the scroll
- One specific, actionable tip the viewer can apply today
- CTA at the end (follow for more / save this / comment your answer)
- Voiceover: ~70-80 words total (30 seconds at natural speaking pace)
- Punchy, conversational tone — no corporate jargon

Return ONLY valid JSON with exactly these keys:
{{
  "title": "Catchy title under 60 chars (no hashtags)",
  "voiceover_text": "Full spoken script with hook + tip + CTA",
  "caption": "Engaging 1-2 sentence caption for the post",
  "hashtags": "8-12 relevant hashtags space-separated",
  "niche": "{niche}",
  "niche_short": "{NICHE_SHORT.get(niche, niche)}"
}}"""

    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            temperature=0.9,
        )
        script = json.loads(response.choices[0].message.content)
        # Ensure required fields are present
        script.setdefault("niche", niche)
        script.setdefault("niche_short", NICHE_SHORT.get(niche, niche))
        # Merge in niche-specific hashtags
        base_tags = NICHE_HASHTAGS.get(niche, "")
        all_tags = f"{script.get('hashtags', '')} {base_tags} #futureofwork #futurework #shorts"
        script["hashtags"] = " ".join(dict.fromkeys(all_tags.split()))  # dedupe, preserve order
        return script
    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse OpenAI response as JSON: {e}")
        sys.exit(1)
    except Exception as e:
        logger.error(f"OpenAI API error: {e}")
        sys.exit(1)


def save_outputs(script: dict):
    os.makedirs("output", exist_ok=True)

    with open("output/script.json", "w") as f:
        json.dump(script, f, indent=2)
    logger.info("Saved output/script.json")

    caption_body = f"{script['caption']}\n\n{script['hashtags']}"
    with open("output/caption.txt", "w") as f:
        f.write(caption_body)
    logger.info("Saved output/caption.txt")

    with open("output/niche.txt", "w") as f:
        f.write(script["niche"])
    logger.info("Saved output/niche.txt")


if __name__ == "__main__":
    niche = get_niche()
    script = generate_script(niche)
    save_outputs(script)

    logger.info(f"Niche: {script['niche']}")
    logger.info(f"Title: {script['title']}")
    logger.info(f"Voiceover ({len(script['voiceover_text'].split())} words): {script['voiceover_text'][:80]}...")
    print(json.dumps(script, indent=2))
