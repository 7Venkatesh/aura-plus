
import os
from pathlib import Path
from dotenv import load_dotenv
from supabase import create_client

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

url = os.getenv("SUPABASE_URL")
key = os.getenv("SUPABASE_SECRET_KEY")

if not url or not key:
    raise ValueError("Missing Supabase credentials in .env")

supabase = create_client(url, key)

print("=" * 60)
print("AURAPLUS - SUPABASE CONNECTION TEST")
print("=" * 60)

response = supabase.table(
    "historical_tickets"
).select(
    "source_ticket_id",
    count="exact"
).limit(1).execute()

print("Database connection: SUCCESS")
print("Historical tickets table: ACCESSIBLE")
print("Current records:", response.count)

print("\nSUPABASE CONNECTION SUCCESSFUL")
