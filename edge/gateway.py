"""
gateway.py

Enterprise-grade API gateway for
the Auto-Analyst platform.

Purpose:
--------
Acts as the secure external entry point
for the entire multi-agent AI runtime.

Responsibilities:
-----------------
1. Receive API requests
2. Validate incoming payloads
3. Execute security checks
4. Apply rate limiting
5. Generate request tracing
6. Trigger orchestrator
7. Handle failures gracefully
8. Return structured AI responses
9. Enable observability/auditing
10. Support enterprise monitoring

Architecture:
-------------
Client
   ↓
Gateway
   ↓
Validation
   ↓
Security Guard
   ↓
Rate Limiter
   ↓
Orchestrator
   ↓
Decision Engine
   ↓
Observability Layer
"""

import os
import re
import traceback
import uuid
from pathlib import Path
from typing import Optional, Dict, Any,List
from fastapi import UploadFile, File

from fastapi import (
    APIRouter,
    HTTPException,
    Request,
    status
)

from fastapi.responses import JSONResponse

from pydantic import (
    BaseModel,
    Field
)

# =====================================
# Layer 1 → Input Guard
# =====================================
from app.layer1_input_guard.validator import (
    InputValidator
)

from app.layer1_input_guard.security import (
    SecurityGuard
)

# =====================================
# Layer 6 → Orchestrator
# =====================================
from app.layer6_orchestrator.orchestrator import (
    Orchestrator
)

# =====================================
# Observability
# =====================================
from app.layer8_observability.logger import (
    PipelineLogger
)

from app.layer8_observability.metrics import (
    MetricsCollector
)

from app.layer8_observability.db_store import (
    DatabaseStore
)
from app.service.document_ingestion import DocumentIngestionService

# =====================================
# Router
# =====================================
router = APIRouter()

# =====================================
# System Components
# =====================================
orchestrator = Orchestrator(
    provider="groq"
)

db_store = DatabaseStore()

# =====================================
# Request Schema
# =====================================
class ChatMessage(BaseModel):
    role: str
    content: str


class AnalyzeRequest(BaseModel):

    query: str = Field(
        ...,
        min_length=InputValidator.MIN_QUERY_LENGTH,
        max_length=InputValidator.MAX_QUERY_LENGTH
    )

    # Must be a value InputValidator accepts, so that a request
    # which omits the field is valid.
    verification_mode: Optional[
        str
    ] = "hard"

    messages: List[ChatMessage] = Field(
        default_factory=list
    )

# =====================================
# Response Schema
# =====================================
class AnalyzeResponse(BaseModel):

    status: str

    gateway_query_id: str

    processing_time_seconds: float

    pipeline_result: Dict[str, Any]

# =====================================
# Health Check
# =====================================
@router.get("/health")
async def health_check():
    """
    System health endpoint.
    """

    return {
        "status": "healthy",

        "service": "Auto-Analyst",

        "version": "1.0.0"
    }

# =====================================
# Readiness Check
# =====================================
@router.get("/ready")
async def readiness_check():
    """
    Kubernetes/container readiness check.
    """

    return {
        "ready": True
    }

