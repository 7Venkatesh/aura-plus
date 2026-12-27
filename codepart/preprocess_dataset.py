
import json
import re
from pathlib import Path
from collections import Counter

BASE_DIR = Path(__file__).resolve().parent

INPUT_FILE = BASE_DIR / "historical_tickets_classified.json"
OUTPUT_FILE = BASE_DIR / "historical_tickets_cleaned.json"
REVIEW_FILE = BASE_DIR / "preprocessing_review.json"

PATTERNS = [
    (r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b",
     "[EMAIL]"),

    (r"\b(?:\d{1,3}\.){3}\d{1,3}\b",
     "[IP_ADDRESS]"),

    (r"(?<!\w)(?:\+?1[-.\s]?)?(?:\(\d{3}\)|\d{3})[-.\s]?\d{3}[-.\s]?\d{4}(?!\w)",
     "[PHONE]"),

    (r"\b(?:EMP|E)[-\s]?\d{4,8}\b",
     "[EMPLOYEE_ID]"),

    (r"https?://[^\s<>\"']+",
     "[URL]"),

    (r"\b(?:WORKSTATION|IPHONE|LAPTOP|DESKTOP)-[A-Za-z0-9-]+\b",
     "[DEVICE_ID]"),

    (r"\b(?:RST|PRX)-\d+\b",
     "[TOKEN_ID]"),

    (r"\bCN=[^,\s]+(?:,(?:OU|DC)=[^,\s]+)+",
     "[DIRECTORY_ID]"),

    (r"\b(?:username|user ID)\s*[:=]\s*[\w.-]+",
     "[USER_ID]"),
]


def clean_text(value):
    if not isinstance(value, str):
        return ""

    text = value

    for pattern, replacement in PATTERNS:
        text = re.sub(
            pattern,
            replacement,
            text,
            flags=re.IGNORECASE
        )

    text = re.sub(r"\s+", " ", text)

    return text.strip()


with INPUT_FILE.open("r", encoding="utf-8") as f:
    records = json.load(f)

cleaned_records = []
review_records = []
seen_ids = set()
stats = Counter()

for record in records:

    record_id = record.get("record_id")
    ticket = record.get("ticket") or {}

    if not record_id:
        stats["missing_id"] += 1
        continue

    if record_id in seen_ids:
        stats["duplicate_id"] += 1
        continue

    seen_ids.add(record_id)

    title = clean_text(ticket.get("submitted_title"))
    description = clean_text(
        ticket.get("submitted_description")
    )

    category = record.get("category", "Other")
    subcategory = record.get("subcategory", "Unclassified")
    priority = record.get("assigned_priority", "")

    resolution = record.get("resolution") or {}
    steps = resolution.get("steps") or []

    resolution_steps = [
        clean_text(step)
        for step in steps
        if isinstance(step, str) and step.strip()
    ]

    issues = []

    if not title or not description:
        issues.append("Missing title or description")

    if category == "Other" or subcategory == "Unclassified":
        issues.append("Unclassified ticket")

    if priority not in {"High", "Medium", "Low"}:
        issues.append("Invalid priority")

    if not resolution_steps:
        issues.append("Missing resolution steps")

    status = str(record.get("status", "")).lower()

    if status not in {"closed", "resolved"}:
        issues.append("Ticket not closed or resolved")

    if issues:
        review_records.append({
            "record_id": record_id,
            "issues": issues
        })
        stats["requires_review"] += 1
        continue

    applications = [
        clean_text(app)
        for app in ticket.get("applications") or []
        if isinstance(app, str)
    ]

    cleaned_record = {
        "source_ticket_id": record_id,
        "title": title,
        "description": description,
        "category": category,
        "subcategory": subcategory,
        "priority": priority,
        "original_priority": ticket.get("priority"),
        "applications": applications,
        "status": status,
        "root_cause": clean_text(record.get("root_cause")),
        "resolution_steps": resolution_steps,
        "submitted_at": ticket.get("submitted_at"),
        "embedding_text": (
            f"Title: {title}\n"
            f"Description: {description}"
        )
    }

    cleaned_records.append(cleaned_record)
    stats["accepted"] += 1


with OUTPUT_FILE.open("w", encoding="utf-8") as f:
    json.dump(
        cleaned_records,
        f,
        indent=2,
        ensure_ascii=False
    )

with REVIEW_FILE.open("w", encoding="utf-8") as f:
    json.dump(review_records, f, indent=2)

assert len(cleaned_records) == len({
    r["source_ticket_id"] for r in cleaned_records
})

assert len(records) == (
    stats["accepted"]
    + stats["requires_review"]
    + stats["duplicate_id"]
    + stats["missing_id"]
)

print("=" * 60)
print("AURAPLUS - DATA PREPROCESSING")
print("=" * 60)

print("Original records:", len(records))
print("Accepted records:", stats["accepted"])
print("Duplicate IDs:", stats["duplicate_id"])
print("Missing IDs:", stats["missing_id"])
print("Requires review:", stats["requires_review"])

print("\nCATEGORY DISTRIBUTION:")
for category, count in Counter(
    r["category"] for r in cleaned_records
).most_common():
    print(f"{category}: {count}")

print("\nPRIORITY DISTRIBUTION:")
for priority, count in Counter(
    r["priority"] for r in cleaned_records
).most_common():
    print(f"{priority}: {count}")

print("\nValidation successful.")
print("Cleaned dataset:", OUTPUT_FILE)
print("Review report:", REVIEW_FILE)
