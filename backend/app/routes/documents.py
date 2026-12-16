
import logging
import time
from typing import Any

from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from pydantic import BaseModel, Field

from backend.app.services.document_extractor import extract_text
from backend.app.services.document_service import save_uploaded_document
from backend.app.services.retrieval_service import retrieve_relevant_chunks
from backend.app.services.ingestion_service import ingest_document
from backend.app.services.analytics_service import (
    record_query_event,
    get_analytics_overview,
    get_query_events,
    detect_knowledge_gaps,
)
from backend.app.agents.orchestration_agent import process_query

from backend.app.services.evaluation_service import (
    run_retrieval_evaluation,
)



logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/documents",
    tags=["Documents"],
)


# ============================================================
# REQUEST MODELS
# ============================================================

class RetrievalRequest(BaseModel):
    query: str = Field(..., min_length=1)
    top_k: int = Field(default=5, ge=1, le=10)


class AskRequest(BaseModel):
    query: str = Field(..., min_length=1)
    top_k: int = Field(default=5, ge=1, le=10)

    conversation_id: str | None = None
    clarification_response: str | None = None
    cancel_clarification: bool = False


# ============================================================
# M4.1 - ANALYTICS HELPER FUNCTIONS
# ============================================================

def _as_dict(value: Any) -> dict:
    """Safely convert a value to a dictionary."""

    if isinstance(value, dict):
        return value

    if hasattr(value, "model_dump"):
        try:
            return value.model_dump()
        except Exception:
            return {}

    if hasattr(value, "dict"):
        try:
            return value.dict()
        except Exception:
            return {}

    return {}


def _get_retrieval_items(retrieval: Any) -> list:
    """Extract retrieved chunks/documents from different result formats."""

    if isinstance(retrieval, list):
        return retrieval

    retrieval_dict = _as_dict(retrieval)

    for key in ("results", "chunks", "documents", "retrieved_chunks"):
        value = retrieval_dict.get(key)

        if isinstance(value, list):
            return value

    return []


def _get_query_type(classification: Any) -> str:
    """Extract the query type from the classification result."""

    classification_dict = _as_dict(classification)

    for key in ("query_type", "type", "intent", "category"):
        value = classification_dict.get(key)

        if isinstance(value, str) and value.strip():
            return value.strip().lower()

    return "unknown"


def _get_confidence(response: Any, retrieval: Any) -> float | None:
    """
    Extract retrieval confidence.

    Prefer retrieval-agent confidence. If it is missing or zero while
    retrieved results contain valid relevance scores, calculate the
    average from those scores.
    """

    retrieval_dict = _as_dict(retrieval)
    response_dict = _as_dict(response)

    candidates = [
        retrieval_dict.get("confidence"),
        retrieval_dict.get("retrieval_confidence"),
        response_dict.get("retrieval_confidence"),
        response_dict.get("confidence"),
    ]

    confidence = None

    for value in candidates:
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            confidence = max(0.0, min(1.0, float(value)))
            break

    if confidence is None or confidence == 0.0:
        results = _get_retrieval_items(retrieval)
        scores = []

        for item in results:
            item_dict = _as_dict(item)
            payload = _as_dict(item_dict.get("payload"))
            metadata = _as_dict(item_dict.get("metadata"))

            score = item_dict.get("relevance_score")

            if score is None:
                score = payload.get("relevance_score")

            if score is None:
                score = metadata.get("relevance_score")

            if (
                isinstance(score, (int, float))
                and not isinstance(score, bool)
            ):
                scores.append(
                    max(0.0, min(1.0, float(score)))
                )

        if scores:
            confidence = sum(scores) / len(scores)

    return round(confidence, 4) if confidence is not None else None



