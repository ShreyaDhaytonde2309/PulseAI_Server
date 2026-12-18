import logging
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler
from pathlib import Path

from app.config import REVIEW_BATCH_SIZE
from app.constants import DEFAULT_CATEGORIES
from app.database import supabase
from app.llm import classify_reviews_batch, embed_texts

logger = logging.getLogger("app.review_processor")

LOG_FILE = Path(__file__).resolve().parent.parent / "cron.log"
LOG_MAX_BYTES = 5_000_000
LOG_BACKUP_COUNT = 3

BATCH_SIZE = REVIEW_BATCH_SIZE


def _claim_pending_reviews() -> list[dict]:
    claimed_at = datetime.now(timezone.utc).isoformat()
    result = (
        supabase.table("pending_reviews")
        .update({"claimed_at": claimed_at})
        .is_("claimed_at", "null")
        .execute()
    )
    return result.data


def _release_claim(review_ids: list[int]) -> None:
    if not review_ids:
        return
    supabase.table("pending_reviews").update({"claimed_at": None}).in_(
        "id", review_ids
    ).execute()


def _process_chunk(chunk: list[dict]) -> None:
    texts = [row["review_text"] for row in chunk]
    classifications = classify_reviews_batch(texts)
    embeddings = embed_texts(texts)

    for row, review_text, classification, review_embedding in zip(
        chunk, texts, classifications, embeddings
    ):
        categories = (
            DEFAULT_CATEGORIES if not review_text.strip() else classification["categories"]
        )
        feedback_rows = [
            {
                "created_at": row["created_at"],
                "feedback_category": entry["name"],
                "sentiment": entry["sentiment"],
                "review_text": review_text,
                "theme": entry.get("theme", "Unclear"),
            }
            for entry in categories
        ]

        inserted = supabase.table("feedback").insert(feedback_rows).execute()

        embedding_rows = [
            {"feedback_id": feedback_row["id"], "embedding": review_embedding}
            for feedback_row in inserted.data
        ]
        if embedding_rows:
            supabase.table("feedback_embeddings").insert(embedding_rows).execute()

    processed_ids = [row["id"] for row in chunk]
    supabase.table("pending_reviews").delete().in_("id", processed_ids).execute()


def process_pending_reviews() -> None:
    claimed = _claim_pending_reviews()

    if not claimed:
        logger.info("No pending reviews to process this cycle - skipping.")
        return

    logger.info("Processing %d pending review(s).", len(claimed))

    chunks = [claimed[i : i + BATCH_SIZE] for i in range(0, len(claimed), BATCH_SIZE)]
    processed_count = 0
    failed_count = 0

    for chunk in chunks:
        try:
            _process_chunk(chunk)
            processed_count += len(chunk)
        except Exception:
            logger.exception(
                "Failed to process a chunk of %d review(s) - releasing for retry.",
                len(chunk),
            )
            _release_claim([row["id"] for row in chunk])
            failed_count += len(chunk)

    logger.info(
        "Finished review processing cycle: %d processed, %d failed/retrying.",
        processed_count,
        failed_count,
    )


if __name__ == "__main__":
    handler = RotatingFileHandler(
        LOG_FILE, maxBytes=LOG_MAX_BYTES, backupCount=LOG_BACKUP_COUNT
    )
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    logging.basicConfig(level=logging.INFO, handlers=[handler])
    process_pending_reviews()
