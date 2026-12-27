
import os
from datetime import datetime, timezone
from uuid import uuid4

from dotenv import load_dotenv
from supabase import create_client

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_SECRET_KEY = os.getenv("SUPABASE_SECRET_KEY")

if not SUPABASE_URL or not SUPABASE_SECRET_KEY:
    raise RuntimeError("Supabase credentials are missing.")

supabase = create_client(
    SUPABASE_URL,
    SUPABASE_SECRET_KEY
)

TABLE = "live_tickets"


def utc_now():
    return datetime.now(timezone.utc).isoformat()


# =====================================================
# CREATE NEW TICKET
# =====================================================

def create_ticket(title, description):

    request_id = str(uuid4())

    ticket = {
        "request_id": request_id,
        "title": title,
        "description": description,
        "status": "processing",
        "created_at": utc_now(),
        "updated_at": utc_now()
    }

    response = (
        supabase.table(TABLE)
        .insert(ticket)
        .execute()
    )

    if not response.data:
        raise RuntimeError("Ticket creation failed.")

    return response.data[0]


# =====================================================
# GET EXISTING TICKET
# =====================================================

def get_ticket(request_id):

    response = (
        supabase.table(TABLE)
        .select("*")
        .eq("request_id", request_id)
        .limit(1)
        .execute()
    )

    return response.data[0] if response.data else None


# =====================================================
# UPDATE EXISTING TICKET
# =====================================================

def update_ticket(request_id, values, expected_status=None):

    values = {
        **values,
        "updated_at": utc_now()
    }

    query = (
        supabase.table(TABLE)
        .update(values)
        .eq("request_id", request_id)
    )

    if expected_status is not None:
        query = query.eq("status", expected_status)

    response = query.execute()

    if not response.data:
        raise RuntimeError(
            "Ticket update failed or status changed."
        )

    return response.data[0]


# =====================================================
# SAVE AI ANALYSIS AND RECOMMENDATION
# =====================================================

def save_analysis(request_id, result):

    classification = result.get("classification") or {}
    retrieval = result.get("retrieval") or {}
    resolution = result.get("resolution") or {}
    review = result.get("review") or {}

    mode = resolution.get("resolution_mode")

    if mode == "clarification_required":
        status = "clarification_required"

    elif mode in ("grounded", "tentative"):
        status = "awaiting_review"

    else:
        status = "failed"

    values = {
        "category": classification.get("category"),
        "subcategory": classification.get("subcategory"),
        "priority": classification.get("priority"),

        "classification_confidence":
            classification.get("confidence"),

        "status": status,

        "issue_summary":
            resolution.get("issue_summary"),

        "possible_root_cause":
            resolution.get("possible_root_cause"),

        "resolution_mode": mode,

        "recommended_resolution":
            resolution.get("resolution_steps", []),

        "historical_matches":
            retrieval.get("historical_matches", []),

        "citations":
            resolution.get("citations", []),

        "mandatory_human_review":
            review.get("mandatory_human_review", True),

        "analyst_approval_required": True,

        "processing_time_seconds":
            result.get("processing_time_seconds"),

        "recommended_at":
            result.get("recommended_at"),

        "analysis_result": result
    }

    return update_ticket(
        request_id,
        values,
        expected_status="processing"
    )


# =====================================================
# SAVE USER FEEDBACK
# =====================================================

def save_feedback(request_id, feedback):

    allowed = {"Helpful", "Incorrect", "Unresolved"}

    if feedback not in allowed:
        raise ValueError("Invalid feedback.")

    ticket = get_ticket(request_id)
    if ticket is None or ticket["status"] not in ("awaiting_review", "clarification_required", "in_progress", "resolved"):
        raise ValueError("Feedback requires a completed analysis.")
    return update_ticket(request_id, {"feedback":feedback}, expected_status=ticket["status"])


# =====================================================
# CONFIRM ACTUAL RESOLUTION
# =====================================================

def resolve_ticket(request_id, actual_resolution):

    ticket = get_ticket(request_id)

    if ticket is None:
        raise ValueError("Ticket not found.")

    if ticket["status"] not in (
        "awaiting_review",
        "in_progress",
        "clarification_required"
    ):
        raise ValueError(
            "Ticket cannot be resolved in its current state."
        )

    if not actual_resolution.strip():
        raise ValueError("Actual resolution is required.")

    return update_ticket(
        request_id,
        {
            "status": "resolved",
            "actual_resolution": actual_resolution.strip(),
            "resolved_at": utc_now()
        },
        expected_status=ticket["status"]
    )


# =====================================================
# GET TICKET HISTORY
# =====================================================

def get_all_tickets(limit=100):

    response = (
        supabase.table(TABLE)
        .select(
            "request_id,title,category,subcategory,"
            "priority,status,created_at,"
            "recommended_at,resolved_at"
        )
        .order("created_at", desc=True)
        .limit(limit)
        .execute()
    )

    return response.data


# =====================================================
# RECORD PROCESSING FAILURE
# =====================================================

def mark_failed(request_id):

    return update_ticket(
        request_id,
        {"status": "failed"},
        expected_status="processing"
    )
