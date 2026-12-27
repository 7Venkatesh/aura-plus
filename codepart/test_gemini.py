
import os
import numpy as np
from pathlib import Path
from dotenv import load_dotenv
from google import genai
from google.genai import types

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

API_KEY = os.getenv("GEMINI_API_KEY")
EMBEDDING_MODEL = os.getenv(
    "EMBEDDING_MODEL",
    "gemini-embedding-001"
)
DIMENSIONS = int(
    os.getenv("EMBEDDING_DIMENSIONS", "768")
)

if not API_KEY or API_KEY == "your_actual_api_key":
    raise ValueError("Configure GEMINI_API_KEY in .env")

client = genai.Client(api_key=API_KEY)

print("=" * 60)
print("AURAPLUS - GEMINI API TEST")
print("=" * 60)

print("\nChecking available models...")

models = list(client.models.list())

flash_models = []
embedding_models = []

for model in models:
    name = model.name or ""
    actions = model.supported_actions or []

    if "flash" in name.lower():
        if "generateContent" in actions:
            flash_models.append(name)

    if "embedding" in name.lower():
        embedding_models.append(name)

print("\nAVAILABLE FLASH MODELS:")
for name in flash_models:
    print(name)

print("\nAVAILABLE EMBEDDING MODELS:")
for name in embedding_models:
    print(name)

print("\nTesting embedding generation...")

response = client.models.embed_content(
    model=EMBEDDING_MODEL,
    contents=(
        "Title: VPN connection failure\n"
        "Description: VPN disconnects after password reset."
    ),
    config=types.EmbedContentConfig(
        task_type="RETRIEVAL_DOCUMENT",
        output_dimensionality=DIMENSIONS
    )
)

vector = np.asarray(
    response.embeddings[0].values,
    dtype=np.float64
)

assert len(vector) == DIMENSIONS
assert np.isfinite(vector).all()

norm = np.linalg.norm(vector)

assert norm > 0

vector = vector / norm

print("\nEmbedding model:", EMBEDDING_MODEL)
print("Embedding dimensions:", len(vector))
print("Normalized vector norm:", np.linalg.norm(vector))
print("First 5 values:", vector[:5].tolist())

print("\nGEMINI EMBEDDING TEST SUCCESSFUL")
