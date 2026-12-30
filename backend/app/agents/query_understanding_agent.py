import re


QUERY_TYPES = {
    "factual",
    "procedural",
    "comparative",
    "ambiguous",
}


COMPARATIVE_PATTERNS = [
    r"\bcompare\b",
    r"\bcomparison\b",
    r"\bdifference between\b",
    r"\bdiffer(?:ence|ent)\b",
    r"\bversus\b",
    r"\bvs\.?\b",
    r"\bbetter than\b",
    r"\bworse than\b",
    r"\bhigher than\b",
    r"\blower than\b",
    r"\bmore than\b",
    r"\bless than\b",
    r"\bmost\b",
    r"\bleast\b",
    r"\bsimilarit(?:y|ies)\b",
]


PROCEDURAL_PATTERNS = [
    r"\bhow do i\b",
    r"\bhow can i\b",
    r"\bhow to\b",
    r"\bsteps to\b",
    r"\bstep[- ]by[- ]step\b",
    r"\bprocedure\b",
    r"\bprocess for\b",
    r"\bworkflow\b",
    r"\binstructions\b",
    r"\bguide\b",
    r"\bconfigure\b",
    r"\binstall\b",
    r"\bsubmit(?:ted|ting)?\b",
    r"\bcreate\b",
    r"\btroubleshoot\b",
    r"\bresolve\b",
    r"\bwhat should i do\b",
    r"\bhow can .* be\b",
    r"\bhow does .* work\b",
]


FACTUAL_PATTERNS = [
    r"\bwhat\b",
    r"\bwho\b",
    r"\bwhose\b",
    r"\bwhen\b",
    r"\bwhere\b",
    r"\bwhich\b",
    r"\bwhy\b",
    r"\bhow many\b",
    r"\bhow much\b",
    r"\bhow long\b",
    r"\bhow old\b",
    r"\bstatus\b",
    r"\bpriority\b",
    r"\blist\b",
    r"\bshow\b",
    r"\bfind\b",
    r"\bidentify\b",
    r"\bcount\b",
    r"\bdefine\b",
    r"\bmeaning\b",
    r"\bgive me\b",
    r"\btell me\b(?!(?:\s+more|\s+about\s+(?:it|this))\b)", 
    r"\bexplain\b",
    r"\breason\b",
    r"\bcause\b",
    r"\bname\b",
    r"\bsummar(?:ize|ise|y)\b",
    r"\bdescribe\b",
    r"\bextract\b",
    r"\bdetails?\b",
    r"\bmention(?:ed)?\b",
    r"\bcontain(?:s|ed)?\b",
    r"\binclude(?:s|d)?\b",
    r"\bqualification(?:s)?\b",
    r"\bexperience\b",
    r"\bskills?\b",
    r"\bobjective\b",
    r"\bconclusion\b",
    r"\bpurpose\b",
    r"\badvantages?\b",
    r"\bdisadvantages?\b",
    r"\bfeatures?\b",
    r"\bT-\d+\b",
]


AMBIGUOUS_PHRASES = {
    "what about it",
    "what about this",
    "what about that",
    "what about the issue",
    "what about the problem",
    "tell me more",
    "tell me about it",
    "tell me about this",
    "explain more",
    "and then",
    "why",
    "how",
    "which one",
    "what is that",
    "is it done",
    "any update",
    "more details",
    "help me",
    "tell me about the issue", 
    "how does it work",
    "how does that work",
    "what is its process",
    "what is the procedure",
    "what is the deadline",
}


def _matches_patterns(
    query: str,
    patterns: list[str]
) -> list[str]:
    return [
        pattern
        for pattern in patterns
        if re.search(pattern, query, flags=re.IGNORECASE)
    ]


def classify_query(query: str) -> dict:
    """
    Classify a question independently of document category.

    The classifier identifies the user's intent. Document
    retrieval determines which uploaded files contain the answer.
    """

    if not isinstance(query, str) or not query.strip():
        raise ValueError("Query cannot be empty.")

    normalized_query = " ".join(query.lower().split())
    normalized_query = re.sub(
        r"[?!.]+$",
        "",
        normalized_query
    ).strip()

    if normalized_query in AMBIGUOUS_PHRASES or re.match(
        r"(something|anything) about\b", normalized_query
    ):
        query_type = "ambiguous"
        confidence = 0.95
        matched_rules = ["vague_follow_up"]

    elif (
        len(normalized_query.split()) <= 2
        and not re.search(
            r"\bT-\d+\b",
            normalized_query,
            re.IGNORECASE
        )
    ):
        query_type = "ambiguous"
        confidence = 0.85
        matched_rules = ["insufficient_query_context"]

    else:
        comparative_matches = _matches_patterns(
            normalized_query,
            COMPARATIVE_PATTERNS
        )

        procedural_matches = _matches_patterns(
            normalized_query,
            PROCEDURAL_PATTERNS
        )

        factual_matches = _matches_patterns(
            normalized_query,
            FACTUAL_PATTERNS
        )

        if comparative_matches:
            query_type = "comparative"
            confidence = 0.95
            matched_rules = comparative_matches

        elif procedural_matches:
            query_type = "procedural"
            confidence = 0.90
            matched_rules = procedural_matches

        elif factual_matches:
            query_type = "factual"
            confidence = 0.90
            matched_rules = factual_matches

        else:
            # A sufficiently descriptive question should be
            # allowed to reach retrieval even if it does not
            # match a predefined question pattern.
            words = re.findall(
                r"\b[a-z0-9]+\b",
                normalized_query
            )

            if len(words) >= 4:
                query_type = "factual"
                confidence = 0.65
                matched_rules = ["descriptive_question_fallback"]
            else:
                query_type = "ambiguous"
                confidence = 0.55
                matched_rules = ["no_clear_intent_pattern"]

    requires_clarification = query_type == "ambiguous"

    return {
        "original_query": query,
        "normalized_query": normalized_query,
        "query_type": query_type,
        "classification_confidence": confidence,
        "routing": (
            "clarification"
            if requires_clarification
            else "retrieval"
        ),
        "requires_clarification": requires_clarification,
        "matched_rules": matched_rules,
    }