
import json
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

# Store analytics separately from Qdrant and conversation memory.
BACKEND_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = BACKEND_DIR / "data"
DATABASE_PATH = DATA_DIR / "query_analytics.db"

def _get_connection():
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(
        DATABASE_PATH,
        timeout=10
    )
    connection.row_factory = sqlite3.Row

    return connection

def _serialize(value: Any) -> str:
    return json.dumps(
        value,
        ensure_ascii=False,
        default=str
    )

def initialize_analytics_db():
    """Create the analytics database and query-events table."""

    with _get_connection() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS query_events (
                event_id TEXT PRIMARY KEY,
                timestamp TEXT NOT NULL,

                query TEXT NOT NULL,
                refined_query TEXT,

                conversation_id TEXT,

                domain TEXT NOT NULL DEFAULT 'Unclassified',
                query_type TEXT NOT NULL DEFAULT 'unknown',

                classification TEXT,
                resolution_path TEXT,

                retrieved_documents TEXT,
                retrieval_scores TEXT,

                response TEXT,
                response_status TEXT,

                confidence REAL,
                clarification_required INTEGER NOT NULL DEFAULT 0,

                resolution_status TEXT NOT NULL,
                response_time_ms REAL,

                error_message TEXT
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_query_timestamp
            ON query_events(timestamp)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_query_domain
            ON query_events(domain)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_query_type
            ON query_events(query_type)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_resolution_status
            ON query_events(resolution_status)
        """)

        connection.commit()

def record_query_event(
    *,
    query: str,
    refined_query: str | None = None,
    conversation_id: str | None = None,
    domain: str = "Unclassified",
    query_type: str = "unknown",
    classification: Any = None,
    resolution_path: Any = None,
    retrieved_documents: Any = None,
    retrieval_scores: Any = None,
    response: str | None = None,
    response_status: str | None = None,
    confidence: float | None = None,
    clarification_required: bool = False,
    resolution_status: str = "unknown",
    response_time_ms: float | None = None,
    error_message: str | None = None,
) -> str:
    """Record one interaction without changing its original response."""

    initialize_analytics_db()

    if not isinstance(query, str) or not query.strip():
        raise ValueError("Analytics query cannot be empty.")

    if confidence is not None:
        confidence = max(0.0, min(1.0, float(confidence)))

    event_id = str(uuid.uuid4())

    timestamp = datetime.now(
        timezone.utc
    ).isoformat()

    with _get_connection() as connection:
        connection.execute(
            """
            INSERT INTO query_events (
                event_id,
                timestamp,
                query,
                refined_query,
                conversation_id,
                domain,
                query_type,
                classification,
                resolution_path,
                retrieved_documents,
                retrieval_scores,
                response,
                response_status,
                confidence,
                clarification_required,
                resolution_status,
                response_time_ms,
                error_message
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                event_id,
                timestamp,
                query.strip(),
                refined_query,
                conversation_id,
                domain,
                query_type,
                _serialize(classification),
                _serialize(resolution_path),
                _serialize(retrieved_documents),
                _serialize(retrieval_scores),
                response,
                response_status,
                confidence,
                int(clarification_required),
                resolution_status,
                response_time_ms,
                error_message,
            )
        )

        connection.commit()

    return event_id

def get_query_events(
    days: int = 30,
    domain: str | None = None,
    query_type: str | None = None,
    resolution_status: str | None = None,
    confidence_level: str | None = None,
    limit: int = 500,
) -> list[dict]:
    """Retrieve analytics events with optional filters."""

    initialize_analytics_db()

    if days < 1:
        raise ValueError("days must be at least 1.")

    if limit < 1 or limit > 5000:
        raise ValueError("limit must be between 1 and 5000.")

    conditions = ["timestamp >= ?"]

    parameters = [
        (
            datetime.now(timezone.utc)
            - timedelta(days=days)
        ).isoformat()
    ]

    if domain:
        conditions.append("domain = ?")
        parameters.append(domain)

    if query_type:
        conditions.append("query_type = ?")
        parameters.append(query_type)

    if resolution_status:
        conditions.append("resolution_status = ?")
        parameters.append(resolution_status)

    if confidence_level == "low":
        conditions.append(
            "(confidence IS NULL OR confidence < 0.45)"
        )
    elif confidence_level == "medium":
        conditions.append(
            "(confidence >= 0.45 AND confidence < 0.75)"
        )
    elif confidence_level == "high":
        conditions.append("confidence >= 0.75")
    elif confidence_level not in (None, ""):
        raise ValueError("Invalid confidence_level filter.")

    sql = f"""
        SELECT *
        FROM query_events
        WHERE {' AND '.join(conditions)}
        ORDER BY timestamp DESC
        LIMIT ?
    """

    parameters.append(limit)

    with _get_connection() as connection:
        rows = connection.execute(
            sql,
            parameters
        ).fetchall()

    results = []

    json_fields = {
        "classification",
        "resolution_path",
        "retrieved_documents",
        "retrieval_scores",
    }

    for row in rows:
        item = dict(row)

        for field in json_fields:
            try:
                item[field] = json.loads(item[field])
            except (TypeError, ValueError):
                item[field] = None

        item["clarification_required"] = bool(
            item["clarification_required"]
        )

        results.append(item)

    return results

