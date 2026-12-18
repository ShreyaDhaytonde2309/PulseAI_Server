from pydantic import BaseModel, Field
from typing import Optional, List

from app.enums import FeedbackCategory, Sentiment

MAX_QUESTION_LENGTH = 1000
MAX_REVIEW_LENGTH = 5000

class FeedbackResult(BaseModel):
    id: Optional[int] = None
    created_at: Optional[str] = None
    review_text: str
    feedback_category: FeedbackCategory
    sentiment: Sentiment
    theme: Optional[str] = None

class ChatRequest(BaseModel):
    question: str = Field(..., max_length=MAX_QUESTION_LENGTH)


class ReviewSubmission(BaseModel):
    review_text: str = Field(..., max_length=MAX_REVIEW_LENGTH)


class FeedbackSubmissionResult(BaseModel):
    results: List[FeedbackResult]


class PendingReviewAck(BaseModel):
    status: str
    id: int