def _get_domain(retrieval: Any) -> str:
    """
    Determine the domain from document metadata or known filenames.
    """

    retrieval_dict = _as_dict(retrieval)

    candidates = [
        retrieval_dict,
        _as_dict(retrieval_dict.get("metadata")),
        _as_dict(retrieval_dict.get("payload")),
    ]

    items = _get_retrieval_items(retrieval)

    for item in items:
        item_dict = _as_dict(item)
        candidates.extend([
            item_dict,
            _as_dict(item_dict.get("metadata")),
            _as_dict(item_dict.get("payload")),
        ])

    # Prefer an explicitly assigned, meaningful domain.
    for candidate in candidates:
        for key in ("domain", "category", "knowledge_domain"):
            value = candidate.get(key)

            if isinstance(value, str) and value.strip():
                normalized = value.strip()

                if normalized.lower() not in {
                    "unclassified", "unknown", "none"
                }:
                    return normalized

    # Fall back to known document filenames.
    filename_domains = {
        "26ef2860127046bab62f4a2926ed0a5c.txt": "Academic",
        "74646933dc2e4f0f8d806aab5c3eb47b.txt": "Networking",
        "7b06e2c8a82e404080647580361ee399.csv": "IT Support",
    }

    for item in items:
        item_dict = _as_dict(item)

        filename = (
            item_dict.get("filename")
            or item_dict.get("source")
            or _as_dict(item_dict.get("payload")).get("filename")
        )

        if isinstance(filename, str):
            domain = filename_domains.get(filename.split("/")[-1])

            if domain:
                return domain

    return "Unclassified"



def _get_document_names(retrieval: Any) -> list[str]:
    """Collect unique filenames from retrieved document chunks."""

    names = []
    seen = set()

    items = _get_retrieval_items(retrieval)

    for item in items:
        item_dict = _as_dict(item)

        payload = _as_dict(item_dict.get("payload"))
        metadata = _as_dict(item_dict.get("metadata"))

        filename = (
            item_dict.get("filename")
            or payload.get("filename")
            or metadata.get("filename")
            or item_dict.get("source")
        )

        if isinstance(filename, str) and filename.strip():
            filename = filename.strip()

            if filename not in seen:
                seen.add(filename)
                names.append(filename)

    return names


def _get_retrieval_scores(retrieval: Any) -> list[dict]:
    """Extract available relevance scores from retrieval results."""

    scores = []

    for item in _get_retrieval_items(retrieval):
        item_dict = _as_dict(item)

        payload = _as_dict(item_dict.get("payload"))
        metadata = _as_dict(item_dict.get("metadata"))

        score = item_dict.get("relevance_score")

        if score is None:
            score = item_dict.get("score")

        if score is None:
            score = payload.get("relevance_score")

        if score is None:
            score = metadata.get("relevance_score")

        similarity_score = item_dict.get("similarity_score")
        keyword_score = item_dict.get("keyword_score")

        chunk_index = (
            item_dict.get("chunk_index")
            or payload.get("chunk_index")
            or metadata.get("chunk_index")
        )

        filename = (
            item_dict.get("filename")
            or payload.get("filename")
            or metadata.get("filename")
            or item_dict.get("source")
        )

        if any(
            value is not None
            for value in (score, similarity_score, keyword_score)
        ):
            scores.append({
                "filename": filename,
                "chunk_index": chunk_index,
                "relevance_score": score,
                "similarity_score": similarity_score,
                "keyword_score": keyword_score,
            })

    return scores


def _get_resolution_status(
    response_status: str | None,
    response: Any,
    confidence: float | None,
) -> str:
    """
    Convert pipeline outcomes into analytics resolution categories.

    Explicit pipeline failures take priority over confidence.
    """

    status = (response_status or "").strip().lower()

    unanswered_statuses = {
        "clarification_expired",
        "clarification_cancelled",
        "clarification_canceled",
        "no_relevant_results",
        "unanswered",
        "insufficient_results",
        "generation_failed",
        "failed",
        "error",
        "clarification_required",
    }

    if status in unanswered_statuses:
        return "unanswered"

    if status == "low_confidence":
        return "low_confidence"

    response_dict = _as_dict(response)

    if response_dict.get("success") is False:
        return "unanswered"

    if confidence is not None and confidence < 0.45:
        return "low_confidence"

    answer = response_dict.get("answer")

    if not isinstance(answer, str):
        answer = response_dict.get("message")

    if isinstance(answer, str) and answer.strip():
        return "answered"

    if status in {"generated", "answered", "success"}:
        return "answered"

    return "unanswered"