def get_analytics_overview(
    days: int = 30,
    domain: str | None = None,
    query_type: str | None = None,
    confidence_level: str | None = None,
    resolution_status: str | None = None,
) -> dict:
    """Calculate dashboard statistics from recorded interactions."""

    events = get_query_events(
        days=days,
        domain=domain,
        query_type=query_type,
        resolution_status=resolution_status,
        confidence_level=confidence_level,
        limit=5000,
    )

    total = len(events)

    answered = sum(
        event["resolution_status"] == "answered"
        for event in events
    )

    unanswered = sum(
        event["resolution_status"] == "unanswered"
        for event in events
    )

    low_confidence = sum(
        event["resolution_status"] == "low_confidence"
        for event in events
    )

    clarifications = sum(
        event["clarification_required"]
        for event in events
    )

    known_confidences = [
        event["confidence"]
        for event in events
        if event["confidence"] is not None
    ]

    known_latencies = [
        event["response_time_ms"]
        for event in events
        if event["response_time_ms"] is not None
    ]

    domains = {}
    query_types = {}
    daily_counts = {}

    for event in events:
        domain_name = event["domain"]
        type_name = event["query_type"]
        date = event["timestamp"][:10]

        domains[domain_name] = domains.get(domain_name, 0) + 1
        query_types[type_name] = (
            query_types.get(type_name, 0) + 1
        )
        daily_counts[date] = daily_counts.get(date, 0) + 1

    return {
        "period_days": days,
        "total_queries": total,
        "answered_queries": answered,
        "unanswered_queries": unanswered,
        "low_confidence_queries": low_confidence,
        "clarification_count": clarifications,
        "average_confidence": (
            round(sum(known_confidences) / len(known_confidences), 4)
            if known_confidences else None
        ),
        "average_response_time_ms": (
            round(sum(known_latencies) / len(known_latencies), 2)
            if known_latencies else None
        ),
        "domain_distribution": domains,
        "query_type_distribution": query_types,
        "daily_query_counts": dict(sorted(daily_counts.items())),
    }

def detect_knowledge_gaps(
    days: int = 30,
    minimum_repetitions: int = 2,
    confidence_threshold: float = 0.45,
) -> list[dict]:
    """
    Identify recurring unanswered or low-confidence topics.

    This is a heuristic: it identifies potential gaps,
    not proof that a document is missing.
    """

    if minimum_repetitions < 2:
        raise ValueError("minimum_repetitions must be at least 2.")

    if not 0 <= confidence_threshold <= 1:
        raise ValueError("Invalid confidence threshold.")

    events = get_query_events(days=days, limit=5000)

    groups = {}

    for event in events:
        status = event["resolution_status"]
        confidence = event["confidence"]

        is_gap_candidate = (
            status in {"unanswered", "low_confidence", "failed"}
            or (
                confidence is not None
                and confidence < confidence_threshold
            )
        )

        if not is_gap_candidate:
            continue

        # Normalize repeated questions for basic grouping.
        normalized_query = " ".join(
            event["query"].lower().split()
        )

        key = (
            event["domain"],
            normalized_query
        )

        if key not in groups:
            groups[key] = {
                "domain": event["domain"],
                "representative_query": event["query"],
                "occurrences": 0,
                "statuses": {},
                "event_ids": [],
            }

        group = groups[key]

        group["occurrences"] += 1
        group["statuses"][status] = (
            group["statuses"].get(status, 0) + 1
        )
        group["event_ids"].append(event["event_id"])

    gaps = [
        group
        for group in groups.values()
        if group["occurrences"] >= minimum_repetitions
    ]

    gaps.sort(
        key=lambda item: item["occurrences"],
        reverse=True
    )

    return gaps 