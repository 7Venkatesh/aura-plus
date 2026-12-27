
import json
from collections import Counter
from pathlib import Path

DATA_PATH = Path("data/historical_tickets.json")

with DATA_PATH.open("r", encoding="utf-8") as f:
    data = json.load(f)

print("=" * 60)
print("AURAPLUS - DATASET INSPECTION")
print("=" * 60)

print("\nTotal records:", len(data))

print("\nTop-level fields:")
print(list(data[0].keys()))

print("\nTicket fields:")
print(list((data[0].get("ticket") or {}).keys()))

print("\nRecord types:")
print(Counter(str(x.get("record_type")) for x in data))

print("\nStatus distribution:")
print(Counter(str(x.get("status")) for x in data))

print("\nPriority distribution:")
print(Counter(
    str((x.get("ticket") or {}).get("priority"))
    for x in data
))

print("\nMissing field counts:")
for field in data[0].keys():
    missing = sum(not x.get(field) for x in data)
    print(f"{field}: {missing}")

print("\nDuplicate record IDs:")
ids = [x.get("record_id") for x in data]
print(len(ids) - len(set(ids)))

print("\nRecords containing resolution steps:")
valid_resolutions = sum(
    bool((x.get("resolution") or {}).get("steps"))
    for x in data
    if isinstance(x.get("resolution"), dict)
)
print(valid_resolutions)

print("\nFirst record field structure:")
for key, value in data[0].items():
    print(f"\n{key}: {type(value).__name__}")

    if isinstance(value, dict):
        print("Nested fields:", list(value.keys()))

    elif isinstance(value, list):
        print("Number of elements:", len(value))

        if value and isinstance(value[0], dict):
            print("Element fields:", list(value[0].keys()))

print("\nInspection completed.")
