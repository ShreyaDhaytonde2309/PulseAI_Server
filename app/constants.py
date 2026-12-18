from app.enums import FeedbackCategory, Sentiment

DEFAULT_CATEGORIES = [
    {
        "name": FeedbackCategory.UNKNOWN.value,
        "sentiment": Sentiment.UNKNOWN.value,
        "theme": "Unclear",
    }
]
