import os
import json
import sys
import logging
from datetime import datetime
from openai import OpenAI

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# MON=0 through FRI=4; SAT/SUN fall back to MON niche
NICHE_ROTATION = {
    0: "Personal Finance for 20s and 30s",
    1: "AI Tools for Side Hustles",
    2: "Productivity Systems",
    3: "Career Growth and Interview Skills",
    4: "Budget Tech and Digital Tools",
}


def get_niche():
    weekday = datetime.now().weekday()
    niche = NICHE_ROTATION[weekday % 5]
    day_names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    logger.info(f"Today is {day_names[weekday]} (weekday={weekday}), niche: {niche}")
    return niche, weekday


def generate_script(niche):
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        logger.error("OPENAI_API_KEY environment variable is not set")
        sys.exit(1)

    client = OpenAI(api_key=api_key)

    prompt = f"""Create a viral YouTube Shorts / Facebook Reels script for the niche: "{niche}"
Brand: Future of Work and Money (targeting people in their 20s and 30s)

Requirements:
- Exactly 30 seconds when spoken aloud at normal pace (~75-85 words total)
- Hook in the FIRST 2 SECONDS that stops the scroll — use a surprising stat, bold claim, or sharp question
- One concrete, actionable tip the viewer can apply TODAY
- Strong CTA at the end (like, follow, save, or comment)
- Conversational, energetic, direct-to-camera tone

Return ONLY valid JSON with these exact keys:
{{
  "title": "Short catchy title (max 60 characters, no hashtags)",
  "voiceover_text": "Full 30-second script text optimized for text-to-speech delivery",
  "caption": "Engaging social media caption (2-3 punchy sentences)",
  "hashtags": "12-15 relevant hashtags space-separated, each starting with #"
}}"""

    logger.info("Calling OpenAI to generate viral script...")
    response = client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
        temperature=0.9,
    )

    data = json.loads(response.choices[0].message.content)
    logger.info(f"Generated title: {data.get('title', '(no title)')}")
    return data


def main():
    os.makedirs("output", exist_ok=True)

    niche, weekday = get_niche()
    script = generate_script(niche)
    script["niche"] = niche
    script["weekday"] = weekday
    script["generated_at"] = datetime.now().isoformat()

    with open("output/script.json", "w") as f:
        json.dump(script, f, indent=2)

    # caption.txt kept for backward compatibility with upload_to_facebook.py fallback
    with open("output/caption.txt", "w") as f:
        f.write(f"{script['caption']}\n\n{script['hashtags']}")

    logger.info("Saved output/script.json and output/caption.txt")
    logger.info(f"Niche : {niche}")
    logger.info(f"Title : {script['title']}")


if __name__ == "__main__":
    main()