def _record_analytics_safely(**kwargs):
    """
    Analytics must never interrupt the original query pipeline.
    """

    try:
        record_query_event(**kwargs)

    except Exception:
        logger.exception(
            "Analytics event could not be recorded."
        )


# ============================================================
# M1 - DOCUMENT UPLOAD
# ============================================================

@router.post("/upload")
async def upload_document(file: UploadFile = File(...)):
    try:
        content = await file.read(20 * 1024 * 1024 + 1)

        result = save_uploaded_document(
            filename=file.filename or "",
            content=content,
        )

        return {
            "success": True,
            "message": "Document uploaded successfully!",
            "document": result,
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    finally:
        await file.close()


# ============================================================
# M1 - DOCUMENT TEXT EXTRACTION
# ============================================================

@router.get("/{stored_filename}/extract")
def extract_document_text(stored_filename: str):
    try:
        text = extract_text(stored_filename)

        return {
            "success": True,
            "filename": stored_filename,
            "extracted_text": text,
            "character_count": len(text),
        }

    except FileNotFoundError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error),
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )


# ============================================================
# M1 - DOCUMENT PROCESSING AND INGESTION
# ============================================================

@router.post("/{stored_filename}/process")
def process_uploaded_document(stored_filename: str):
    try:
        result = ingest_document(stored_filename)
        return result

    except FileNotFoundError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error),
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )


# ============================================================
# M1 - DIRECT DOCUMENT RETRIEVAL
# ============================================================

@router.post("/query")
def query_documents(request: RetrievalRequest):
    start_time = time.perf_counter()

    query = request.query.strip()

    try:
        results = retrieve_relevant_chunks(
            query=query,
            top_k=request.top_k,
        )

        response_time_ms = round(
            (time.perf_counter() - start_time) * 1000,
            2,
        )

        resolution_status = (
            "answered" if results else "unanswered"
        )

        _record_analytics_safely(
            query=query,
            domain=_get_domain(results),
            query_type="retrieval_only",
            resolution_path={
                "endpoint": "/documents/query",
                "pipeline_status": "retrieval_completed",
            },
            retrieved_documents=_get_document_names(results),
            retrieval_scores=_get_retrieval_scores(results),
            response=(
                "Relevant documents retrieved."
                if results
                else "No relevant documents found."
            ),
            response_status=(
                "retrieved" if results else "no_relevant_results"
            ),
            confidence=None,
            clarification_required=False,
            resolution_status=resolution_status,
            response_time_ms=response_time_ms,
        )

        return {
            "success": True,
            "query": request.query,
            "results_count": len(results),
            "results": results,
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )


# ============================================================
# M2 + M3 + M4.1 - MULTI-AGENT QUESTION ANSWERING
# ============================================================

