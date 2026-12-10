"""
HTTP routes of the Auto-Analyst API.

    GET  /health    liveness check
    GET  /ready     readiness check
    POST /analyze   validate the question, run the pipeline, return
                    the answer with its verification report
    POST /upload    save a .pdf or .txt file and index it

Rate limiting and the API-key check are attached in app/main.py, so
they run before any route here.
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

from app.layer1_input_guard.validator import (
    InputValidator
)

from app.layer1_input_guard.security import (
    SecurityGuard
)

from app.layer6_orchestrator.orchestrator import (
    Orchestrator
)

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

router = APIRouter()

orchestrator = Orchestrator(
    provider="groq"
)

db_store = DatabaseStore()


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


class AnalyzeResponse(BaseModel):
    status: str
    gateway_query_id: str
    processing_time_seconds: float
    pipeline_result: Dict[str, Any]


@router.get("/health")
async def health_check():
    """Liveness check."""

    return {
        "status": "healthy",
        "service": "Auto-Analyst",
        "version": "1.0.0"
    }


@router.get("/ready")
async def readiness_check():
    """Readiness check."""

    return {
        "ready": True
    }


@router.post(
    "/analyze",
    response_model=AnalyzeResponse
)
def analyze_query(
    request_data: AnalyzeRequest,
    request: Request
):
    """
    Validate the question, run the pipeline and return the result.

    Declared as a plain `def` on purpose: the pipeline is blocking
    (embedding, vector search, LLM call), and FastAPI runs sync
    endpoints in a thread pool so one slow request does not stall
    the event loop for everyone else.
    """

    gateway_metrics = (
        MetricsCollector()
    )

    gateway_metrics.start_timer()

    gateway_query_id = str(
        uuid.uuid4()
    )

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
        raw_query = (
            request_data.query
        )

        raw_mode = (
            request_data
            .verification_mode
        )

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

        SecurityGuard.scan_query(
            validated_query
        )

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

        pipeline_result = (
            orchestrator.execute(
                 query=validated_query,
                verification_mode=validated_mode,
                messages=request_data.messages
            )
        )

        gateway_metrics.stop_timer()

        processing_time = (
            gateway_metrics
            .get_execution_time()
        )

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

        return AnalyzeResponse(
            status="completed",
            gateway_query_id=
            gateway_query_id,
            processing_time_seconds=
            processing_time,
            pipeline_result=
            pipeline_result
        )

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
    """Upload and index a document."""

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
