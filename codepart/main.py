
import os
import logging
import secrets
from pathlib import Path

from uuid import UUID
from typing import Optional, Literal

from dotenv import load_dotenv

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from fastapi.middleware.cors import CORSMiddleware

from pydantic import BaseModel, Field, field_validator

load_dotenv(os.getenv("AURA_ENV_FILE") or Path(__file__).with_name(".env"))

# =====================================================
# IMPORT AI MODULES
# =====================================================

from classifier import classify_ticket
from retrieval import retrieve_similar_tickets
from rag_engine import analyze_ticket

# =====================================================
# IMPORT DATABASE MODULE
# =====================================================

from database import (
    create_ticket,
    get_ticket,
    update_ticket,
    save_analysis,
    save_feedback,
    resolve_ticket,
    get_all_tickets,
    mark_failed,
    utc_now
)

# =====================================================
# LOGGING
# =====================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger("auraplus")

# =====================================================
# FASTAPI APPLICATION
# =====================================================

app = FastAPI(
    title="AuraPlus API",
    description=(
        "AI-powered IT Ticket Analysis and Resolution "
        "using Gemini, RAG and Supabase."
    ),
    version="2.0.0"
)

# =====================================================
# CORS CONFIGURATION
# =====================================================

configured_origins = os.getenv(
    "ALLOWED_ORIGINS",
    ""
)

origins = list(set([
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    *[
        origin.strip()
        for origin in configured_origins.split(",")
        if origin.strip()
    ]
]))

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"]
)

# Single-workspace access gate. No unauthenticated remote ticket access.
ACCESS_TOKEN = os.getenv("AURA_ACCESS_TOKEN", "")
APP_ENV = os.getenv("APP_ENV", "development").lower()
if APP_ENV == "production" and len(ACCESS_TOKEN) < 32:
    raise RuntimeError("Production requires an AURA_ACCESS_TOKEN of at least 32 characters.")
app.add_middleware(TrustedHostMiddleware, allowed_hosts=[
    "localhost", "127.0.0.1", "[::1]",
    *[h.strip() for h in os.getenv("AURA_ALLOWED_HOSTS", "").split(",") if h.strip()],
    *([os.environ["RENDER_EXTERNAL_HOSTNAME"]] if os.getenv("RENDER_EXTERNAL_HOSTNAME") else [])
])

@app.middleware("http")
async def protect_workspace(request: Request, call_next):
    if request.url.path.startswith("/api/") and request.method != "OPTIONS":
        if ACCESS_TOKEN:
            supplied = request.headers.get("authorization", "")
            if not secrets.compare_digest(supplied.encode(), ("Bearer " + ACCESS_TOKEN).encode()):
                return JSONResponse({"detail": "Workspace access required."}, status_code=401)
        elif request.client is None or request.client.host not in ("127.0.0.1", "::1"):
            return JSONResponse({"detail": "Local workspace only."}, status_code=403)
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response

DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"
if (DIST / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

# =====================================================
# REQUEST MODELS
# =====================================================

class TicketRequest(BaseModel):

    request_id: Optional[UUID] = None

    title: str = Field(
        min_length=3,
        max_length=300
    )

    description: str = Field(
        min_length=10,
        max_length=10000
    )

    @field_validator(
        "title",
        "description",
        mode="before"
    )
    @classmethod
    def strip_text(cls, value):

        if isinstance(value, str):
            return value.strip()

        return value


class FeedbackRequest(BaseModel):

    feedback: Literal[
        "Helpful",
        "Incorrect",
        "Unresolved"
    ]


class ResolutionRequest(BaseModel):

    actual_resolution: str = Field(
        min_length=10,
        max_length=10000
    )

    @field_validator(
        "actual_resolution",
        mode="before"
    )
    @classmethod
    def strip_resolution(cls, value):

        if isinstance(value, str):
            return value.strip()

        return value


# =====================================================
# ROOT ENDPOINT
# =====================================================

@app.get("/")
def home():

    if (DIST / "index.html").is_file():
        return FileResponse(DIST / "index.html")
    return {
        "application": "AuraPlus",
        "version": "2.0.0",
        "status": "running",
        "description": (
            "AI-powered IT Ticket Analysis "
            "and Resolution"
        ),
        "documentation": "/docs"
    }


# =====================================================
# HEALTH CHECK
# =====================================================

@app.get("/favicon.svg", include_in_schema=False)
def favicon():
    if (DIST / "favicon.svg").is_file():
        return FileResponse(DIST / "favicon.svg", media_type="image/svg+xml")
    raise HTTPException(404)

@app.get("/health")
def health():

    return {
        "status": "healthy",
        "service": "AuraPlus API",
        "timestamp": utc_now()
    }


@app.get("/ready")
def ready():
    """Check storage connectivity without returning ticket information."""
    try:
        get_all_tickets(limit=1)
    except Exception:
        return JSONResponse({"status": "unready"}, status_code=503)
    return {"status": "ready"}

# =====================================================
# CLASSIFICATION ENDPOINT
# =====================================================

@app.post("/api/classify")
def classify(request: TicketRequest):

    try:

        result = classify_ticket(
            request.title,
            request.description
        )

        status = (
            "success"
            if result.get("classification_status") == "success"
            else "degraded"
        )

        return {
            "status": status,
            "classification": result
        }

    except Exception:

        logger.exception(
            "Ticket classification failed"
        )

        raise HTTPException(
            status_code=503,
            detail="Classification service unavailable."
        )


# =====================================================
# SEMANTIC RETRIEVAL ENDPOINT
# =====================================================

@app.post("/api/retrieve")
def retrieve(request: TicketRequest):

    try:

        matches = retrieve_similar_tickets(
            request.title,
            request.description
        )

        safe_matches = []

        allowed_fields = [
            "rank",
            "source_ticket_id",
            "title",
            "category",
            "subcategory",
            "priority",
            "similarity",
            "passes_similarity_threshold"
        ]

        for match in matches:

            safe_matches.append({
                field: match.get(field)
                for field in allowed_fields
            })

        return {
            "status": "success",
            "retrieved_count": len(safe_matches),
            "historical_matches": safe_matches
        }

    except Exception:

        logger.exception(
            "Historical retrieval failed"
        )

        raise HTTPException(
            status_code=503,
            detail="Historical retrieval unavailable."
        )


# =====================================================
# COMPLETE AI ANALYSIS
# =====================================================

@app.post("/api/analyze")
def analyze(request: TicketRequest):

    request_id = None

    # -------------------------------------------------
    # STEP 1: CREATE OR UPDATE DATABASE TICKET
    # -------------------------------------------------

    try:

        if request.request_id is None:

            # New incident:
            # Generate a unique UUID and insert the ticket.

            ticket = create_ticket(
                request.title,
                request.description
            )

            request_id = ticket["request_id"]

            logger.info(
                "New ticket created: %s",
                request_id
            )

        else:

            # Existing incident:
            # Reuse the original request ID.

            request_id = str(request.request_id)

            existing = get_ticket(request_id)

            if existing is None:

                raise HTTPException(
                    status_code=404,
                    detail="Ticket not found."
                )

            if existing["status"] == "resolved":

                raise HTTPException(
                    status_code=409,
                    detail=(
                        "Resolved tickets cannot "
                        "be reanalyzed."
                    )
                )

            if existing["status"] == "processing":

                raise HTTPException(
                    status_code=409,
                    detail=(
                        "This ticket is already "
                        "being processed."
                    )
                )

            ticket = update_ticket(
                request_id,
                {
                    "title": request.title,
                    "description": request.description,
                    "status": "processing",
                    "feedback": None,
                    "analysis_result": None,
                    "recommended_at": None
                },
                expected_status=existing["status"]
            )

            logger.info(
                "Existing ticket reanalysis: %s",
                request_id
            )

    except HTTPException:

        raise

    except Exception:

        logger.exception(
            "Unable to create or update ticket"
        )

        raise HTTPException(
            status_code=503,
            detail="Unable to store ticket in database."
        )

    # -------------------------------------------------
    # STEP 2: RUN CLASSIFICATION AND RAG PIPELINE
    # -------------------------------------------------

    try:

        logger.info(
            "Starting AI analysis: %s",
            request_id
        )

        result = analyze_ticket(
            request.title,
            request.description
        )

        classification = (
            result.get("classification") or {}
        )

        resolution = (
            result.get("resolution") or {}
        )

        # Detect incomplete AI processing.

        degraded = bool(
            result.get("errors")
            or classification.get(
                "classification_status"
            ) != "success"
            or resolution.get(
                "resolution_status"
            ) != "success"
        )

        analysis_status = (
            "degraded" if degraded else "success"
        )

        # -------------------------------------------------
        # STEP 3: PREPARE COMPLETE RESPONSE
        # -------------------------------------------------

        response = {
            **result,

            "request_id": request_id,

            "status": analysis_status,

            "created_at": ticket["created_at"],

            "recommended_at": utc_now()
        }

        # -------------------------------------------------
        # STEP 4: SAVE GENERATED RESOLUTION TO DATABASE
        # -------------------------------------------------

        saved_ticket = save_analysis(
            request_id,
            response
        )

        # Confirm database update before reporting success.

        response["ticket_status"] = saved_ticket["status"]

        response["database_saved"] = True

        logger.info(
            "Analysis saved successfully: %s",
            request_id
        )

        logger.info(
            "Ticket status: %s",
            saved_ticket["status"]
        )

        # -------------------------------------------------
        # STEP 5: RETURN RESULTS TO FRONTEND
        # -------------------------------------------------

        return response

    except Exception:

        logger.exception(
            "AI analysis or database update failed: %s",
            request_id
        )

        # Preserve the submitted ticket even if AI fails.

        try:

            if request_id is not None:
                mark_failed(request_id)

        except Exception:

            logger.exception(
                "Unable to save ticket failure status"
            )

        raise HTTPException(
            status_code=503,
            detail={
                "message": (
                    "Ticket analysis or database "
                    "update failed."
                ),
                "request_id": request_id
            }
        )


# =====================================================
# GET ALL TICKETS
# =====================================================

@app.get("/api/tickets")
def ticket_history():

    try:

        tickets = get_all_tickets()

        return {
            "status": "success",
            "total_returned": len(tickets),
            "tickets": tickets
        }

    except Exception:

        logger.exception(
            "Unable to retrieve ticket history"
        )

        raise HTTPException(
            status_code=503,
            detail="Unable to retrieve ticket history."
        )


# =====================================================
# GET SPECIFIC TICKET
# =====================================================

@app.get("/api/tickets/{request_id}")
def ticket_details(request_id: UUID):

    try:

        ticket = get_ticket(
            str(request_id)
        )

        if ticket is None:

            raise HTTPException(
                status_code=404,
                detail="Ticket not found."
            )

        return ticket

    except HTTPException:

        raise

    except Exception:

        logger.exception(
            "Unable to retrieve ticket: %s",
            request_id
        )

        raise HTTPException(
            status_code=503,
            detail="Unable to retrieve ticket."
        )


# =====================================================
# SAVE USER FEEDBACK
# =====================================================

@app.post("/api/tickets/{request_id}/feedback")
def feedback(
    request_id: UUID,
    request: FeedbackRequest
):

    try:

        ticket = get_ticket(
            str(request_id)
        )

        if ticket is None:

            raise HTTPException(
                status_code=404,
                detail="Ticket not found."
            )

        if ticket["status"] not in ("awaiting_review", "clarification_required", "in_progress", "resolved"):

            raise HTTPException(
                status_code=409,
                detail="Feedback requires an available analysis."
            )

        saved = save_feedback(
            str(request_id),
            request.feedback
        )

        logger.info(
            "Feedback saved for ticket: %s",
            request_id
        )

        return {
            "status": "success",
            "request_id": str(request_id),
            "feedback": saved["feedback"],
            "database_saved": True
        }

    except HTTPException:

        raise

    except Exception:

        logger.exception(
            "Feedback update failed: %s",
            request_id
        )

        raise HTTPException(
            status_code=503,
            detail="Unable to save feedback."
        )


# =====================================================
# CONFIRM ACTUAL TICKET RESOLUTION
# =====================================================

@app.post("/api/tickets/{request_id}/resolve")
def confirm_resolution(
    request_id: UUID,
    request: ResolutionRequest
):

    try:

        ticket = get_ticket(
            str(request_id)
        )

        if ticket is None:

            raise HTTPException(
                status_code=404,
                detail="Ticket not found."
            )

        if ticket["status"] == "resolved":

            raise HTTPException(
                status_code=409,
                detail="Ticket is already resolved."
            )

        saved = resolve_ticket(
            str(request_id),
            request.actual_resolution
        )

        logger.info(
            "Ticket marked resolved: %s",
            request_id
        )

        return {
            "request_id": str(request_id),

            "status": saved["status"],

            "actual_resolution":
                saved["actual_resolution"],

            "resolved_at":
                saved["resolved_at"],

            "database_saved": True
        }

    except HTTPException:

        raise

    except ValueError as exc:

        raise HTTPException(
            status_code=409,
            detail=str(exc)
        )

    except Exception:

        logger.exception(
            "Resolution update failed: %s",
            request_id
        )

        raise HTTPException(
            status_code=503,
            detail="Unable to update ticket resolution."
        )


# =====================================================
# START FASTAPI SERVER
# =====================================================

if __name__ == "__main__":

    import uvicorn

    uvicorn.run(
        app,
        host="127.0.0.1",
        port=8000
    )
