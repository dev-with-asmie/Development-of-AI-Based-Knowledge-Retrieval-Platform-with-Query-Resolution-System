
import json
import re
import sqlite3
import uuid

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any


# ============================================================
# CONFIGURATION
# ============================================================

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


# ============================================================
# QUERY EXTRACTION AND NORMALIZATION
# ============================================================

def _extract_current_question(query: str) -> str:
    """
    Extract the actual user question from a conversation-memory prompt.

    Historical analytics events may contain a complete conversation
    followed by:

        Current question: What is the status of ticket T-503?

    This function extracts the actual question while preserving
    ordinary queries that do not contain conversation context.
    """

    if not isinstance(query, str):
        return ""

    text = query.strip()

    if not text:
        return ""

    matches = list(
        re.finditer(
            r"^\s*Current\s+question\s*:\s*",
            text,
            flags=re.IGNORECASE | re.MULTILINE,
        )
    )

    if matches:
        last_match = matches[-1]
        text = text[last_match.end():].strip()

    return text


def _normalize_query(query: str) -> str:
    """
    Normalize queries for recurring-topic detection.

    Conversation-memory prompts are reduced to their actual
    current question before tokenization.
    """

    query = _extract_current_question(query)

    if not query:
        return ""

    query = query.lower()

    tokens = re.findall(r"[a-z0-9]+", query)

    tokens = [
        token
        for token in tokens
        if token not in STOP_WORDS
    ]

    return " ".join(tokens)


def _get_event_query(event: dict) -> str:
    """
    Return the readable query associated with an analytics event.
    """

    refined_query = event.get("refined_query")
    original_query = event.get("query")

    query = refined_query or original_query or ""

    return _extract_current_question(query)


def _get_event_query_variants(event: dict) -> set[str]:
    """
    Return normalized original and refined query variants.

    Using both variants prevents a changed refined query from
    hiding an otherwise exact match in the original question.
    """

    variants = set()

    for value in (
        event.get("query"),
        event.get("refined_query"),
    ):
        normalized = _normalize_query(value or "")

        if normalized:
            variants.add(normalized)

    return variants


def _query_similarity(first: str, second: str) -> float:
    """
    Calculate token-based Jaccard similarity.
    """

    first_tokens = set(first.split())
    second_tokens = set(second.split())

    if not first_tokens or not second_tokens:
        return 0.0

    intersection = first_tokens.intersection(second_tokens)
    union = first_tokens.union(second_tokens)

    return len(intersection) / len(union)


# ============================================================
# DATABASE CONNECTION AND SERIALIZATION
# ============================================================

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


# ============================================================
# VALIDATION AND CONFIDENCE
# ============================================================

def _validate_days(days: int):
    if (
        not isinstance(days, int)
        or isinstance(days, bool)
        or days < 1
    ):
        raise ValueError(
            "days must be a positive integer."
        )


def _confidence_category(confidence):
    if confidence is None:
        return "unknown"

    if confidence < CONFIDENCE_LOW:
        return "low"

    if confidence < CONFIDENCE_HIGH:
        return "medium"

    return "high"


# ============================================================
# DATABASE INITIALIZATION
# ============================================================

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


# ============================================================
# QUERY EVENT RECORDING
# ============================================================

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
    """
    Record one query interaction.

    Conversation-memory prompts are reduced to their actual
    user question before being saved.
    """

    initialize_analytics_db()

    if not isinstance(query, str) or not query.strip():
        raise ValueError(
            "Analytics query cannot be empty."
        )

    # Store the actual user question, not the complete memory prompt.
    query = _extract_current_question(query)

    if not query:
        raise ValueError(
            "Analytics query cannot be empty after extraction."
        )

    if refined_query:
        refined_query = _extract_current_question(
            refined_query
        ) or None

    if confidence is not None:
        confidence = float(confidence)

        if not 0.0 <= confidence <= 1.0:
            raise ValueError(
                "Confidence must be between 0 and 1."
            )

    if response_time_ms is not None:
        response_time_ms = float(response_time_ms)

        if response_time_ms < 0:
            raise ValueError(
                "Response time cannot be negative."
            )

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
                query,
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


# ============================================================
# QUERY EVENT RETRIEVAL AND FILTERING
# ============================================================

