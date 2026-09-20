from fastapi import FastAPI, Header, HTTPException, Query, Request

from .document_ingestion import DocumentIngestionError, OCRUnavailableError, parse_document_bytes
from .model import build_model_client
from .pipeline import RedactionPipeline
from .policy import load_policy
from .schemas import HealthResponse, Mode, RedactFileResponse, RedactRequest, RedactResponse, VersionResponse
from .settings import get_settings
from .taxonomy import load_taxonomy

API_DESCRIPTION = """
Stable REST API for detecting personally identifiable information and returning
deterministic redaction results. Text requests are processed directly. File
requests first extract text from text, DOCX, PDF, or image inputs, then run the
same redaction pipeline over the parsed document text.
"""

OPENAPI_TAGS = [
    {"name": "health", "description": "Liveness, readiness, and deployed version metadata."},
    {"name": "redaction", "description": "Text and file PII detection/redaction endpoints."},
]

FILE_MODE_QUERY = Query(
    "block",
    description="Policy mode. Use 'block' for automatic masking and 'review' for lower-threshold human review.",
)
FILENAME_HEADER = Header(
    ...,
    alias="X-Filename",
    description="Original filename. The extension is used with Content-Type to choose a document parser.",
)


def create_app() -> FastAPI:
    settings = get_settings()
    taxonomy = load_taxonomy(settings.taxonomy_path)
    policy = load_policy(settings.policy_path)
    model_client = build_model_client(settings, taxonomy)
    pipeline = RedactionPipeline(model_client, taxonomy, policy, settings)

    app = FastAPI(
        title="PII Redaction API",
        summary="Detect and redact PII in text and common document formats.",
        description=API_DESCRIPTION,
        version="1.0.0",
        openapi_tags=OPENAPI_TAGS,
    )
    app.state.settings = settings
    app.state.taxonomy = taxonomy
    app.state.policy = policy
    app.state.pipeline = pipeline

    @app.get("/healthz", response_model=HealthResponse, tags=["health"], summary="Liveness check")
    def healthz() -> HealthResponse:
        return HealthResponse(status="ok")

    @app.get("/readyz", response_model=HealthResponse, tags=["health"], summary="Readiness check")
    def readyz() -> HealthResponse:
        return HealthResponse(status="ok")

    @app.get("/version", response_model=VersionResponse, tags=["health"], summary="Get deployed service versions")
    def version() -> VersionResponse:
        return VersionResponse(
            taxonomy_version=taxonomy.version,
            policy_version=policy.version,
            model_version=settings.model_version,
            model_backend=settings.model_backend,
        )

    @app.post(
        "/v1/redact",
        response_model=RedactResponse,
        tags=["redaction"],
        summary="Redact PII from plain text",
        responses={422: {"description": "Invalid request body, including empty text or unsupported mode."}},
    )
    def redact(request: RedactRequest) -> RedactResponse:
        return pipeline.redact(request.text, request.mode)

    @app.post(
        "/v1/redact-file",
        response_model=RedactFileResponse,
        tags=["redaction"],
        summary="Extract text from a file and redact PII",
        responses={
            400: {"description": "Empty file, unsupported file type, failed parsing, or text quality issue."},
            422: {"description": "Missing X-Filename header or unsupported mode."},
            503: {"description": "OCR dependency is unavailable for PDF/image parsing."},
        },
    )
    async def redact_file(
        request: Request,
        mode: Mode = FILE_MODE_QUERY,
        filename: str = FILENAME_HEADER,
    ) -> RedactFileResponse:
        content = await request.body()
        try:
            document = parse_document_bytes(
                content=content,
                filename=filename,
                content_type=request.headers.get("content-type"),
                settings=settings,
            )
        except OCRUnavailableError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        except DocumentIngestionError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        redaction = pipeline.redact(document.text, mode)
        return RedactFileResponse(document=document, redaction=redaction)

    return app


app = create_app()
