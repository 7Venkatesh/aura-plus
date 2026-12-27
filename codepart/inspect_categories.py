
import json
from collections import Counter
from pathlib import Path

DATA_PATH = Path(__file__).resolve().parent / \
    "historical_tickets_updated.json"

with open(DATA_PATH, "r", encoding="utf-8") as f:
    tickets = json.load(f)

applications = Counter()
priorities = Counter()
titles = Counter()
statuses = Counter()

for record in tickets:
    ticket = record.get("ticket") or {}

    for app in ticket.get("applications") or []:
        applications[str(app)] += 1

    priorities[record.get("assigned_priority", "Unknown")] += 1

    title = ticket.get("submitted_title") or ""
    titles[title.lower().strip()] += 1

    statuses[str(record.get("status"))] += 1

print("=" * 60)
print("AURAPLUS - CATEGORY ANALYSIS")
print("=" * 60)

print("\nTotal tickets:", len(tickets))

print("\nPRIORITY DISTRIBUTION:")
for priority, count in priorities.most_common():
    print(f"{priority}: {count}")

print("\nAPPLICATION DISTRIBUTION:")
for app, count in applications.most_common():
    print(f"{app}: {count}")

print("\nTOP 50 ISSUE TITLES:")
for title, count in titles.most_common(50):
    print(f"{title}: {count}")

print("\nSTATUS DISTRIBUTION:")
for status, count in statuses.most_common():
    print(f"{status}: {count}")

print("\nUnique issue titles:", len(titles))
print("Unique applications:", len(applications))
