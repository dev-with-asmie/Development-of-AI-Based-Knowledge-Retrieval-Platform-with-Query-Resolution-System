
from pathlib import Path

from backend.app.services.document_extractor import extract_text
from backend.app.services.text_chunker import (
    clean_text,
    split_text_into_chunks,
    split_csv_into_chunks
)
from backend.app.services.embedding_service import generate_embeddings


DOMAIN_KEYWORDS = {
    "HR": [
        "employee", "employees", "leave", "attendance",
        "payroll", "recruitment", "hiring", "human resources",
        "holiday", "salary", "work from home", "remote work",
        "performance appraisal"
    ],
    "IT": [
        "software", "hardware", "computer", "network",
        "wifi", "wi-fi", "internet", "server", "database",
        "technical support", "troubleshooting", "system access"
    ],
    "Security": [
        "information security", "cybersecurity", "cyber security",
        "password", "multi factor authentication", "mfa",
        "phishing", "data breach", "data exposure",
        "confidential data", "access control", "encryption"
    ],
    "Finance": [
        "budget", "invoice", "payment", "reimbursement",
        "financial", "accounting", "expense", "tax",
        "purchase order", "billing"
    ],
    "Operations": [
        "workflow", "procedure", "process", "operations",
        "service request", "ticket", "approval",
        "maintenance", "incident management"
    ]
}


def classify_document_domain(text: str) -> str:
    """
    Assign a document domain using transparent keyword matching.
    Returns Unclassified when no configured domain keywords match.
    """

    normalized = text.lower()
    scores = {}

    for domain, keywords in DOMAIN_KEYWORDS.items():
        scores[domain] = sum(
            normalized.count(keyword)
            for keyword in keywords
        )

    if not scores:
        return "Unclassified"

    best_domain = max(scores, key=scores.get)

    if scores[best_domain] == 0:
        return "Unclassified"

    return best_domain


def process_document(stored_filename: str) -> dict:
    """
    Extract, clean, classify, chunk and generate embeddings
    for an uploaded document.
    """

    extracted_text = extract_text(stored_filename)
    cleaned_text = clean_text(extracted_text)

    domain = classify_document_domain(cleaned_text)

    extension = Path(stored_filename).suffix.lower()

    if extension == ".csv":
        chunks = split_csv_into_chunks(cleaned_text)
    else:
        chunks = split_text_into_chunks(cleaned_text)

    embeddings = generate_embeddings(chunks)

    return {
        "filename": stored_filename,
        "domain": domain,
        "total_characters": len(cleaned_text),
        "total_chunks": len(chunks),
        "chunks": chunks,
        "embeddings": embeddings,
        "embedding_dimensions": (
            len(embeddings[0]) if embeddings else 0
        )
    }
