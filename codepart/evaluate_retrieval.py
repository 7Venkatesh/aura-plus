
import json
import time
from pathlib import Path

from retrieval import retrieve_similar_tickets

BASE_DIR = Path(__file__).resolve().parent

with open(
    BASE_DIR / "evaluation_tickets.json",
    encoding="utf-8"
) as f:
    tickets = json.load(f)

THRESHOLDS = [
    0.65, 0.70, 0.75, 0.80, 0.85, 0.90
]

results = []

print("=" * 60)
print("AURAPLUS - RETRIEVAL EVALUATION")
print("=" * 60)

for i, ticket in enumerate(tickets, start=1):

    for attempt in range(5):
        try:
            matches = retrieve_similar_tickets(
                ticket["title"],
                ticket["description"]
            )
            break

        except Exception as error:
            if attempt == 4:
                raise

            print("Temporary failure:", error)
            time.sleep(15 * (attempt + 1))

    expected = ticket["subcategory"]

    evaluated_matches = [
        {
            "source_ticket_id": m["source_ticket_id"],
            "similarity": m["similarity"],
            "subcategory": m["subcategory"],
            "relevant": m["subcategory"] == expected
        }
        for m in matches
    ]

    results.append({
        "evaluation_ticket_id": ticket["source_ticket_id"],
        "expected_subcategory": expected,
        "matches": evaluated_matches
    })

    print(
        f"Evaluated {i}/{len(tickets)} | "
        f"{expected} | "
        f"Top score: "
        f"{matches[0]['similarity'] if matches else 0:.4f}"
    )

    time.sleep(3)

# Retrieval metrics
n = len(results)

top1_accuracy = sum(
    bool(r["matches"]) and r["matches"][0]["relevant"]
    for r in results
) / n

hit_at_5 = sum(
    any(m["relevant"] for m in r["matches"])
    for r in results
) / n

precision_at_5 = sum(
    sum(m["relevant"] for m in r["matches"]) / 5
    for r in results
) / n

print("\nRETRIEVAL METRICS")
print(f"Top-1 Accuracy: {top1_accuracy:.2%}")
print(f"Hit@5: {hit_at_5:.2%}")
print(f"Precision@5: {precision_at_5:.2%}")

print("\nTHRESHOLD ANALYSIS")
print("-" * 75)

for threshold in THRESHOLDS:

    accepted_queries = 0
    relevant_queries = 0
    accepted_matches = 0
    relevant_matches = 0

    for result in results:

        qualified = [
            m for m in result["matches"]
            if m["similarity"] >= threshold
        ]

        if qualified:
            accepted_queries += 1

        if any(m["relevant"] for m in qualified):
            relevant_queries += 1

        accepted_matches += len(qualified)

        relevant_matches += sum(
            m["relevant"] for m in qualified
        )

    coverage = accepted_queries / n

    precision = (
        relevant_matches / accepted_matches
        if accepted_matches else 0
    )

    relevant_coverage = relevant_queries / n

    print(
        f"Threshold: {threshold:.2f} | "
        f"Coverage: {coverage:.2%} | "
        f"Precision: {precision:.2%} | "
        f"Relevant coverage: {relevant_coverage:.2%}"
    )

with open(
    BASE_DIR / "retrieval_evaluation_results.json",
    "w",
    encoding="utf-8"
) as f:
    json.dump(results, f, indent=2)

print("\nEVALUATION COMPLETED")
