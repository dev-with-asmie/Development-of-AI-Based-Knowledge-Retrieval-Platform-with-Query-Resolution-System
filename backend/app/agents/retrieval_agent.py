
from backend.app.services.retrieval_service import (
    retrieve_relevant_chunks
)


SUPPORTED_QUERY_TYPES = {
    "factual",
    "procedural",
    "comparative"
}


DEFAULT_MIN_RELEVANCE_SCORE = 0.20

SEMANTIC_THRESHOLDS = {
    "factual": 0.20,
    "procedural": 0.20,
    "comparative": 0.15
}


def retrieve_with_agent(
    query: str,
    classification: dict,
    top_k: int = 5,
    min_relevance_score: float = DEFAULT_MIN_RELEVANCE_SCORE,
    allowed_filenames: list[str] | None = None
) -> dict:

    if not query or not query.strip():
        raise ValueError("Query cannot be empty.")

    if not isinstance(classification, dict):
        raise ValueError("Classification must be a dictionary.")

    if not isinstance(top_k, int) or isinstance(top_k, bool):
        raise ValueError("top_k must be an integer.")

    if top_k <= 0 or top_k > 10:
        raise ValueError("top_k must be between 1 and 10.")

    if not isinstance(min_relevance_score, (int, float)):
        raise ValueError("Minimum relevance score must be numeric.")

    if not 0 <= min_relevance_score <= 1:
        raise ValueError(
            "Minimum relevance score must be between 0 and 1."
        )

    query_type = classification.get("query_type")

    if query_type == "ambiguous":
        return {
            "status": "clarification_required",
            "query": query,
            "query_type": query_type,
            "results": [],
            "result_count": 0,
            "confidence": 0.0
        }

    if query_type not in SUPPORTED_QUERY_TYPES:
        raise ValueError(
            f"Unsupported query type: {query_type}"
        )

    semantic_threshold = SEMANTIC_THRESHOLDS[query_type]

    retrieved_chunks = retrieve_relevant_chunks(
        query=query.strip(),
        top_k=top_k * 3,
        allowed_filenames=allowed_filenames
    )

    results = []

    for result in retrieved_chunks:

        relevance_score = float(
            result.get("relevance_score") or 0.0
        )

        similarity_score = result.get("similarity_score")
        keyword_score = float(
            result.get("keyword_score") or 0.0
        )
        filename_score = float(
            result.get("filename_score") or 0.0
        )

        # First apply the combined relevance threshold.
        if relevance_score < min_relevance_score:
            continue

        # Do not reject a chunk solely because its vector
        # similarity is low when its content or filename
        # has strong keyword relevance.
        if similarity_score is not None:
            similarity_score = float(similarity_score)

            has_strong_lexical_match = (
                keyword_score >= 0.30
                or filename_score >= 0.50
            )

            if (
                similarity_score < semantic_threshold
                and not has_strong_lexical_match
            ):
                continue

        filename = (
            result.get("filename")
            or result.get("source")
        )

        normalized_result = {
            "rank": len(results) + 1,
            "filename": filename,
            "source": filename,
            "chunk_index": result.get("chunk_index"),
            "text": result.get("text", ""),
            "domain": result.get("domain", "Unclassified"),
            "similarity_score": similarity_score,
            "keyword_score": keyword_score,
            "filename_score": filename_score,
            "relevance_score": relevance_score,
            "matched_records": result.get("matched_records", 0)
        }

        results.append(normalized_result)

        if len(results) >= top_k:
            break

    # Nothing passed the score cut-offs: let the answer agent judge the closest passages.
    if not results:
        results = [
            {**chunk, "rank": n, "source": chunk.get("filename")}
            for n, chunk in enumerate(retrieved_chunks[:3], 1)
        ]

    if results:
        confidence = sum(
            item["relevance_score"]
            for item in results
        ) / len(results)
    else:
        confidence = 0.0

    return {
        "status": (
            "retrieved"
            if results
            else "no_relevant_results"
        ),
        "query": query,
        "query_type": query_type,
        "results": results,
        "result_count": len(results),
        "confidence": round(confidence, 4),
        "thresholds": {
            "minimum_relevance_score": min_relevance_score,
            "minimum_semantic_score": semantic_threshold
        }
    }
