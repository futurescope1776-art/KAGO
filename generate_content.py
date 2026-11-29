import os
import json
import sys
from datetime import datetime

NICHES = {
    0: "Personal Finance for 20s and 30s",
    1: "AI Tools for Side Hustles",
    2: "Productivity Systems",
    3: "Career Growth and Interview Skills",
    4: "Budget Tech and Digital Tools",
    5: "Personal Finance for 20s and 30s",   # Saturday → Monday niche
    6: "AI Tools for Side Hustles",           # Sunday → Tuesday niche
}

def get_niche():
    weekday = datetime.now().weekday()  # 0=Monday … 6=Sunday
    day_names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    return NICHES[weekday], day_names[weekday]

def generate_script(niche):
    from openai import OpenAI
    client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])

    prompt = f"""Create a viral 30-second YouTube Shorts/Facebook Reels script for the brand "Future of Work and Money".

Niche: {niche}
Target audience: Millennials and Gen Z (ages 20-35) chasing financial independence and modern career strategies.

Requirements:
- Hook in first 2 seconds — must grab attention immediately (a bold stat, question, or bold claim)
- One specific, practical, actionable tip the viewer can use today
- Strong CTA at the end (follow for more, comment below, save this, etc.)
- Upbeat, energetic, conversational tone
- Exactly 30 seconds when spoken aloud (~75-90 words)

Return ONLY valid JSON with these exact keys:
{{
  "title": "Short catchy title (max 70 chars, no hashtags)",
  "voiceover_text": "Full script text to be spoken (75-90 words, no stage directions)",
  "caption": "Instagram/Facebook caption with emoji (150-200 chars)",
  "hashtags": "#hashtag1 #hashtag2 ... (10-15 relevant hashtags, space-separated)"
}}"""

    response = client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
        temperature=0.9,
        max_tokens=600,
    )
    return json.loads(response.choices[0].message.content)

def main():
    niche, day_name = get_niche()
    print(f"Day: {day_name} | Niche: {niche}")

    script = generate_script(niche)
    script["niche"] = niche
    script["day"] = day_name

    # Title format required: [Niche] - Title | Future of Work and Money #Shorts
    base_title = f"[{niche}] - {script['title']} | Future of Work and Money"
    script["youtube_title"] = (base_title[:96] + " #Shorts") if len(base_title) <= 96 else (base_title[:93] + "... #Shorts")

    os.makedirs("output", exist_ok=True)

    with open("output/script.json", "w") as f:
        json.dump(script, f, indent=2)

    # caption.txt consumed by upload_to_facebook.py
    with open("output/caption.txt", "w") as f:
        f.write(f"{script['caption']}\n\n{script['hashtags']}")

    print(f"Title: {script['youtube_title']}")
    word_count = len(script["voiceover_text"].split())
    print(f"Voiceover ({word_count} words): {script['voiceover_text'][:120]}...")
    print("output/script.json written.")

if __name__ == "__main__":
    main()
