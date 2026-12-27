
import os
import numpy as np

from pathlib import Path
from dotenv import load_dotenv
from google import genai
from google.genai import types
from supabase import create_client

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_SECRET_KEY = os.getenv("SUPABASE_SECRET_KEY")

EMBEDDING_MODEL = os.getenv(
    "EMBEDDING_MODEL",
    "gemini-embedding-001"
)

DIMENSIONS = int(
    os.getenv("EMBEDDING_DIMENSIONS", "768")
)

TOP_K = int(os.getenv("TOP_K", "5"))

THRESHOLD = float(
    os.getenv("SIMILARITY_THRESHOLD", "0.85")
)

if not all([
    GEMINI_API_KEY,
    SUPABASE_URL,
    SUPABASE_SECRET_KEY
]):
    raise ValueError("Missing API credentials in .env")

gemini = genai.Client(api_key=GEMINI_API_KEY)

supabase = create_client(
    SUPABASE_URL,
    SUPABASE_SECRET_KEY
)


# Generate query embedding
def generate_query_embedding(title, description):

    text = (
        f"Title: {title.strip()}\n"
        f"Description: {description.strip()}"
    )

    response = gemini.models.embed_content(
        model=EMBEDDING_MODEL,
        contents=text,
        config=types.EmbedContentConfig(
            task_type="RETRIEVAL_QUERY",
            output_dimensionality=DIMENSIONS
        )
    )

    vector = np.asarray(
        response.embeddings[0].values,
        dtype=np.float64
    )

    if vector.shape != (DIMENSIONS,):
        raise ValueError("Incorrect embedding dimensions")

    if not np.isfinite(vector).all():
        raise ValueError("Invalid embedding values")

    norm = np.linalg.norm(vector)

    if norm == 0:
        raise ValueError("Zero magnitude embedding")

    return (vector / norm).tolist()


# Retrieve Top-5 historical tickets
def retrieve_similar_tickets(title, description):

    if not title.strip() or not description.strip():
        raise ValueError("Title and description are required")

    embedding = generate_query_embedding(
        title,
        description
    )

    response = supabase.rpc(
        "match_historical_tickets",
        {
            "query_embedding": embedding,
            "match_count": TOP_K
        }
    ).execute()

    matches = response.data or []

    results = []

    for rank, match in enumerate(matches, start=1):

        similarity = float(match["similarity"])

        result = dict(match)

        result["rank"] = rank
        result["similarity"] = similarity

        result["passes_similarity_threshold"] = (
            similarity >= THRESHOLD
        )

        results.append(result)

    return results


# Standalone retrieval test
if __name__ == "__main__":

    print("=" * 60)
    print("AURAPLUS - SEMANTIC TICKET RETRIEVAL")
    print("=" * 60)

    title = input("\nEnter ticket title: ").strip()

    description = input(
        "Enter ticket description: "
    ).strip()

    print("\nGenerating query embedding...")
    print("Searching historical knowledge base...")

    results = retrieve_similar_tickets(
        title,
        description
    )

    print("\n" + "=" * 60)
    print("TOP 5 HISTORICAL MATCHES")
    print("=" * 60)

    for result in results:

        print("\nRank:", result["rank"])
        print("Ticket ID:", result["source_ticket_id"])
        print("Title:", result["title"])
        print("Category:", result["category"])
        print("Subcategory:", result["subcategory"])
        print("Priority:", result["priority"])

        print(
            "Cosine similarity:",
            round(result["similarity"], 4)
        )

        print(
            "Threshold:",
            "PASS"
            if result["passes_similarity_threshold"]
            else "FAIL"
        )

        print("-" * 60)

    candidates = [
        result for result in results
        if result["passes_similarity_threshold"]
    ]

    print("\nRETRIEVAL SUMMARY")
    print("Retrieved tickets:", len(results))
    print("Similarity threshold:", THRESHOLD)
    print("Threshold-passing candidates:", len(candidates))

    if candidates:
        print("Status: CANDIDATE EVIDENCE FOUND")
        print("Relevance and consistency checks required.")
    else:
        print("Status: WEAK OR NO HISTORICAL MATCH")
        print("Mandatory human review required.")

    print("\nRETRIEVAL TEST COMPLETED")