@router.post("/ask")
def ask_documents(request: AskRequest):
    start_time = time.perf_counter()

    original_query = request.query.strip()

    try:
        result = process_query(
            query=original_query,
            top_k=request.top_k,
            conversation_id=request.conversation_id,
            clarification_response=request.clarification_response,
        )

        response_time_ms = round(
            (time.perf_counter() - start_time) * 1000,
            2,
        )

        result_dict = _as_dict(result)

        classification = result_dict.get("classification")
        retrieval = result_dict.get("retrieval")
        response = result_dict.get("response")

        response_dict = _as_dict(response)
        retrieval_dict = _as_dict(retrieval)

        response_status = (
            response_dict.get("status")
            or result_dict.get("status")
        )

        clarification = result_dict.get("clarification")

        clarification_required = (
            response_status == "clarification_required"
            or clarification is not None
        )

        confidence = _get_confidence(
            response,
            retrieval,
        )

        resolution_status = _get_resolution_status(
            response_status,
            response,
            confidence,
        )

        if clarification_required:
            resolution_status = "unanswered"

        refined_query = result_dict.get("refined_query")

        if not isinstance(refined_query, str):
            refined_query = None

        active_conversation_id = (
            result_dict.get("conversation_id")
            or request.conversation_id
        )

        
        query_type = _get_query_type(classification)
        retrieved_documents = _get_document_names(retrieval)

        domain = _get_domain(retrieval)

        if domain == "Unclassified":
            filename_domains = {
                "26ef2860127046bab62f4a2926ed0a5c.txt": "Academic",
                "74646933dc2e4f0f8d806aab5c3eb47b.txt": "Networking",
                "7b06e2c8a82e404080647580361ee399.csv": "IT Support",
            }

            for filename in retrieved_documents:
                normalized_filename = (
                    filename.replace("\\", "/").split("/")[-1]
                )

                if normalized_filename in filename_domains:
                    domain = filename_domains[normalized_filename]
                    break

        retrieval_scores = _get_retrieval_scores(retrieval)

        answer = (
            response_dict.get("answer")
            or response_dict.get("message")
        )

        if not isinstance(answer, str):
            answer = None

        _record_analytics_safely(
            query=original_query,
            refined_query=refined_query,
            conversation_id=active_conversation_id,
            domain=domain,
            query_type=query_type,
            classification=classification,
            resolution_path={
                "endpoint": "/documents/ask",
                "pipeline_status": result_dict.get("status"),
                "retrieval_status": retrieval_dict.get("status"),
                "response_status": response_status,
            },
            retrieved_documents=retrieved_documents,
            retrieval_scores=retrieval_scores,
            response=answer,
            response_status=response_status,
            confidence=confidence,
            clarification_required=clarification_required,
            resolution_status=resolution_status,
            response_time_ms=response_time_ms,
        )

        # Preserve the original M3 response structure.
        return result

           
    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )


# ============================================================
# M4.1 - ANALYTICS DASHBOARD OVERVIEW
# ============================================================

@router.get("/analytics/overview")
def analytics_overview(
    days: int = Query(default=30, ge=1, le=365),
    domain: str | None = None,
    query_type: str | None = None,
    confidence_level: str | None = None,
    resolution_status: str | None = None,
):
    try:
        analytics = get_analytics_overview(
            days=days,
            domain=domain,
            query_type=query_type,
            confidence_level=confidence_level,
            resolution_status=resolution_status,
        )

        return {
            "success": True,
            "analytics": analytics,
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )


# ============================================================
# M4.1 - QUERY EVENT HISTORY AND FILTERING
# ============================================================

@router.get("/analytics/events")
def analytics_events(
    days: int = Query(default=30, ge=1, le=365),
    domain: str | None = None,
    query_type: str | None = None,
    resolution_status: str | None = None,
    confidence_level: str | None = None,
    limit: int = Query(default=100, ge=1, le=5000),
):
    try:
        events = get_query_events(
            days=days,
            domain=domain,
            query_type=query_type,
            resolution_status=resolution_status,
            confidence_level=confidence_level,
            limit=limit,
        )

        return {
            "success": True,
            "count": len(events),
            "events": events,
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )


# ============================================================
# M4.1 - KNOWLEDGE GAP DETECTION
# ============================================================

@router.get("/analytics/knowledge-gaps")
def analytics_knowledge_gaps(
    days: int = Query(default=30, ge=1, le=365),
    minimum_repetitions: int = Query(default=2, ge=2),
    confidence_threshold: float = Query(
        default=0.45,
        ge=0.0,
        le=1.0,
    ),
):
    try:
        gaps = detect_knowledge_gaps(
            days=days,
            minimum_repetitions=minimum_repetitions,
            confidence_threshold=confidence_threshold,
        )

        return {
            "success": True,
            "total_gaps": len(gaps),
            "knowledge_gaps": gaps,
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )
# ============================================================
# M4.2 - RETRIEVAL EVALUATION
# ============================================================

@router.get("/evaluation/retrieval")
def retrieval_evaluation():
    try:
        return run_retrieval_evaluation()
    except Exception as error:
        logger.exception("Retrieval evaluation failed")
        raise HTTPException(
            status_code=500,
            detail=str(error),
        )