
"""Update domain metadata on existing Qdrant document chunks."""

from collections import defaultdict
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.services.domain_service import (
    infer_knowledge_domain
)

from backend.app.services.qdrant_service import (
    get_qdrant_client,
    COLLECTION_NAME
)


def main():

    client = get_qdrant_client()

    if not client.collection_exists(COLLECTION_NAME):
        print(
            f"Collection '{COLLECTION_NAME}' does not exist."
        )
        return

    grouped = defaultdict(list)

    offset = None

    # Read all existing Qdrant chunks
    while True:

        points, next_offset = client.scroll(
            collection_name=COLLECTION_NAME,
            limit=256,
            offset=offset,
            with_payload=True,
            with_vectors=False
        )

        for point in points:

            payload = point.payload or {}

            filename = payload.get("filename")
            text = payload.get("text", "")

            if filename and text:
                grouped[filename].append(
                    (point.id, text)
                )

        if next_offset is None:
            break

        offset = next_offset

    if not grouped:
        print("No document chunks found.")
        return

    summary = defaultdict(int)
    updated = 0

    # Classify each document and update its chunks
    for filename, records in grouped.items():

        domain = infer_knowledge_domain(
            filename,
            [text for _, text in records]
        )

        point_ids = [
            point_id
            for point_id, _ in records
        ]

        client.set_payload(
            collection_name=COLLECTION_NAME,
            payload={"domain": domain},
            points=point_ids,
            wait=True
        )

        summary[domain] += len(point_ids)
        updated += len(point_ids)

        print(
            f"{filename}: {domain} "
            f"({len(point_ids)} chunks)"
        )

    print()
    print(
        f"Updated {updated} chunks "
        f"across {len(grouped)} documents."
    )

    print("\nDomain totals:")

    for domain, count in sorted(summary.items()):
        print(f"  {domain}: {count}")


if __name__ == "__main__":
    main()
