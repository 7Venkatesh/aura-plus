
import json
from pathlib import Path
from collections import Counter
from sklearn.model_selection import train_test_split

BASE_DIR = Path(__file__).resolve().parent

INPUT_FILE = BASE_DIR / "historical_tickets_cleaned.json"
HISTORY_FILE = BASE_DIR / "historical_knowledge_base.json"
EVAL_FILE = BASE_DIR / "evaluation_tickets.json"
TEST_FILE = BASE_DIR / "evaluation_inputs.json"

RANDOM_SEED = 42
TEST_SIZE = 74

with INPUT_FILE.open("r", encoding="utf-8") as f:
    records = json.load(f)

labels = [r["subcategory"] for r in records]

historical, evaluation = train_test_split(
    records,
    test_size=TEST_SIZE,
    random_state=RANDOM_SEED,
    stratify=labels
)

# Only information available for a new ticket
evaluation_inputs = [
    {
        "evaluation_id": f"EVAL-{i+1:03d}",
        "title": record["title"],
        "description": record["description"]
    }
    for i, record in enumerate(evaluation)
]

def save_json(path, data):
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

historical_ids = {
    r["source_ticket_id"] for r in historical
}

evaluation_ids = {
    r["source_ticket_id"] for r in evaluation
}

# Validate before saving
assert len(historical) + len(evaluation) == len(records)

assert historical_ids.isdisjoint(evaluation_ids)

assert len(historical_ids) == len(historical)
assert len(evaluation_ids) == len(evaluation)

assert set(r["subcategory"] for r in historical) == set(labels)
assert set(r["subcategory"] for r in evaluation) == set(labels)

save_json(HISTORY_FILE, historical)
save_json(EVAL_FILE, evaluation)
save_json(TEST_FILE, evaluation_inputs)

print("=" * 60)
print("AURAPLUS - DATASET SPLITTING")
print("=" * 60)

print("\nTotal tickets:", len(records))
print("Historical knowledge base:", len(historical))
print("Evaluation tickets:", len(evaluation))

print("\nHISTORICAL CATEGORY DISTRIBUTION:")
for category, count in Counter(
    r["category"] for r in historical
).most_common():
    print(f"{category}: {count}")

print("\nEVALUATION CATEGORY DISTRIBUTION:")
for category, count in Counter(
    r["category"] for r in evaluation
).most_common():
    print(f"{category}: {count}")

print("\nHistorical subcategories:",
      len(set(r["subcategory"] for r in historical)))

print("Evaluation subcategories:",
      len(set(r["subcategory"] for r in evaluation)))

print("Overlapping ticket IDs:",
      len(historical_ids & evaluation_ids))

print("\nValidation successful.")

print("\nGenerated files:")
print(HISTORY_FILE)
print(EVAL_FILE)
print(TEST_FILE)
