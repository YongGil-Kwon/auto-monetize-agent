import json
from datetime import date, datetime, timedelta

import config

HISTORY_FILE = config.STATE_DIR / "history.json"


def _load() -> dict:
    if not HISTORY_FILE.exists():
        return {"used_niches": {}}
    with open(HISTORY_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def _save(data: dict) -> None:
    config.STATE_DIR.mkdir(parents=True, exist_ok=True)
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def recently_used_niches(cooldown_days: int = config.NICHE_COOLDOWN_DAYS) -> set:
    data = _load()
    cutoff = date.today() - timedelta(days=cooldown_days)
    used = set()
    for niche, last_used in data.get("used_niches", {}).items():
        try:
            last_date = datetime.strptime(last_used, "%Y-%m-%d").date()
        except ValueError:
            continue
        if last_date >= cutoff:
            used.add(niche)
    return used


def mark_niche_used(niche: str) -> None:
    data = _load()
    data.setdefault("used_niches", {})[niche] = date.today().isoformat()
    _save(data)


def least_recently_used(candidates: list) -> str:
    """Fallback picker: returns the candidate never used, or used longest ago."""
    data = _load()
    used = data.get("used_niches", {})

    def sort_key(keyword: str):
        last_used = used.get(keyword)
        if not last_used:
            return "0000-00-00"
        return last_used

    return sorted(candidates, key=sort_key)[0]
