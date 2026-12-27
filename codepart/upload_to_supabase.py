
import os
import json
import time
import numpy as np

from pathlib import Path
from dotenv import load_dotenv
from supabase import create_client

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

URL = os.getenv("SUPABASE_URL")
KEY = os.getenv("SUPABASE_SECRET_KEY")

BATCH_SIZE = int(os.getenv("UPLOAD_BATCH_SIZE", "25"))
DIMENSIONS = 768

INPUT_FILE = BASE_DIR / "historical_tickets_embedded.json"

if not URL or not KEY:
    raise ValueError("Missing Supabase credentials")

supabase = create_client(URL, KEY)

# Load embedded dataset
with INPUT_FILE.open("r", encoding="utf-8") as f:
    records = json.load(f)

assert len(records) == 671

assert len({
    r["source_ticket_id"] for r in records
}) == len(records)

# Fields matching Supabase table
ALLOWED_FIELDS = {
    "source_ticket_id",
    "title",
    "description",
    "category",
    "subcategory",
    "priority",
    "original_priority",
    "applications",
    "status",
    "root_cause",
    "resolution_steps",
    "submitted_at",
    "embedding_text",
    "embedding",
    "embedding_model",
    "embedding_dimensions"
}

payload = []

# Validate every embedding
for record in records:

    vector = np.asarray(
        record["embedding"],
        dtype=np.float64
    )

    assert vector.shape == (DIMENSIONS,)
    assert np.isfinite(vector).all()
    assert np.isclose(np.linalg.norm(vector), 1.0)

    assert record["embedding_model"] == (
        "gemini-embedding-001"
    )

    row = {
        key: value
        for key, value in record.items()
        if key in ALLOWED_FIELDS
    }

    payload.append(row)

print("=" * 60)
print("AURAPLUS - SUPABASE DATA INGESTION")
print("=" * 60)

print("Total records:", len(payload))
print("Batch size:", BATCH_SIZE)

uploaded = 0
start_time = time.time()

# Upload records in batches
for start in range(0, len(payload), BATCH_SIZE):

    batch = payload[start:start + BATCH_SIZE]

    for attempt in range(3):

        try:

            supabase.table(
                "historical_tickets"
            ).upsert(
                batch,
                on_conflict="source_ticket_id"
            ).execute()

            break

        except Exception as error:

            print("Upload error:", error)

            if attempt == 2:
                raise

            time.sleep(5 * (attempt + 1))

    uploaded += len(batch)

    print(
        f"Uploaded: {uploaded}/{len(payload)} "
        f"({uploaded / len(payload) * 100:.2f}%)"
    )

# Verify database records
response = supabase.table(
    "historical_tickets"
).select(
    "source_ticket_id",
    count="exact"
).limit(1).execute()

database_count = response.count

print("\n" + "=" * 60)
print("SUPABASE UPLOAD COMPLETED")
print("=" * 60)

print("Records processed:", uploaded)
print("Total database records:", database_count)

if database_count == len(payload):
    print("Database count validation successful.")
else:
    print("WARNING: Database count differs from input.")

print(
    "Elapsed time:",
    round(time.time() - start_time, 2),
    "seconds"
)
