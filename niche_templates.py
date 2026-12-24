"""
Weekday → niche mapping for Future of Work and Money YouTube Shorts.
MON=0, TUE=1, WED=2, THU=3, FRI=4; weekends default to Monday's niche.
"""

NICHES = {
    0: {
        "name": "Personal Finance for 20s and 30s",
        "tags": [
            "personalfinance", "moneytips", "financialindependence", "budgeting",
            "savings", "investing", "wealth", "millennialmoney", "moneyhabits",
            "debtfree",
        ],
        "bg_color": "0x0d0d2b",
        "accent_color": "gold",
        "hook": "Here's what your bank won't tell you about saving money in your 20s",
        "prompt_context": (
            "Focus on actionable money moves for millennials and Gen Z: budgeting hacks, "
            "investing for beginners, paying off debt, and building an emergency fund."
        ),
    },
    1: {
        "name": "AI Tools for Side Hustles",
        "tags": [
            "aitools", "sidehustle", "makemoneyonline", "chatgpt", "aiforwork",
            "passiveincome", "entrepreneur", "workfromhome", "freelance", "futureofwork",
        ],
        "bg_color": "0x0d0014",
        "accent_color": "mediumpurple",
        "hook": "These AI tools are helping people earn an extra $1,000 a month",
        "prompt_context": (
            "Focus on specific AI tools (ChatGPT, Claude, Midjourney, etc.) that people can "
            "use today to start or grow a side hustle and generate extra income."
        ),
    },
    2: {
        "name": "Productivity Systems",
        "tags": [
            "productivity", "timemanagement", "worksmart", "deepwork", "studytips",
            "efficiency", "habits", "morningroutine", "focus", "gettingthingsdone",
        ],
        "bg_color": "0x071c0f",
        "accent_color": "limegreen",
        "hook": "The productivity system top performers use to get 8 hours done in 4",
        "prompt_context": (
            "Focus on proven productivity frameworks (Pomodoro, time-blocking, GTD, etc.), "
            "digital tools, and mindset shifts to help people do deep work and avoid burnout."
        ),
    },
    3: {
        "name": "Career Growth and Interview Skills",
        "tags": [
            "careergrowth", "interviewtips", "jobsearch", "salary", "promotion",
            "linkedin", "resume", "careeradvice", "negotiation", "softskills",
        ],
        "bg_color": "0x1a0a00",
        "accent_color": "darkorange",
        "hook": "Say this in your next job interview and watch what happens",
        "prompt_context": (
            "Focus on interview tactics, salary negotiation scripts, LinkedIn optimization, "
            "and strategies for getting promoted or landing a higher-paying role."
        ),
    },
    4: {
        "name": "Budget Tech and Digital Tools",
        "tags": [
            "budgettech", "techdeals", "frugaltech", "apps", "digitaltools",
            "savemoney", "appreview", "freetools", "techhacks", "softwaredeals",
        ],
        "bg_color": "0x001a2e",
        "accent_color": "deepskyblue",
        "hook": "Free apps that replace expensive software costing $100+/month",
        "prompt_context": (
            "Focus on free or cheap apps, browser extensions, and digital tools that save "
            "money or replace pricey subscriptions. Be specific with tool names and prices."
        ),
    },
}

BRAND_TAGS = ["FutureOfWork", "FutureOfMoney", "Shorts", "YouTubeShorts", "financetok"]


def get_niche(weekday: int) -> dict:
    """Return niche dict for weekday (0=Mon … 4=Fri). Weekends default to Monday."""
    return NICHES.get(weekday % 5 if weekday < 5 else 0, NICHES[0])


def get_title(topic: str) -> str:
    """Format topic as a YouTube title (≤100 chars, no hashtags in title)."""
    title = topic.strip()
    if not title.endswith("#Shorts"):
        title = f"{title} #Shorts"
    return title[:100]


def get_description(niche: dict, caption: str, hashtags: str) -> str:
    tagline = (
        "Future of Work and Money — helping people in their 20s and 30s build wealth "
        "with AI, smart career moves, and the right tools."
    )
    return f"{caption}\n\n{hashtags}\n\n{tagline}"[:5000]


def get_hashtags(niche: dict) -> str:
    tags = niche["tags"][:10] + BRAND_TAGS
    return " ".join(f"#{t}" for t in tags)


def get_tags_list(niche: dict) -> list[str]:
    """Return a flat list of tag strings for the YouTube API (≤30 items)."""
    base = ["future of work", "future of money", niche["name"].lower()]
    niche_tags = [t.lower().replace("#", "") for t in niche["tags"]]
    brand = [t.lower() for t in BRAND_TAGS]
    seen, result = set(), []
    for tag in base + niche_tags + brand:
        if tag not in seen:
            seen.add(tag)
            result.append(tag)
        if len(result) == 30:
            break
    return result
