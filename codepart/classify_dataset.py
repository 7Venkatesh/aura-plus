
import json
from pathlib import Path
from collections import Counter

BASE_DIR = Path(__file__).resolve().parent

INPUT_FILE = BASE_DIR / "historical_tickets_updated.json"
OUTPUT_FILE = BASE_DIR / "historical_tickets_classified.json"

TAXONOMY = {
    "ALP": ("Access Management", "Account Lockout"),
    "AIT": ("API & Integration", "API Timeout"),
    "CES": ("Security", "TLS Certificate Expiry"),
    "DCP": ("Endpoint Management", "Device Noncompliance"),
    "DRF": ("Network", "DNS Resolution Failure"),
    "EDE": ("Security", "BitLocker Encryption"),
    "LPD": ("Endpoint Management", "Laptop Performance"),
    "OES": ("Email & Collaboration", "Outlook Synchronization"),
    "PDQ": ("Hardware & Printing", "Print Queue Failure"),
    "SDA": ("Access Management", "Shared Drive Permission"),
    "SIB": ("Software", "Installation Blocked"),
    "SML": ("Access Management", "MFA / SSO Failure"),
    "VDA": ("Network", "VPN Disconnection"),
    "WCI": ("Network", "Wi-Fi Connectivity"),
}

with INPUT_FILE.open("r", encoding="utf-8") as f:
    records = json.load(f)

category_counts = Counter()
subcategory_counts = Counter()

for record in records:
    record_id = record.get("record_id", "")
    parts = record_id.split("-")

    prefix = parts[1] if len(parts) >= 3 else ""

    category, subcategory = TAXONOMY.get(
        prefix,
        ("Other", "Unclassified")
    )

    record["category"] = category
    record["subcategory"] = subcategory

    category_counts[category] += 1
    subcategory_counts[subcategory] += 1

with OUTPUT_FILE.open("w", encoding="utf-8") as f:
    json.dump(records, f, indent=2, ensure_ascii=False)

print("=" * 60)
print("AURAPLUS - DATASET CLASSIFICATION")
print("=" * 60)

print("\nTotal tickets:", len(records))

print("\nCATEGORY DISTRIBUTION:")
for category, count in category_counts.most_common():
    print(f"{category}: {count}")

print("\nSUBCATEGORY DISTRIBUTION:")
for subcategory, count in subcategory_counts.most_common():
    print(f"{subcategory}: {count}")

print("\nUnclassified:", subcategory_counts["Unclassified"])

assert sum(category_counts.values()) == len(records)
assert all("category" in r for r in records)
assert all("subcategory" in r for r in records)

print("\nValidation successful.")
print("Output file:", OUTPUT_FILE)