def get_query_events(
    days: int = 30,
    domain: str | None = None,
    query_type: str | None = None,
    resolution_status: str | None = None,
    confidence_level: str | None = None,
    limit: int = 500,
) -> list[dict]:
    """
    Retrieve analytics events with optional filters.
    """

    initialize_analytics_db()

    _validate_days(days)

    if (
        not isinstance(limit, int)
        or isinstance(limit, bool)
        or not 1 <= limit <= 5000
    ):
        raise ValueError(
            "limit must be between 1 and 5000."
        )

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

    # Missing confidence is separate from genuinely low confidence.
    if confidence_level == "low":

        conditions.append(
            "confidence IS NOT NULL AND confidence < 0.45"  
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

        conditions.append(
            "confidence >= ?"
        )

        parameters.append(CONFIDENCE_HIGH)

    elif confidence_level == "unknown":

        conditions.append(
            "confidence IS NULL"
        )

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
            item[field] = _deserialize(
                item[field]
            )

        item["clarification_required"] = bool(
            item["clarification_required"]
        )

        item["confidence_level"] = _confidence_category(
            item["confidence"]
        )

        results.append(item)

    return results


# ============================================================
# ANALYTICS DASHBOARD OVERVIEW
# ============================================================

def get_analytics_overview(
    days: int = 30,
    domain: str | None = None,
    query_type: str | None = None,
    confidence_level: str | None = None,
    resolution_status: str | None = None,
) -> dict:
    """
    Calculate dashboard statistics from recorded interactions.
    """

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

        domains[domain_name] = (
            domains.get(domain_name, 0) + 1
        )

        query_types[type_name] = (
            query_types.get(type_name, 0) + 1
        )

        resolution_paths[path_name] = (
            resolution_paths.get(path_name, 0) + 1
        )

        daily_counts[date] = (
            daily_counts.get(date, 0) + 1
        )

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

        "daily_query_counts": dict(
            sorted(daily_counts.items())
        ),
    }


# ============================================================
# KNOWLEDGE-GAP DETECTION
# ============================================================


