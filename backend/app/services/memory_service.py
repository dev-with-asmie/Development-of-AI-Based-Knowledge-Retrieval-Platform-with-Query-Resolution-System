
import re
import sqlite3
from pathlib import Path
from datetime import datetime, timezone


# Conversation memory is stored separately from the permanent
# document knowledge base.
DATABASE_PATH = (
    Path(__file__).resolve().parents[2]
    / "data"
    / "conversation_memory.db"
)

# Only genuine reference words should indicate a possible follow-up.
# Generic words such as "what", "how", and "this" are deliberately
# excluded because they also occur in independent questions.
FOLLOW_UP_MARKERS = {
    "it", "its", "they", "them", "their",
    "these", "those", "there", "that",
    "also", "same", "again", "and", "but"
}

STOP_WORDS = {
    "the", "is", "a", "an", "of", "to", "in", "on", "for",
    "and", "or", "what", "why", "how", "about", "please",
    "me", "my", "i", "you", "it", "its", "this", "that",
    "with", "from", "do", "does", "can", "could", "would",
    "whose", "who", "which", "where", "when"
}


def _get_connection():
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(
        str(DATABASE_PATH),
        timeout=10
    )

    connection.row_factory = sqlite3.Row

    return connection


def initialize_memory():
    """Create the conversation memory table if it does not exist."""

    with _get_connection() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS conversation_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_conversation_messages
            ON conversation_messages (
                conversation_id,
                id
            )
        """)


def add_message(
    conversation_id: str,
    role: str,
    content: str
):
    """Save a message in a conversation."""

    if not conversation_id or not content:
        return

    allowed_roles = {
        "user",
        "assistant",
        "clarification"
    }

    if role not in allowed_roles:
        raise ValueError("Unsupported conversation message role.")

    initialize_memory()

    with _get_connection() as connection:
        connection.execute(
            """
            INSERT INTO conversation_messages (
                conversation_id,
                role,
                content,
                created_at
            )
            VALUES (?, ?, ?, ?)
            """,
            (
                conversation_id,
                role,
                content.strip(),
                datetime.now(timezone.utc).isoformat()
            )
        )


def get_recent_messages(
    conversation_id: str,
    limit: int = 12
) -> list[dict]:
    """Retrieve the most recent messages from one conversation."""

    if not conversation_id:
        return []

    initialize_memory()

    with _get_connection() as connection:
        rows = connection.execute(
            """
            SELECT role, content, created_at
            FROM conversation_messages
            WHERE conversation_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (conversation_id, limit)
        ).fetchall()

    return [
        dict(row)
        for row in reversed(rows)
    ]


def _tokens(text: str) -> set[str]:
    words = re.findall(
        r"\b[a-zA-Z0-9_-]+\b",
        text.lower()
    )

    return {
        word for word in words
        if word not in STOP_WORDS and len(word) > 1
    }



def is_follow_up(
    query: str,
    history: list[dict] | None = None
) -> bool:
    """
    Identify genuine contextual follow-up questions.

    Supports questions that refer to an earlier ticket or entity
    while requesting a different field, such as its priority.
    """

    words = set(
        re.findall(r"\b[a-zA-Z]+\b", query.lower())
    )

    if not words:
        return False

    references_previous_context = bool(
        words.intersection(FOLLOW_UP_MARKERS)
    )

    if not references_previous_context:
        return False

    if history is None:
        return True

    query_tokens = _tokens(query)

    history_text = " ".join(
        message.get("content", "")
        for message in history[-8:]
    )

    history_tokens = _tokens(history_text)

    # A question can refer to the same ticket while asking for
    # a field that was not mentioned in the previous answer.
    field_follow_up_terms = {
        "priority", "urgency", "status", "resolution",
        "solution", "category", "issue", "problem",
        "reason", "owner", "department"
    }

    refers_to_existing_ticket = bool(
        re.search(r"\bT-\d+\b", history_text, re.IGNORECASE)
    )

    asks_for_another_field = bool(
        query_tokens.intersection(field_follow_up_terms)
    )

    if refers_to_existing_ticket and asks_for_another_field:
        return True

    # Reference-only questions such as "What about that?"
    if not query_tokens:
        return len(words) <= 4

    return bool(query_tokens.intersection(history_tokens))

def get_relevant_history(
    conversation_id: str,
    query: str,
    limit: int = 8
) -> list[dict]:
    """
    Select relevant earlier messages using lexical similarity.

    Recent messages are included automatically only when the
    current question is a genuine contextual follow-up.
    """

    messages = get_recent_messages(
        conversation_id,
        limit=20
    )

    if not messages:
        return []

    query_tokens = _tokens(query)

    # Do not attach the previous conversation to an independent
    # question simply because it is short.
    if not query_tokens:
        if is_follow_up(query, messages):
            return messages[-min(4, limit):]

        return []

    scored_messages = []

    for index, message in enumerate(messages):
        message_tokens = _tokens(
            message["content"]
        )

        overlap = len(
            query_tokens.intersection(message_tokens)
        )

        # Give more recent messages a small advantage.
        recency_bonus = index / max(len(messages), 1)

        score = overlap + recency_bonus

        if overlap > 0:
            scored_messages.append(
                (score, index, message)
            )

    scored_messages.sort(
        key=lambda item: (item[0], item[1]),
        reverse=True
    )

    selected_indices = {
        item[1]
        for item in scored_messages[:limit]
    }

    # Include the recent conversational sequence only when
    # the current query genuinely refers to that conversation.
    if is_follow_up(query, messages):
        selected_indices.update(
            range(
                max(0, len(messages) - 4),
                len(messages)
            )
        )

    return [
        message
        for index, message in enumerate(messages)
        if index in selected_indices
    ][-limit:]


def build_contextualized_query(
    query: str,
    history: list[dict]
) -> str:
    """
    Add relevant previous context to genuine follow-up questions.

    Independent questions remain unchanged.
    """

    if not history or not is_follow_up(query, history):
        return query

    context_lines = []

    for message in history[-6:]:
        role = message["role"].capitalize()
        content = message["content"].strip()

        if content:
            context_lines.append(
                f"{role}: {content}"
            )

    if not context_lines:
        return query

    context = "\n".join(context_lines)

    return (
        "Use the following previous conversation only to resolve "
        "references in the current question. Answer the current "
        "question, not the earlier questions.\n\n"
        f"Previous conversation:\n{context}\n\n"
        f"Current question: {query}"
    )


def copy_conversation(
    old_conversation_id: str,
    new_conversation_id: str
):
    """Copy conversation history when a clarification session
    receives a new conversation ID."""

    if not old_conversation_id or not new_conversation_id:
        return

    messages = get_recent_messages(
        old_conversation_id,
        limit=100
    )

    for message in messages:
        add_message(
            new_conversation_id,
            message["role"],
            message["content"]
        )
