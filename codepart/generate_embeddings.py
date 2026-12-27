
import os
import json
import time
import hashlib
import numpy as np

from pathlib import Path
from dotenv import load_dotenv
from google import genai
from google.genai import types

# ==========================================
# CONFIGURATION
# ==========================================

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

API_KEY = os.getenv("GEMINI_API_KEY")

MODEL = os.getenv(
    "EMBEDDING_MODEL",
    "gemini-embedding-001"
)

DIMENSIONS = int(
    os.getenv("EMBEDDING_DIMENSIONS", "768")
)

BATCH_SIZE = int(
    os.getenv("EMBEDDING_BATCH_SIZE", "20")
)

MAX_RETRIES = int(
    os.getenv("MAX_RETRIES", "5")
)

INPUT_FILE = BASE_DIR / "historical_knowledge_base.json"

OUTPUT_FILE = BASE_DIR / "historical_tickets_embedded.json"

CHECKPOINT_FILE = BASE_DIR / "embedding_checkpoint.json"

if not API_KEY:
    raise ValueError("Missing GEMINI_API_KEY")

client = genai.Client(api_key=API_KEY)

# ==========================================
# LOAD DATASET
# ==========================================

with INPUT_FILE.open("r", encoding="utf-8") as f:
    records = json.load(f)

dataset_hash = hashlib.sha256(
    INPUT_FILE.read_bytes()
).hexdigest()

total_records = len(records)

assert total_records == 671, (
    f"Expected 671 historical records, got {total_records}"
)

record_ids = {
    r["source_ticket_id"] for r in records
}

assert len(record_ids) == total_records

# ==========================================
# CHECKPOINT MANAGEMENT
# ==========================================

def save_json(path, data):
    temp_path = path.with_suffix(".tmp")

    with temp_path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)

    temp_path.replace(path)


def save_checkpoint(results):
    save_json(
        CHECKPOINT_FILE,
        {
            "model": MODEL,
            "dimensions": DIMENSIONS,
            "task_type": "RETRIEVAL_DOCUMENT",
            "dataset_hash": dataset_hash,
            "records": results
        }
    )


completed = []

if CHECKPOINT_FILE.exists():

    with CHECKPOINT_FILE.open(
        "r", encoding="utf-8"
    ) as f:
        checkpoint = json.load(f)

    if (
        checkpoint["model"] != MODEL
        or checkpoint["dimensions"] != DIMENSIONS
        or checkpoint["dataset_hash"] != dataset_hash
        or checkpoint["task_type"] != "RETRIEVAL_DOCUMENT"
    ):
        raise ValueError(
            "Checkpoint configuration or dataset mismatch."
        )

    completed = checkpoint["records"]

completed_ids = {
    r["source_ticket_id"] for r in completed
}

assert len(completed_ids) == len(completed)
assert completed_ids.issubset(record_ids)

pending = [
    r for r in records
    if r["source_ticket_id"] not in completed_ids
]

# ==========================================
# VECTOR VALIDATION
# ==========================================

def normalize_vector(values):

    vector = np.asarray(values, dtype=np.float64)

    if vector.shape != (DIMENSIONS,):
        raise ValueError("Incorrect embedding dimensions")

    if not np.isfinite(vector).all():
        raise ValueError("Invalid vector values")

    norm = np.linalg.norm(vector)

    if norm == 0:
        raise ValueError("Zero magnitude vector")

    return (vector / norm).tolist()

# ==========================================
# GEMINI EMBEDDING FUNCTION
# ==========================================

def embed_batch(texts):

    for attempt in range(MAX_RETRIES):

        try:

            response = client.models.embed_content(
                model=MODEL,
                contents=texts,
                config=types.EmbedContentConfig(
                    task_type="RETRIEVAL_DOCUMENT",
                    output_dimensionality=DIMENSIONS
                )
            )

            if len(response.embeddings) != len(texts):
                raise ValueError(
                    "Embedding response count mismatch"
                )

            return [
                normalize_vector(item.values)
                for item in response.embeddings
            ]

        except Exception as error:

            status = str(getattr(error, "code", ""))
            retryable = status in {
                "429", "500", "502", "503", "504"
            } or isinstance(
                error, (TimeoutError, ConnectionError)
            )

            if not retryable:
                raise

            if attempt == MAX_RETRIES - 1:
                raise

            wait_time = min(15 * (2 ** attempt), 120)

            print(
                f"\nTemporary API error. "
                f"Retrying in {wait_time} seconds."
            )

            time.sleep(wait_time)

# ==========================================
# GENERATE EMBEDDINGS
# ==========================================

print("=" * 60)
print("AURAPLUS - EMBEDDING GENERATION")
print("=" * 60)

print("Model:", MODEL)
print("Dimensions:", DIMENSIONS)
print("Total records:", total_records)
print("Already completed:", len(completed))
print("Pending records:", len(pending))
print("Batch size:", BATCH_SIZE)

start_time = time.time()

try:

    for start in range(0, len(pending), BATCH_SIZE):

        batch = pending[start:start + BATCH_SIZE]

        texts = [
            record["embedding_text"]
            for record in batch
        ]

        vectors = embed_batch(texts)

        for record, vector in zip(batch, vectors):

            embedded_record = dict(record)

            embedded_record["embedding"] = vector
            embedded_record["embedding_model"] = MODEL
            embedded_record["embedding_dimensions"] = DIMENSIONS

            completed.append(embedded_record)

        save_checkpoint(completed)

        percentage = len(completed) / total_records * 100

        print(
            f"Completed: {len(completed)}/{total_records} "
            f"({percentage:.2f}%)"
        )

        time.sleep(2)

except KeyboardInterrupt:

    print("\nInterrupted by user.")
    print("Completed batches saved. Run again to resume.")
    raise SystemExit(0)

except Exception as error:

    print("\nEmbedding generation stopped.")
    print("Error:", error)
    print("Completed batches saved.")
    raise

# ==========================================
# FINAL VALIDATION
# ==========================================

assert len(completed) == total_records

assert {
    r["source_ticket_id"] for r in completed
} == record_ids

for record in completed:

    vector = np.asarray(record["embedding"])

    assert vector.shape == (DIMENSIONS,)
    assert np.isfinite(vector).all()
    assert np.isclose(np.linalg.norm(vector), 1.0)

save_json(OUTPUT_FILE, completed)

elapsed = time.time() - start_time

print("\n" + "=" * 60)
print("EMBEDDING GENERATION SUCCESSFUL")
print("=" * 60)

print("Total embedded tickets:", len(completed))
print("Dimensions per ticket:", DIMENSIONS)
print("Total vector components:", len(completed) * DIMENSIONS)
print("Elapsed time:", round(elapsed, 2), "seconds")
print("Output file:", OUTPUT_FILE)
print("File size:", round(
    OUTPUT_FILE.stat().st_size / (1024 * 1024), 2
), "MB")