def detect_knowledge_gaps(
    days: int = 30,
    minimum_repetitions: int = 2,
    confidence_threshold: float = CONFIDENCE_LOW,
) -> list[dict]:
    """
    Detect recurring unresolved queries and classify their likely causes.

    Categories:
    - potential_knowledge_gap
    - retrieval_quality_issue
    - resolution_failure
    - contextual_follow_up

    Historical Unclassified domains are inferred from query keywords
    for reporting only. Original database records are never modified.
    """

    _validate_days(days)

    if (
        not isinstance(minimum_repetitions, int)
        or isinstance(minimum_repetitions, bool)
        or minimum_repetitions < 2
    ):
        raise ValueError(
            "minimum_repetitions must be at least 2"
        )

    if (
        not isinstance(confidence_threshold, (int, float))
        or isinstance(confidence_threshold, bool)
        or not 0.0 <= confidence_threshold <= 1.0
    ):
        raise ValueError(
            "confidence_threshold must be between 0 and 1"
        )

    events = get_query_events(
        days=days,
        limit=5000,
    )

    # --------------------------------------------------------
    # STEP 1: Infer historical domains for reporting.
    # This does not update the analytics database.
    # --------------------------------------------------------

    domain_keywords = {
        "HR": {
            "leave", "employee", "employees", "payroll",
            "salary", "attendance", "recruitment",
            "hiring", "holiday", "manager", "remote",
            "work", "working", "hr",
        },
        "IT": {
            "ticket", "wifi", "network", "software",
            "hardware", "server", "database", "internet",
            "computer", "technical", "system", "access",
        },
        "Security": {
            "security", "password", "mfa", "phishing",
            "cybersecurity", "encryption", "confidential",
            "authentication", "account", "breach",
        },
        "Finance": {
            "finance", "financial", "budget", "invoice",
            "payment", "reimbursement", "accounting",
            "expense", "billing", "tax",
        },
        "Academic Administration": {
            "student", "students", "semester", "examination",
            "examinations", "subject", "subjects", "classes",
            "college", "academic", "attendance",
        },
        "Operations": {
            "approval", "procedure", "process", "workflow",
            "maintenance", "incident", "service",
        },
    }

    def infer_domain(query: str, stored_domain: str) -> str:
        if stored_domain and stored_domain != "Unclassified":
            return stored_domain

        words = set(
            re.findall(r"[a-z0-9]+", query.lower())
        )

        scores = {}

        for domain_name, keywords in domain_keywords.items():
            scores[domain_name] = len(words.intersection(keywords))

        if not scores:
            return "Unclassified"

        best_domain = max(
            scores,
            key=scores.get,
        )

        if scores[best_domain] == 0:
            return "Unclassified"

        # Academic attendance should not be confused with
        # workplace attendance.
        if (
            "student" in words
            or "students" in words
            or "semester" in words
            or "examination" in words
            or "examinations" in words
        ):
            return "Academic Administration"

        # Security questions take priority over generic IT terms.
        if words.intersection(domain_keywords["Security"]):
            return "Security"

        return best_domain

    # --------------------------------------------------------
    # STEP 2: Identify contextual follow-up questions.
    # --------------------------------------------------------

    def is_contextual_follow_up(query: str) -> bool:
        normalized = query.strip().lower()

        patterns = (
            r"^what is its\b",
            r"^what was its\b",
            r"^what about it\b",
            r"^what about that\b",
            r"^what is the priority\b",
            r"^what is the status of it\b",
            r"^and its\b",
            r"^why is it\b",
            r"^how about it\b",
            r"^tell me more about it\b",
        )

        return any(
            re.search(pattern, normalized)
            for pattern in patterns
        )

    def classify_issue(event: dict, query: str) -> str:
        if (
            event.get("clarification_required")
            or is_contextual_follow_up(query)
        ):
            return "contextual_follow_up"

        status = event.get("resolution_status")

        if status == "failed":
            return "resolution_failure"

        if status == "low_confidence":
            return "retrieval_quality_issue"

        confidence = event.get("confidence")

        if (
            confidence is not None
            and confidence < confidence_threshold
        ):
            return "retrieval_quality_issue"

        return "potential_knowledge_gap"

    # --------------------------------------------------------
    # STEP 3: Collect successfully resolved events.
    # --------------------------------------------------------

    resolved_events = []

    for event in events:

        status = event.get("resolution_status")
        confidence = event.get("confidence")

        successfully_resolved = (
            status == "answered"
            and (
                confidence is None
                or confidence >= confidence_threshold
            )
        )

        if not successfully_resolved:
            continue

        query_variants = _get_event_query_variants(event)

        if not query_variants:
            continue

        readable_query = _get_event_query(event)

        resolved_events.append({
            "query_variants": query_variants,
            "domain": infer_domain(
                readable_query,
                event.get("domain") or "Unclassified",
            ),
            "timestamp": event.get("timestamp") or "",
        })

    # --------------------------------------------------------
    # STEP 4: Collect unresolved events and remove later
    # successfully resolved questions.
    # --------------------------------------------------------

    unresolved_events = []

    for event in events:

        status = event.get("resolution_status")

        if status not in {
            "unanswered",
            "low_confidence",
            "failed",
        }:
            continue

        query = _get_event_query(event)

        normalized_query = _normalize_query(query)

        if not normalized_query:
            continue

        query_variants = _get_event_query_variants(event)

        if not query_variants:
            query_variants = {normalized_query}

        domain = infer_domain(
            query,
            event.get("domain") or "Unclassified",
        )

        event_timestamp = event.get("timestamp") or ""

        resolved_later = False

        for resolved in resolved_events:

            if resolved["timestamp"] <= event_timestamp:
                continue

            resolved_variants = resolved["query_variants"]

            # Exact matching can cross domains because older
            # events may have outdated domain labels.
            exact_match = bool(
                query_variants.intersection(resolved_variants)
            )

            similar_match = False

            # Similarity matching is restricted to the same
            # inferred domain to avoid unrelated matches.
            if resolved["domain"] == domain:

                for unresolved_variant in query_variants:

                    for resolved_variant in resolved_variants:

                        similarity = _query_similarity(
                            unresolved_variant,
                            resolved_variant,
                        )

                        if similarity >= 0.80:
                            similar_match = True
                            break

                    if similar_match:
                        break

            if exact_match or similar_match:
                resolved_later = True
                break

        if resolved_later:
            continue

        issue_type = classify_issue(event, query)

        unresolved_events.append({
            "event_id": event.get("event_id"),
            "query": query,
            "normalized_query": normalized_query,
            "domain": domain,
            "status": status,
            "timestamp": event_timestamp,
            "confidence": event.get("confidence"),
            "issue_type": issue_type,
        })

    # --------------------------------------------------------
    # STEP 5: Group unresolved queries.
    # Queries must have the same inferred domain AND issue type.
    # --------------------------------------------------------

    groups = []

    for event in unresolved_events:

        matching_group = None

        for group in groups:

            if group["domain"] != event["domain"]:
                continue

            if group["issue_type"] != event["issue_type"]:
                continue

            similarity = _query_similarity(
                group["normalized_query"],
                event["normalized_query"],
            )

            if similarity >= 0.80:
                matching_group = group
                break

        if matching_group is None:

            groups.append({
                "domain": event["domain"],
                "issue_type": event["issue_type"],
                "representative_query": event["query"],
                "normalized_query": event["normalized_query"],
                "similar_queries": [event["query"]],
                "occurrences": 1,
                "statuses": [event["status"]],
                "event_ids": [event["event_id"]],
            })

        else:

            matching_group["occurrences"] += 1

            if event["query"] not in matching_group["similar_queries"]:
                matching_group["similar_queries"].append(
                    event["query"]
                )

            if event["status"] not in matching_group["statuses"]:
                matching_group["statuses"].append(
                    event["status"]
                )

            matching_group["event_ids"].append(
                event["event_id"]
            )

    # --------------------------------------------------------
    # STEP 6: Return recurring unresolved query groups.
    # Preserve existing API fields and add issue_type.
    # --------------------------------------------------------

    knowledge_gaps = [
        {
            "domain": group["domain"],
            "representative_query": group["representative_query"],
            "similar_queries": group["similar_queries"],
            "occurrences": group["occurrences"],
            "statuses": group["statuses"],
            "event_ids": group["event_ids"],
            "issue_type": group["issue_type"],
        }
        for group in groups
        if group["occurrences"] >= minimum_repetitions
    ]

    knowledge_gaps.sort(
        key=lambda item: item["occurrences"],
        reverse=True,
    )

    return knowledge_gaps
