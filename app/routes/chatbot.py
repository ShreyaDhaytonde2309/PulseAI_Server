from collections import Counter
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter
from fastapi.responses import PlainTextResponse

from app.database import supabase
from app.enums import FeedbackCategory, Sentiment
from app.llm import (
    answer_with_context,
    embed_text,
    generate_analytics_answer,
    generate_greeting_reply,
    parse_chat_router,
)
from app.models import ChatRequest

router = APIRouter(prefix="/chatbot", tags=["Chatbot"])

SENTIMENTS = [s.value for s in Sentiment]
CATEGORY_NAMES = [c.value for c in FeedbackCategory]
SEMANTIC_MATCH_COUNT = 20
RECENT_LISTING_LIMIT = 10


def _date_range_bounds(date_range: dict | None) -> tuple[str | None, str | None]:
    if not date_range:
        return None, None

    start_date = date_range.get("start_date")
    end_date = date_range.get("end_date")

    start = f"{start_date}T00:00:00+00:00" if start_date else None
    end = None
    if end_date:
        end_exclusive = (datetime.fromisoformat(end_date) + timedelta(days=1)).date()
        end = f"{end_exclusive.isoformat()}T00:00:00+00:00"

    return start, end


def _breakdown(counts: Counter, direction: str, label: str) -> dict:
    total = sum(counts.values())
    result = {"total": total, "breakdown": dict(counts)}

    if direction != "all" and counts:
        pick = min if direction == "min" else max
        key, count = pick(counts.items(), key=lambda kv: kv[1])
        result[f"top_{label}"] = key
        result[f"top_{label}_count"] = count

    return result


def _run_analytics(analytics: dict, date_range: dict | None) -> dict:
    filters = analytics.get("filters") or {}
    category = filters.get("category")
    sentiment = filters.get("sentiment")
    start, end = _date_range_bounds(date_range)

    query = supabase.table("feedback").select("feedback_category, sentiment")
    if category:
        query = query.eq("feedback_category", category)
    if sentiment:
        query = query.eq("sentiment", sentiment)
    if start:
        query = query.gte("created_at", start)
    if end:
        query = query.lt("created_at", end)

    rows = query.execute().data
    operation = analytics.get("operation")
    direction = analytics.get("direction") or "max"

    result = {
        "operation": operation,
        "category_filter": category,
        "sentiment_filter": sentiment,
        "date_range": date_range,
    }

    if operation == "top_category":
        result.update(_breakdown(Counter(r["feedback_category"] for r in rows), direction, "category"))
    elif operation == "sentiment_distribution":
        result.update(_breakdown(Counter(r["sentiment"] for r in rows), direction, "sentiment"))
    else:
        result["total"] = len(rows)

    return result


def _build_context_chunks(rows: list[dict]) -> list[str]:
    chunks = []
    for row in rows:
        created_at = row.get("created_at")
        date_line = f"\n        Date:\n        {created_at.split('T')[0]}\n" if created_at else ""
        chunks.append(f"""
        Review:
        {row['review_text']}

        Category:
        {row['feedback_category']}

        Sentiment:
        {row['sentiment']}

        Theme:
        {row.get('theme')}
        {date_line}""")
    return chunks


def _date_scope_note(date_range: dict | None) -> str:
    if not date_range:
        return ""
    return (
        f" The system has already resolved the time period referenced in the question to the "
        f"exact calendar range {date_range.get('start_date')} to {date_range.get('end_date')} and "
        f"filtered the reviews below to that range - this IS the period the user meant, regardless "
        f"of the words they used to describe it (e.g. \"day before yesterday\", \"last month\"). "
        f"Treat every review below as being from that period and do not question or re-derive the "
        f"date match yourself."
    )


def _resolve_rag_rows(sub: dict) -> tuple[list[dict], str | None]:
    start, end = _date_range_bounds(sub.get("date_range"))
    date_note = _date_scope_note(sub.get("date_range"))

    if sub.get("wants_recent_listing"):
        query = (
            supabase.table("feedback")
            .select("review_text, feedback_category, sentiment, theme, created_at", count="exact")
            .order("created_at", desc=True)
        )
        if start:
            query = query.gte("created_at", start)
        if end:
            query = query.lt("created_at", end)

        result = query.range(0, RECENT_LISTING_LIMIT - 1).execute()
        rows = result.data
        total = result.count if result.count is not None else len(rows)
        listing_note = f"Total matching reviews available: {total}. Showing the {len(rows)} most recent." + date_note
        return rows, listing_note

    query_embedding = embed_text(sub["question"])
    rpc_params = {"query_embedding": query_embedding, "match_count": SEMANTIC_MATCH_COUNT}
    if sub.get("sentiment_filter"):
        rpc_params["filter_sentiments"] = [sub["sentiment_filter"]]
    if start:
        rpc_params["filter_start"] = start
    if end:
        rpc_params["filter_end"] = end

    matches = supabase.rpc("match_feedback", rpc_params).execute()
    return matches.data, (date_note or None)


@router.post("/ask")
async def ask(payload: ChatRequest):
    question = payload.question
    today = datetime.now(timezone.utc).date()

    router_result = parse_chat_router(question, today, CATEGORY_NAMES, SENTIMENTS)
    classifications = router_result.get("classifications") or []

    if not classifications:
        return PlainTextResponse(
            "I didn't quite understand that - could you rephrase your question?"
        )

    answers = []
    for sub in classifications:
        intent = sub.get("intent")

        if intent == "greeting":
            answers.append(generate_greeting_reply(sub["question"]))
            continue

        if intent == "analytics" and sub.get("analytics"):
            result = _run_analytics(sub["analytics"], sub.get("date_range"))
            answers.append(generate_analytics_answer(sub["question"], result))
            continue

        rows, listing_note = _resolve_rag_rows(sub)
        context_chunks = _build_context_chunks(rows)
        if not context_chunks:
            answers.append("I don't have enough feedback data to answer that question.")
        else:
            answers.append(answer_with_context(sub["question"], context_chunks, listing_note))

    return PlainTextResponse("\n\n".join(answers))
