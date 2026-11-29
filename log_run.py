import json
import os
from datetime import datetime, timezone


def main():
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "status": "success",
        "niche": None,
        "day": None,
        "title": None,
    }

    if os.path.exists("output/script.json"):
        try:
            with open("output/script.json") as f:
                script = json.load(f)
            entry["niche"] = script.get("niche")
            entry["day"] = script.get("day")
            entry["title"] = script.get("youtube_title", script.get("title"))
        except Exception as e:
            print(f"Warning: could not read script.json: {e}")

    log_path = "output/run_log.json"
    logs = []
    if os.path.exists(log_path):
        try:
            with open(log_path) as f:
                logs = json.load(f)
        except Exception:
            logs = []

    logs.append(entry)

    with open(log_path, "w") as f:
        json.dump(logs, f, indent=2)

    print(f"Run logged: {entry}")


if __name__ == "__main__":
    main()
