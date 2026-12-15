
import json
import re
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

# Analytics are stored separately from Qdrant and conversation memory.
BACKEND_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = BACKEND_DIR / "data"
DATABASE_PATH = DATA_DIR / "query_analytics.db"

CONFIDENCE_LOW = 0.45
CONFIDENCE_HIGH = 0.75

# Common words excluded when grouping similar unanswered questions.
STOP_WORDS = {
    "a", "an", "the", "is", "are", "was", "were",
    "what", "when", "where", "why", "how", "who",
    "do", "does", "did", "can", "could", "would",
    "should", "i", "we", "you", "they", "it",
    "my", "our", "your", "their", "this", "that",
    "about", "please", "tell", "me", "explain",
    "for", "to", "of", "in", "on", "at", "and",
    "or", "with", "from", "be", "been", "being"
}


def _get_connection():
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(
        DATABASE_PATH,
        timeout=15
    )
    connection.row_factory = sqlite3.Row

    return connection


def _serialize(value: Any) -> str:
    return json.dumps(
        value,
        ensure_ascii=False,
        default=str
    )


def _deserialize(value: Any):
    if value is None:
        return None

    try:
        return json.loads(value)
    except (TypeError, ValueError, json.JSONDecodeError):
        return None


def _validate_days(days: int):
    if not isinstance(days, int) or isinstance(days, bool) or days < 1:
        raise ValueError("days must be a positive integer.")


def _confidence_category(confidence):
    if confidence is None:
        return "unknown"

    if confidence < CONFIDENCE_LOW:
        return "low"

    if confidence < CONFIDENCE_HIGH:
        return "medium"

    return "high"


def _normalize_query(query: str) -> str:
    """Normalize a query for recurring-topic detection."""

    query = query.lower().strip()
    query = re.sub(r"[^a-z0-9\s]", " ", query)

    tokens = [
        token
        for token in query.split()
        if token not in STOP_WORDS
    ]

    return " ".join(tokens)


def _query_similarity(first: str, second: str) -> float:
    """Calculate token-based Jaccard similarity."""

    first_tokens = set(first.split())
    second_tokens = set(second.split())

    if not first_tokens or not second_tokens:
        return 0.0

    intersection = first_tokens.intersection(second_tokens)
    union = first_tokens.union(second_tokens)

    return len(intersection) / len(union)


