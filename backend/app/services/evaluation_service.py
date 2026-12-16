from datetime import datetime, timezone

from backend.app.services.retrieval_service import (
    retrieve_relevant_chunks,
)

ACADEMIC_FILE = "26ef2860127046bab62f4a2926ed0a5c.txt"
NETWORKING_FILE = "74646933dc2e4f0f8d806aab5c3eb47b.txt"
IT_SUPPORT_FILE = "7b06e2c8a82e404080647580361ee399.csv"

ALLOWED_FILES = [
    ACADEMIC_FILE,
    NETWORKING_FILE,
    IT_SUPPORT_FILE,
]

TEST_CASES = [
    {
        "domain": "Academic",
        "question": "What percentage of attendance is required for semester examinations?",
        "expected_file": ACADEMIC_FILE,
        "expected_chunk": 0,
    },
    {
        "domain": "Academic",
        "question": "How many books can a student borrow from the library?",
        "expected_file": ACADEMIC_FILE,
        "expected_chunk": 2,
    },
    {
        "domain": "Academic",
        "question": "How long is the standard library borrowing period?",
        "expected_file": ACADEMIC_FILE,
        "expected_chunk": 2,
    },
    {
        "domain": "Academic",
        "question": "What activities are included in internal assessment?",
        "expected_file": ACADEMIC_FILE,
        "expected_chunk": 1,
    },
    {
        "domain": "Academic",
        "question": "Where can students request their academic transcripts?",
        "expected_file": ACADEMIC_FILE,
        "expected_chunk": 2,
    },
    {
        "domain": "Networking",
        "question": "What is the main purpose of a computer network?",
        "expected_file": NETWORKING_FILE,
        "expected_chunk": 0,
    },
    {
        "domain": "Networking",
        "question": "What is the difference between LAN and WAN?",
        "expected_file": NETWORKING_FILE,
        "expected_chunk": 0,
    },
    {
        "domain": "Networking",
        "question": "Which network device forwards packets between different networks?",
        "expected_file": NETWORKING_FILE,
        "expected_chunk": 1,
    },
    {
        "domain": "Networking",
        "question": "Which protocol provides reliable connection-oriented communication?",
        "expected_file": NETWORKING_FILE,
        "expected_chunk": 2,
    },
    {
        "domain": "Networking",
        "question": "How many bits are used in an IPv4 address?",
        "expected_file": NETWORKING_FILE,
        "expected_chunk": 2,
    },
        {
        "domain": "IT Support",
        "question": "What is the status of ticket T-503?",
        "expected_file": IT_SUPPORT_FILE,
        "expected_chunk": 1,
    },
]
   

def run_retrieval_evaluation() -> dict:
    """Run exact chunk-level Hit@K evaluation against the current Qdrant index."""

    results = []

    hit_counts = {
        1: 0,
        3: 0,
        5: 0,
    }

    domain_stats = {}

    for test in TEST_CASES:
        retrieved = retrieve_relevant_chunks(
            query=test["question"],
            top_k=5,
            allowed_filenames=ALLOWED_FILES,
        )

        expected = (
            test["expected_file"],
            test["expected_chunk"],
        )

        ranked_results = []

        for rank, item in enumerate(retrieved, start=1):
            ranked_results.append({
                "rank": rank,
                "filename": item.get("filename"),
                "chunk_index": item.get("chunk_index"),
                "similarity_score": item.get("similarity_score"),
                "keyword_score": item.get("keyword_score"),
                "relevance_score": item.get("relevance_score"),
                "text": item.get("text", ""),
                "is_expected": (
                    item.get("filename"),
                    item.get("chunk_index"),
                ) == expected,
            })

        hits = {}

        for k in (1, 3, 5):
            passed = any(
                (
                    item.get("filename"),
                    item.get("chunk_index"),
                ) == expected
                for item in retrieved[:k]
            )

            hits[f"hit_at_{k}"] = passed

            if passed:
                hit_counts[k] += 1

        domain = test["domain"]

        if domain not in domain_stats:
            domain_stats[domain] = {
                "total": 0,
                "hit_at_1": 0,
                "hit_at_3": 0,
                "hit_at_5": 0,
            }

        domain_stats[domain]["total"] += 1

        for k in (1, 3, 5):
            if hits[f"hit_at_{k}"]:
                domain_stats[domain][f"hit_at_{k}"] += 1

        results.append({
            "domain": domain,
            "question": test["question"],
            "expected_filename": test["expected_file"],
            "expected_chunk": test["expected_chunk"],
            "retrieved_count": len(ranked_results),
            "hits": hits,
            "passed": hits["hit_at_1"],
            "retrieved": ranked_results,
        })

    total = len(TEST_CASES)

    metrics = {
        f"hit_at_{k}": {
            "passed": hit_counts[k],
            "total": total,
            "percentage": round(
                (hit_counts[k] / total) * 100,
                2,
            ) if total else 0,
        }
        for k in (1, 3, 5)
    }

    return {
        "success": True,
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
        "total_questions": total,
        "metrics": metrics,
        "domain_breakdown": domain_stats,
        "results": results,
    }