import json
from datetime import date

from openai import OpenAI

from app.config import OPENAI_API_KEY
from app.enums import FeedbackCategory, Sentiment
from app.prompts import (
    build_analytics_answer_prompt,
    build_batch_classification_prompt,
    build_chat_router_prompt,
    build_chatbot_prompt,
    build_dashboard_insight_prompt,
    build_greeting_reply_prompt,
)

client = OpenAI(api_key=OPENAI_API_KEY)


def classify_reviews_batch(texts: list[str]) -> list[dict]:
    prompt = build_batch_classification_prompt(texts)

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
        temperature=0,
    )

    parsed = json.loads(response.choices[0].message.content)
    by_index = {
        entry["index"]: entry.get("categories")
        for entry in parsed.get("results", [])
        if isinstance(entry, dict) and "index" in entry
    }

    default_categories = [
        {"name": FeedbackCategory.UNKNOWN.value, "sentiment": Sentiment.UNKNOWN.value}
    ]
    return [
        {"categories": by_index.get(i) or default_categories}
        for i in range(len(texts))
    ]


def embed_text(text: str) -> list[float]:
    response = client.embeddings.create(
        model="text-embedding-3-small",
        input=text,
    )
    if not response.data:
        raise ValueError("No embedding returned from OpenAI.")

    embedding = response.data[0].embedding

    if not embedding:
        raise ValueError("Empty embedding returned from OpenAI.")

    return embedding


def embed_texts(texts: list[str]) -> list[list[float]]:
    response = client.embeddings.create(
        model="text-embedding-3-small",
        input=texts,
    )
    if not response.data or len(response.data) != len(texts):
        raise ValueError("Embedding response did not match the number of inputs.")

    return [item.embedding for item in response.data]


def answer_with_context(
    question: str,
    context_chunks: list[str],
    listing_note: str | None = None,
) -> str:
    prompt = build_chatbot_prompt(question, context_chunks, listing_note)

    response = client.chat.completions.create(
    model="gpt-4o-mini",
    temperature=0.3,
    messages=[
        {
            "role": "system",
            "content": (
                "You are an AI Customer Feedback Analyst. "
                "Answer only using the provided customer feedback."
            ),
        },
        {
            "role": "user",
            "content": prompt,
        },
    ],
)

    answer = response.choices[0].message.content

    return answer


def parse_chat_router(
    question: str,
    today: date,
    known_categories: list[str],
    known_sentiments: list[str],
) -> dict:
    prompt = build_chat_router_prompt(question, today, known_categories, known_sentiments)

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
        temperature=0,
    )

    return json.loads(response.choices[0].message.content)


def generate_analytics_answer(question: str, result: dict) -> str:
    prompt = build_analytics_answer_prompt(question, result)

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.2,
    )

    return response.choices[0].message.content or ""


def generate_greeting_reply(question: str) -> str:
    prompt = build_greeting_reply_prompt(question)

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.5,
    )

    return response.choices[0].message.content or "Hi there!"


def generate_dashboard_insight(
    total: int,
    sentiment_distribution: dict,
    category_distribution: dict,
    top_themes: list[dict],
    start_date: str | None,
    end_date: str | None,
) -> str:
    prompt = build_dashboard_insight_prompt(
        total, sentiment_distribution, category_distribution, top_themes, start_date, end_date
    )

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.3,
    )

    insight = response.choices[0].message.content
    return insight or "No insight available."
