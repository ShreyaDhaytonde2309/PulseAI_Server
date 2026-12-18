from collections import Counter
from datetime import datetime, timedelta, timezone

import pandas as pd

from fastapi import APIRouter, HTTPException

from app.database import supabase
from app.enums import Sentiment
from app.llm import generate_dashboard_insight

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])

FEEDBACK_FETCH_PAGE_SIZE = 1000
TOP_THEMES_LIMIT = 8


def _fetch_all_feedback() -> list[dict]:
    rows = []
    offset = 0
    while True:
        page = (
            supabase.table("feedback")
            .select("feedback_category, sentiment, theme, created_at")
            .order("id")
            .range(offset, offset + FEEDBACK_FETCH_PAGE_SIZE - 1)
            .execute()
            .data
        )
        rows.extend(page)
        if len(page) < FEEDBACK_FETCH_PAGE_SIZE:
            break
        offset += FEEDBACK_FETCH_PAGE_SIZE
    return rows


def _parse_week_range(week: str) -> tuple[pd.Timestamp, pd.Timestamp]:
    try:
        start_str, end_str = week.split("/")
        start = pd.to_datetime(start_str, utc=True)
        end = pd.to_datetime(end_str, utc=True) + pd.Timedelta(days=1)
    except (ValueError, TypeError) as exc:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Invalid week '{week}'. Expected the 'YYYY-MM-DD/YYYY-MM-DD' "
                "format returned in trends[].week."
            ),
        ) from exc
    return start, end


@router.get("/summary")
async def dashboard_summary(start_date: str | None = None, end_date: str | None = None):
    rows = _fetch_all_feedback()

    df = pd.DataFrame(rows)
    if not df.empty:
        df["created_at"] = pd.to_datetime(
            df["created_at"], format="ISO8601", errors="coerce", utc=True
        )
        df = df.dropna(subset=["created_at"])

    scoped_df = df
    if start_date and not scoped_df.empty:
        scoped_df = scoped_df[scoped_df["created_at"] >= pd.to_datetime(start_date, utc=True)]
    if end_date and not scoped_df.empty:
        end = pd.to_datetime(end_date, utc=True) + pd.Timedelta(days=1)
        scoped_df = scoped_df[scoped_df["created_at"] < end]

    sentiment_distribution = {s.value: 0 for s in Sentiment}
    sentiment_distribution.update(Counter(scoped_df.get("sentiment", [])))
    category_distribution = dict(Counter(scoped_df.get("feedback_category", [])))
    top_themes = [
        {"theme": theme, "count": count}
        for theme, count in Counter(scoped_df.get("theme", [])).most_common(TOP_THEMES_LIMIT)
    ]

    total = len(scoped_df)
    insight = None
    insight_error = None
    if total:
        try:
            insight = generate_dashboard_insight(
                total, sentiment_distribution, category_distribution, top_themes, start_date, end_date
            )
        except Exception as exc:
            print(f"dashboard insight generation failed: {exc}")
            insight_error = "Executive summary is temporarily unavailable."
    else:
        insight = "No feedback data yet."

    return {
        "start_date": start_date,
        "end_date": end_date,
        "total_feedback": total,
        "sentiment_distribution": sentiment_distribution,
        "category_distribution": category_distribution,
        "top_themes": top_themes,
        "insight": insight,
        "insight_error": insight_error,
    }

