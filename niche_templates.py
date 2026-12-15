"""
Niche rotation templates for Future of Work and Money YouTube Shorts.
Weekday → niche → title/description/hashtag templates.
"""

from datetime import datetime

NICHES = {
    0: "Personal Finance for 20s and 30s",   # Monday
    1: "AI Tools for Side Hustles",           # Tuesday
    2: "Productivity Systems",                # Wednesday
    3: "Career Growth and Interview Skills",  # Thursday
    4: "Budget Tech and Digital Tools",       # Friday
    5: "Personal Finance for 20s and 30s",   # Saturday → fallback Mon niche
    6: "AI Tools for Side Hustles",           # Sunday → fallback Tue niche
}

NICHE_META = {
    "Personal Finance for 20s and 30s": {
        "title_prefix": "Money Move",
        "description_suffix": "Start your financial glow-up today. Future of Work and Money helps 20s and 30s build real wealth with practical money moves.",
        "hashtags": "#personalfinance #moneytips #financialfreedom #millennialmoney #moneymindset #budgeting #investing #wealthbuilding #moneyhabits #FutureOfWorkMoney",
        "tags": ["personal finance", "money tips", "financial freedom", "budgeting", "investing", "millennials", "wealth building", "money habits", "save money"],
    },
    "AI Tools for Side Hustles": {
        "title_prefix": "AI Side Hustle",
        "description_suffix": "Leverage AI to build income streams. Future of Work and Money shows you how to earn more with less effort using the latest AI tools.",
        "hashtags": "#AItools #sidehustle #makemoneyonline #aiforwork #passiveincome #digitalnomad #freelance #chatgpt #productivity #FutureOfWorkMoney",
        "tags": ["AI tools", "side hustle", "make money online", "passive income", "freelance", "chatgpt", "AI for work", "digital nomad", "online income"],
    },
    "Productivity Systems": {
        "title_prefix": "Productivity Hack",
        "description_suffix": "Work smarter, not harder. Future of Work and Money shares systems that top performers use to get more done in less time.",
        "hashtags": "#productivity #timemanagement #worksmarter #deepwork #gettingthingsdone #studytips #focushacks #productivitytips #lifehacks #FutureOfWorkMoney",
        "tags": ["productivity", "time management", "work smarter", "deep work", "getting things done", "focus hacks", "productivity tips", "life hacks", "efficiency"],
    },
    "Career Growth and Interview Skills": {
        "title_prefix": "Career Tip",
        "description_suffix": "Land the job and level up your career. Future of Work and Money gives you the interview edge and career strategies that actually work.",
        "hashtags": "#careertips #interviewtips #jobsearch #careergrowth #salary #linkedintips #resumetips #hiringnow #careerdevelopment #FutureOfWorkMoney",
        "tags": ["career tips", "interview tips", "job search", "career growth", "salary negotiation", "linkedin tips", "resume tips", "career development", "job hunting"],
    },
    "Budget Tech and Digital Tools": {
        "title_prefix": "Budget Tech Pick",
        "description_suffix": "Get the best tech without breaking the bank. Future of Work and Money finds tools and gadgets that maximize your productivity per dollar.",
        "hashtags": "#budgettech #techdeals #productivitytools #bestapps #softwaretools #digitaltoolkit #techforgrowth #appoftheday #savemoney #FutureOfWorkMoney",
        "tags": ["budget tech", "tech deals", "productivity tools", "best apps", "software tools", "digital toolkit", "tech for growth", "save money", "app review"],
    },
}


def get_todays_niche(weekday: int | None = None) -> str:
    """Return niche name for given weekday (0=Mon). Defaults to today."""
    if weekday is None:
        weekday = datetime.utcnow().weekday()
    return NICHES[weekday]


def get_niche_meta(niche: str) -> dict:
    return NICHE_META[niche]


def build_title(niche: str, hook: str) -> str:
    prefix = NICHE_META[niche]["title_prefix"]
    title = f"{prefix}: {hook}"
    # YouTube title max 100 chars; truncate and append #Shorts marker
    if len(title) > 90:
        title = title[:87] + "..."
    return title + " #Shorts"


def build_description(niche: str, caption: str, hashtags_override: str | None = None) -> str:
    suffix = NICHE_META[niche]["description_suffix"]
    hashtags = hashtags_override or NICHE_META[niche]["hashtags"]
    return f"{caption}\n\n{suffix}\n\n{hashtags}"


def build_tags(niche: str, extra_tags: list[str] | None = None) -> list[str]:
    base = list(NICHE_META[niche]["tags"])
    base.extend(["future of work", "money", "shorts", "youtube shorts"])
    if extra_tags:
        base.extend(extra_tags)
    seen = []
    for t in base:
        if t not in seen:
            seen.append(t)
    return seen[:30]  # YouTube cap
