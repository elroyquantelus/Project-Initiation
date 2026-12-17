"""Self-check for freshness.badge. Run from backend/:  venv/bin/python -m tests.test_freshness"""
import datetime

import freshness

today = datetime.date(2026, 12, 17)
d = lambda n: (today - datetime.timedelta(days=n)).isoformat()
cases = [
    ({"lastTested": d(0)}, "fresh"),
    ({"lastTested": d(6)}, "fresh"),
    ({"lastTested": d(7)}, "old"),
    ({"verifiedOn": d(30), "lastTested": d(2)}, "fresh"),  # the newest stamp counts
    ({"lastTested": d(1), "status": "stale"}, "failed"),   # a failed re-test beats a recent date
    ({}, "untested"),
]
for entry, want in cases:
    got = freshness.badge(entry, 7, today)["state"]
    assert got == want, f"{entry}: wanted {want}, got {got}"
print(f"freshness.badge: {len(cases)} cases pass")