# =====================================
# Main Analyze Endpoint
# =====================================
@router.post(
    "/analyze",
    response_model=AnalyzeResponse
)
def analyze_query(
    request_data: AnalyzeRequest,
    request: Request
):
    """
    Main AI orchestration endpoint.

    Declared as a plain `def` on purpose: the pipeline is blocking
    (embedding, vector search, LLM call), and FastAPI runs sync
    endpoints in a thread pool so one slow request does not stall
    the event loop for everyone else.
    """

    # =================================
    # Gateway Metrics
    # =================================
    gateway_metrics = (
        MetricsCollector()
    )

    gateway_metrics.start_timer()

    # =================================
    # Query ID
    # =================================
    gateway_query_id = str(
        uuid.uuid4()
    )

    # =================================
    # Client Info
    # =================================
    client_ip = (
        request.client.host
        if request.client
        else "unknown"
    )

    user_agent = request.headers.get(
        "user-agent",
        "unknown"
    )

    try:

        # ==============================
        # Extract Payload
        # ==============================
        raw_query = (
            request_data.query
        )

        raw_mode = (
            request_data
            .verification_mode
        )

        # ==============================
        # Input Validation
        # ==============================
        validated_query = (
            InputValidator
            .validate_query(
                raw_query
            )
        )

        validated_mode = (
            InputValidator
            .validate_verification_mode(
                raw_mode
            )
        )

        # ==============================
        # Security Scan
        # ==============================
        SecurityGuard.scan_query(
            validated_query
        )

        # ==============================
        # Gateway Logging
        # ==============================
        PipelineLogger.log_step(
            query_id=(
                gateway_query_id
            ),

            step_name="gateway_request",

            status="received",

            metadata={
                "client_ip":
                    client_ip,

                "user_agent":
                    user_agent,

                "verification_mode":
                    validated_mode
            }
        )

        # ==============================
        # Execute Orchestrator
        # ==============================
        pipeline_result = (
            orchestrator.execute(
                 query=validated_query,

                verification_mode=validated_mode,

                messages=request_data.messages
            )
        )

        # ==============================
        # Stop Metrics
        # ==============================
        gateway_metrics.stop_timer()

        processing_time = (
            gateway_metrics
            .get_execution_time()
        )

        # ==============================
        # Success Logging
        # ==============================
        PipelineLogger.log_execution(
            query_id=(
                gateway_query_id
            ),

            log_data={

                "gateway_status":
                    "success",

                "processing_time":
                    processing_time,

                "pipeline_result":
                    pipeline_result
            }
        )

        # ==============================
        # Save Gateway Event
        # ==============================
        db_store.save_event(
            query_id=(
                gateway_query_id
            ),

            event_name=
            "gateway_success",

            metadata={
                "processing_time":
                    processing_time,

                "client_ip":
                    client_ip
            }
        )

        # ==============================
        # Final API Response
        # ==============================
        return AnalyzeResponse(

            status="completed",

            gateway_query_id=
            gateway_query_id,

            processing_time_seconds=
            processing_time,

            pipeline_result=
            pipeline_result
        )

    # =================================
    # HTTP Errors
    # =================================
    except HTTPException as error:

        PipelineLogger.log_error(
            query_id=gateway_query_id,

            error=error,

            context={
                "client_ip":
                    client_ip
            }
        )

        raise error

    # =================================
    # Internal Errors
    # =================================
    except Exception as error:

        gateway_metrics.stop_timer()

        PipelineLogger.log_error(
            query_id=gateway_query_id,

            error=error,

            context={
                "traceback":
                    traceback.format_exc(),

                "query":
                    request_data.query
            }
        )

        db_store.save_error(
            query_id=
            gateway_query_id,

            error_type=
            type(error).__name__,

            error_message=
            str(error),

            traceback_data=
            traceback.format_exc()
        )

        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,

            content={

                "status":
                    "failed",

                "gateway_query_id":
                    gateway_query_id,

                "message":
                    "Internal server error.",

                "processing_time_seconds":
                    gateway_metrics
                    .get_execution_time()
            }
        )
# =====================================
# Document Upload
# =====================================
UPLOAD_DIR = Path("data/uploads")

ALLOWED_UPLOAD_EXTENSIONS = {".pdf", ".txt"}

MAX_UPLOAD_BYTES = 20 * 1024 * 1024  # 20 MB


def safe_upload_name(filename: Optional[str]) -> str:
    """
    Turn a client-supplied file name into a safe local name.

    The name comes from the request and cannot be trusted: a value
    such as "../../app/main.py" would otherwise write outside the
    upload folder. Only the final path component is kept, and only
    letters, digits, dot, dash, underscore and space survive.
    """

    # Take the last component for both / and \ separators.
    name = re.split(r"[\\/]", filename or "")[-1]

    name = re.sub(r"[^A-Za-z0-9._ -]", "_", name).strip(" .")

    if not name:
        raise HTTPException(
            status_code=400,
            detail={
                "status": "error",
                "message": "Invalid file name."
            }
        )

    return name


@router.post("/upload")
def upload_document(
    file: UploadFile = File(...)
):
    """
    Upload and index a document.
    """

    file_name = safe_upload_name(file.filename)

    extension = Path(file_name).suffix.lower()

    # Reject unsupported types before anything is written to disk.
    if extension not in ALLOWED_UPLOAD_EXTENSIONS:
        raise HTTPException(
            status_code=415,
            detail={
                "status": "error",
                "message": (
                    f"Unsupported file type '{extension}'. "
                    f"Allowed: "
                    f"{sorted(ALLOWED_UPLOAD_EXTENSIONS)}"
                )
            }
        )

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

    file_path = UPLOAD_DIR / file_name

    # Read at most one byte over the limit to detect oversize files
    # without loading an arbitrarily large upload into memory.
    content = file.file.read(MAX_UPLOAD_BYTES + 1)

    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail={
                "status": "error",
                "message": (
                    "File is larger than "
                    f"{MAX_UPLOAD_BYTES // (1024 * 1024)} MB."
                )
            }
        )

    file_path.write_bytes(content)

    try:

        result = DocumentIngestionService().ingest(
            str(file_path)
        )

    except ValueError as error:

        # Raised for files with no extractable text.
        file_path.unlink(missing_ok=True)

        raise HTTPException(
            status_code=422,
            detail={
                "status": "error",
                "message": str(error)
            }
        )

    except Exception:

        file_path.unlink(missing_ok=True)

        raise

    return {
        "status": "uploaded",
        "file_name": file_name,
        "file_path": str(file_path),
        "ingestion": result
    }
