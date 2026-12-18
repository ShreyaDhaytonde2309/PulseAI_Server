from fastapi import APIRouter

from app.database import supabase
from app.enums import FeedbackCategory, Sentiment
from app.models import PendingReviewAck, ReviewSubmission
from app.review_processor import process_pending_reviews

router = APIRouter(prefix="/feedback", tags=["Feedback"])


@router.post("/submit", response_model=PendingReviewAck)
async def submit_feedback(review: ReviewSubmission):
    inserted = (
        supabase.table("pending_reviews")
        .insert({"review_text": review.review_text})
        .execute()
    )
    return {"status": "queued", "id": inserted.data[0]["id"]}


@router.post("/process-pending")
async def process_pending():
    process_pending_reviews()
    return {"status": "done"}


FEEDBACK_COLUMNS = "id, created_at, review_text, feedback_category, sentiment, theme"


FEEDBACK_PAGE_SIZE = 20


@router.get("/")
async def list_feedback(
    category: FeedbackCategory | None = None,
    sentiment: Sentiment | None = None,
    theme: str | None = None,
    search: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    page: int = 1,
    page_size: int = FEEDBACK_PAGE_SIZE,
):
    page = max(page, 1)
    page_size = max(page_size, 1)

    query = (
        supabase.table("feedback")
        .select(FEEDBACK_COLUMNS, count="exact")
        .order("id", desc=True)
    )
    if category:
        query = query.eq("feedback_category", category.value)
    if sentiment:
        query = query.eq("sentiment", sentiment.value)
    if theme:
        query = query.eq("theme", theme)
    if search:
        query = query.ilike("review_text", f"%{search}%")
    if start_date:
        query = query.gte("created_at", start_date)
    if end_date:
        query = query.lte("created_at", end_date)

    start = (page - 1) * page_size
    end = start + page_size - 1
    result = query.range(start, end).execute()

    total = result.count or 0
    total_pages = (total + page_size - 1) // page_size if total else 0

    return {
        "items": result.data,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
    }
