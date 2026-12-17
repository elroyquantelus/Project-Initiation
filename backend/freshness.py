"""freshness: how old is a test stamp, and is it a problem. Shared by recheck.py and the file checks."""
import datetime

DEFAULT_MAX_AGE_DAYS = 7


def max_age(bank):
    return int((bank.get("_meta") or {}).get("maxAgeDays", DEFAULT_MAX_AGE_DAYS))


def age_days(entry, today=None):
    """Days since the entry last passed or was last tested. None when it was never tested."""
    stamps = [entry[k] for k in ("lastTested", "verifiedOn") if entry.get(k)]
    if not stamps:
        return None
    today = today or datetime.date.today()
    return (today - datetime.date.fromisoformat(max(stamps))).days  # the newest stamp counts


def is_due(entry, limit, today=None):
    age = age_days(entry, today)
    return age is None or age >= limit


def problem(entry, limit, today=None):
    """A short sentence when the entry should not be trusted as is, else None."""
    if entry.get("status") == "stale":
        return f"marked STALE (last tested {entry.get('lastTested')}: {entry.get('result')})"
    age = age_days(entry, today)
    if age is not None and age >= limit:
        return f"last tested {age} days ago (limit {limit})"
    return None


def badge(entry, limit, today=None):
    """What the UI shows on a kit card: {state, ageDays, limit, text}.
    failed = marked stale (a re-check failed), old = past the age limit, untested = no date, fresh = inside the limit."""
    age = age_days(entry, today)
    if entry.get("status") == "stale":
        state, text = "failed", f"Failed its last re-test ({entry.get('lastTested')}). Do not trust it."
    elif age is None:
        state, text = "untested", "Never tested"
    elif age >= limit:
        state, text = "old", f"Last tested {age} days ago (limit {limit}). Re-test it."
    else:
        state, text = "fresh", "Tested today" if age == 0 else f"Tested {age} day{'s' if age != 1 else ''} ago"
    return {"state": state, "ageDays": age, "limit": limit, "text": text}