def initialize_analytics_db():
    """
    Create analytics storage and indexes.

    Existing records are preserved.
    """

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

        indexes = [
            """
            CREATE INDEX IF NOT EXISTS idx_query_timestamp
            ON query_events(timestamp)
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_query_domain
            ON query_events(domain)
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_query_type
            ON query_events(query_type)
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_resolution_status
            ON query_events(resolution_status)
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_query_confidence
            ON query_events(confidence)
            """
        ]

        for statement in indexes:
            connection.execute(statement)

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
    """Record one query interaction."""

    initialize_analytics_db()

    if not isinstance(query, str) or not query.strip():
        raise ValueError("Analytics query cannot be empty.")

    if confidence is not None:
        confidence = float(confidence)

        if not 0.0 <= confidence <= 1.0:
            raise ValueError("Confidence must be between 0 and 1.")

    if response_time_ms is not None:
        response_time_ms = float(response_time_ms)

        if response_time_ms < 0:
            raise ValueError("Response time cannot be negative.")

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
                domain or "Unclassified",
                query_type or "unknown",
                _serialize(classification),
                _serialize(resolution_path),
                _serialize(retrieved_documents),
                _serialize(retrieval_scores),
                response,
                response_status,
                confidence,
                int(bool(clarification_required)),
                resolution_status or "unknown",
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
    _validate_days(days)

    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 5000:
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

    # Missing confidence is now separate from genuinely low confidence.
    if confidence_level == "low":
        conditions.append(
            "confidence IS NOT NULL AND confidence < ?"
        )
        parameters.append(CONFIDENCE_LOW)

    elif confidence_level == "medium":
        conditions.append(
            "confidence >= ? AND confidence < ?"
        )
        parameters.extend([
            CONFIDENCE_LOW,
            CONFIDENCE_HIGH
        ])

    elif confidence_level == "high":
        conditions.append("confidence >= ?")
        parameters.append(CONFIDENCE_HIGH)

    elif confidence_level == "unknown":
        conditions.append("confidence IS NULL")

    elif confidence_level not in (None, ""):
        raise ValueError(
            "confidence_level must be low, medium, high or unknown."
        )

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
            item[field] = _deserialize(item[field])

        item["clarification_required"] = bool(
            item["clarification_required"]
        )

        item["confidence_level"] = _confidence_category(
            item["confidence"]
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
        or (
            event["confidence"] is not None
            and event["confidence"] < CONFIDENCE_LOW
        )
        for event in events
    )

    failed = sum(
        event["resolution_status"] == "failed"
        for event in events
    )

    clarifications = sum(
        event["clarification_required"]
        for event in events
    )

    unknown_confidence = sum(
        event["confidence"] is None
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
    resolution_paths = {}
    daily_counts = {}

    for event in events:
        domain_name = event["domain"] or "Unclassified"
        type_name = event["query_type"] or "unknown"
        date = event["timestamp"][:10]

        path = event["resolution_path"]

        if isinstance(path, dict):
            path_name = (
             path.get("name")
             or path.get("type")
             or path.get("agent")
             or path.get("endpoint")
             or "unknown"
            )  
        elif isinstance(path, str):
            path_name = path
        else:
            path_name = "unknown"

        domains[domain_name] = domains.get(domain_name, 0) + 1

        query_types[type_name] = (
            query_types.get(type_name, 0) + 1
        )

        resolution_paths[path_name] = (
            resolution_paths.get(path_name, 0) + 1
        )

        daily_counts[date] = daily_counts.get(date, 0) + 1

    return {
        "period_days": days,
        "total_queries": total,
        "answered_queries": answered,
        "unanswered_queries": unanswered,
        "low_confidence_queries": low_confidence,
        "failed_queries": failed,
        "clarification_count": clarifications,
        "unknown_confidence_queries": unknown_confidence,
        "average_confidence": (
            round(
                sum(known_confidences) / len(known_confidences),
                4
            )
            if known_confidences else None
        ),
        "average_response_time_ms": (
            round(
                sum(known_latencies) / len(known_latencies),
                2
            )
            if known_latencies else None
        ),
        "domain_distribution": domains,
        "query_type_distribution": query_types,
        "resolution_path_distribution": resolution_paths,
        "daily_query_counts": dict(sorted(daily_counts.items())),
    }


def detect_knowledge_gaps(
    days: int = 30,
    minimum_repetitions: int = 2,
    confidence_threshold: float = CONFIDENCE_LOW,
) -> list[dict]:
    """
    Identify recurring unanswered or low-confidence topics.

    Uses normalized token similarity as a heuristic.
    It does not claim to perform semantic embedding-based clustering.
    """

    _validate_days(days)

    if (
        not isinstance(minimum_repetitions, int)
        or isinstance(minimum_repetitions, bool)
        or minimum_repetitions < 2
    ):
        raise ValueError("minimum_repetitions must be at least 2.")

    confidence_threshold = float(confidence_threshold)

    if not 0 <= confidence_threshold <= 1:
        raise ValueError("Invalid confidence threshold.")

    events = get_query_events(
        days=days,
        limit=5000
    )

    groups = []

    for event in events:
        status = event["resolution_status"]
        confidence = event["confidence"]

        is_gap_candidate = (
            status in {
                "unanswered",
                "low_confidence",
                "failed"
            }
            or (
                confidence is not None
                and confidence < confidence_threshold
            )
        )

        if not is_gap_candidate:
            continue

        normalized_query = _normalize_query(
            event["query"]
        )

        if not normalized_query:
            continue

        domain = event["domain"] or "Unclassified"

        matching_group = None

        # Group similar questions only within the same domain.
        for group in groups:
            if group["domain"] != domain:
                continue

            similarity = _query_similarity(
                normalized_query,
                group["_normalized_query"]
            )

            if (
                normalized_query == group["_normalized_query"]
                or similarity >= 0.80
            ):
                matching_group = group
                break

        if matching_group is None:
            matching_group = {
                "domain": domain,
                "representative_query": event["query"],
                "similar_queries": [],
                "occurrences": 0,
                "statuses": {},
                "event_ids": [],
                "_normalized_query": normalized_query,
            }

            groups.append(matching_group)

        matching_group["occurrences"] += 1

        if event["query"] not in matching_group["similar_queries"]:
            matching_group["similar_queries"].append(
                event["query"]
            )

        matching_group["statuses"][status] = (
            matching_group["statuses"].get(status, 0) + 1
        )

        matching_group["event_ids"].append(
            event["event_id"]
        )

    gaps = [
        {
            key: value
            for key, value in group.items()
            if key != "_normalized_query"
        }
        for group in groups
        if group["occurrences"] >= minimum_repetitions
    ]

    gaps.sort(
        key=lambda item: item["occurrences"],
        reverse=True
    )

    return gaps


# Initialize the analytics database when this service is imported.
initialize_analytics_db()
