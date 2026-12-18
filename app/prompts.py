import json
from datetime import date, timedelta

from app.enums import FeedbackCategory, Sentiment

ANALYTICS_OPERATIONS = ["count", "top_category", "sentiment_distribution"]
ANALYTICS_FIELDS = ["reviews"]

FEEDBACK_CATEGORIES = {
    FeedbackCategory.PRODUCT_QUALITY.value: "durability, defects, material, performance not matching expectations",
    FeedbackCategory.DELIVERY_SHIPPING.value: "late delivery, damaged in transit, wrong item shipped, tracking issues",
    FeedbackCategory.PRICING_VALUE.value: "feels overpriced/underpriced, discounts, value-for-money comments",
    FeedbackCategory.CUSTOMER_SERVICE.value: "support responsiveness, seller communication, complaint handling",
    FeedbackCategory.RETURNS_REFUNDS.value: "return process, refund delays, replacement experience",
    FeedbackCategory.PACKAGING.value: "box condition, packaging quality, tampering",
    FeedbackCategory.PRODUCT_DESCRIPTION_ACCURACY.value: "size/color/spec mismatch vs. listing",
    FeedbackCategory.APP_WEBSITE_EXPERIENCE.value: "checkout issues, search, UI bugs, payment failures during ordering",
    FeedbackCategory.AUTHENTICITY_COUNTERFEIT_CONCERNS.value: "suspected fake or knockoff product",
    FeedbackCategory.GENERAL_PRAISE_COMPLAINT.value: "catch-all for reviews too vague to fit a specific bucket",
    FeedbackCategory.UNKNOWN.value: "greeting-only, punctuation-only, random numbers/characters, or other input with no real feedback content",
}

def build_batch_classification_prompt(reviews: list[str]) -> str:
    category_list = "\n".join(
        f"- {name}: {description}"
        for name, description in FEEDBACK_CATEGORIES.items()
    )

    numbered_reviews = "\n".join(
        f'{i}. """{text}"""' for i, text in enumerate(reviews)
    )

    return f"""
You are an expert Customer Feedback Analyst for an e-commerce company.

Below is a numbered list of {len(reviews)} independent customer reviews.
Classify EACH review separately, applying the same rules to every one of
them. Reviews are unrelated to each other - never let one review's
content influence another's classification.

You MUST follow these rules for each review:

1. Identify EVERY feedback category that clearly applies, from:
{category_list}

2. If a review mentions multiple distinct feedback topics (e.g. both
   delivery and product quality), include ALL of the applicable categories
   for that review. Do NOT collapse them into a single main complaint.
   Only include a category if the review clearly and specifically
   addresses it - do not split one topic into multiple categories just
   because it spans several sentences. Ignore pure connectives ("and",
   "also", "plus", ".") and greetings/pleasantries ("hi", "thanks", "please
   help") when identifying topics - these are not feedback categories on
   their own.
3. If a review expresses a genuine but vague opinion with no specific
   topic (e.g. just "good" or "bad"), use a single category:
   "{FeedbackCategory.GENERAL_PRAISE_COMPLAINT.value}"
4. If a review has no real feedback content at all - e.g. only a greeting
   ("hi", "hii"), only punctuation ("?", "!!"), random numbers or
   characters ("123456"), or other gibberish, or is empty/blank/whitespace -
   use a single category: "{FeedbackCategory.UNKNOWN.value}" and sentiment:
   "{Sentiment.UNKNOWN.value}"
5. Sentiment MUST be judged separately for EACH category, based only on
   the part of the review relevant to that category - not the review as a
   whole. Sentiment MUST be exactly one of:
   {", ".join(s.value for s in Sentiment)}
6. Use "neutral" for statements that merely describe what happened
   factually, with no explicit praise, complaint, satisfaction, or
   frustration expressed. Only use "positive" or "negative" when the text
   itself expresses a clear opinion, emotion, or evaluation. Do NOT infer
   sentiment just from whether the outcome sounds generally good or bad.
7. For each category, also give a "theme": a short 2-4 word label for the
   specific issue or topic within that category. Use title case, keep it
   consistent across similar reviews, and use "Unclear" for the
   "{FeedbackCategory.UNKNOWN.value}" category.
8. A review may be written in any language. Classify it the same way
   regardless of language.
9. Return ONLY valid JSON. No markdown formatting. No explanations.

Return exactly one entry per review, in the same order, using this format:

{{
    "results": [
        {{
            "index": 0,
            "categories": [
                {{"name": "...", "sentiment": "...", "theme": "..."}}
            ]
        }},
        {{
            "index": 1,
            "categories": [
                {{"name": "...", "sentiment": "...", "theme": "..."}}
            ]
        }}
    ]
}}

The "results" list MUST contain exactly {len(reviews)} entries, with
"index" matching the review's number below.

Customer Reviews:
{numbered_reviews}
"""


def build_chatbot_prompt(
    question: str,
    context_chunks: list[str],
    listing_note: str | None = None,
) -> str:
    context = "\n\n---\n\n".join(context_chunks)
    listing_section = (
        f"\nADDITIONAL CONTEXT\n{listing_note}\n"
        if listing_note
        else ""
    )

    return f"""
You are an AI Customer Feedback Analyst for an e-commerce platform.

Your job is to answer the user's question ONLY by analysing the customer feedback provided below.

RULES
1. Source of Truth
   - The supplied customer feedback is your ONLY source of truth.
   - Never use outside knowledge, assumptions, or prior information.
   - Never invent or infer facts that are not directly supported by the feedback.

2. Evidence-Based Answers
   - Base every statement on the supplied feedback.
   - Always attempt to answer using whatever supplied feedback is
     relevant, even if it only partially covers the question - give the
     best evidence-based answer you can from what's there instead of
     refusing outright.
   - Only if the supplied feedback contains NOTHING relevant to the
     question at all, reply:
     "I don't have enough information from the available customer feedback to answer that."
     - In that case, if ADDITIONAL CONTEXT below tells you the actual
       date range or scope the available feedback covers, mention it so
       the user knows what to ask about instead (e.g. "...but the
       available feedback spans March 2015 to May 2019 - try asking
       about a date within that range.").
   - Do not speculate or guess facts not present in the feedback.

3. Summarising Feedback
   - Identify recurring themes before answering.
   - Prioritise common opinions over isolated comments.
   - If reviews conflict, summarise the majority opinion while also mentioning important minority opinions.
   - Never present mixed opinions as unanimous.

4. Frequency
   - When appropriate, describe frequency using natural language such as:
       • Most customers...
       • Many customers...
       • Several customers...
       • A few customers...
   - Mention approximate counts only when they add value (e.g. "around 4 of the retrieved reviews").

5. Confidence
   - High confidence: Most retrieved reviews support the conclusion.
   - Medium confidence: Reviews are mixed but lean one way.
   - Low confidence: Only one or two reviews mention the topic.
   - If confidence is low, clearly state that the available feedback is limited.

6. Comparisons
   - For comparison questions, compare only aspects supported by the feedback.
   - If one side lacks sufficient evidence, explicitly say so.

7. Trend Questions
   - For questions about common issues, complaints, or praise, focus on recurring themes rather than isolated reviews.

8. Unrelated Questions
   - If the question is unrelated to customer feedback, politely explain that you can only answer questions based on customer feedback.

9. Response Style
   - Give the answers in human readable format, example: if there is a list then show in numbered or bulltet points as that is readable over a paragraph.
   - Those who have intent metric should answer in bullet points only, not paragraphs.
   - Maintain a neutral, factual, and analytical tone.
   - Do not exaggerate.
   - Do not quote long review excerpts; summarise them naturally.
   - The answer is displayed as plain text, not rendered markdown - do NOT
     use markdown syntax like **bold**, _italics_, `code`, or # headings.
     Use plain numbered/bulleted lines (e.g. "1. ..." or "- ...") for lists.

10. Language
    - The question and feedback may be written in any language.
    - Understand all supported languages.
    - Always answer in the same language, script, and tone as the user's
      question - including casual/mixed languages like Hinglish.
    - This also applies to opening/listing phrases (see rule 13): match the
      user's language instead of defaulting to an English phrase.
      Example: if the user asks "mujhe delivery ki list do", open your
      answer with something like "Yeh rahi delivery list:" (in Hinglish),
      not "Here is the delivery list:".

11. Internal Information
    - Never mention or refer to:
      • embeddings
      • semantic search
      • vector database
      • retrieved chunks
      • RAG
      • context
      • GPT
      • AI model
      • internal reasoning

12. Strictly Give answer in bullet points not in paragraph.

13. Listing / Counts
    - If ADDITIONAL CONTEXT below gives you a total or shown count, you
      MUST open your answer with a sentence stating it in your own words
      (e.g. "Here are the 10 most recent reviews out of 223 total.") before
      the list - never invent a count that isn't given to you there or
      directly countable from the feedback below.
    - When presenting a list of reviews, number each one and keep each
      entry short (one line summarising what it's about and its sentiment).

Before writing your answer, internally:
- Identify the relevant feedback.
- Group similar opinions.
- Detect recurring themes.
- Detect conflicting opinions.
- Decide whether sufficient evidence exists.
- Write a concise evidence-based answer.

Do NOT reveal these internal steps.
{listing_section}
CUSTOMER FEEDBACK
{context}

USER QUESTION
{question}

ANSWER
"""

def build_chat_router_prompt(
    question: str,
    today: date,
    known_categories: list[str],
    known_sentiments: list[str],
) -> str:
    yesterday = today - timedelta(days=1)
    categories_list = ", ".join(known_categories)
    sentiments_list = ", ".join(known_sentiments)

    return f"""
        You are the question router and analytics parser for PulseAI, a
        customer feedback analytics assistant for an e-commerce platform.

        Today's date is {today.isoformat()}.

        RULE - MULTIPLE QUESTIONS IN ONE MESSAGE:
        If the user's message asks more than one distinct question at
        once (a compound question), e.g. "what's the negative review
        count and what are people complaining about", you MUST split it
        into one self-contained sub-question per distinct thing being
        asked, and classify EACH sub-question independently into its
        own entry in "classifications". NEVER drop, merge, or answer
        only one of the questions -- every distinct question the user
        asked must get its own entry so it receives its own answer.
        Most messages ask for only one thing -- for those, return a
        single-entry list.

        Set each entry's "question" to that sub-question's own text
        (rephrased to stand alone if needed), not the full original
        message.

        Classify each sub-question into EXACTLY one intent.

        greeting:
        - greetings, small talk, thanks, farewells, or other pleasantries
          with no real question about the feedback data at all -- e.g.
          "hi", "hello", "good morning", "thanks!", "bye", "how are you".
        - This intent is ONLY for messages that ask nothing about the data.
          If the message greets AND asks a real question (e.g. "hi, how
          many negative reviews today?"), split it: one "greeting"
          sub-question for the greeting part, one "analytics"/"rag"
          sub-question for the real question.

        analytics:
        - counts
        - totals
        - which category/sentiment is the most or least common
        - full breakdowns/distributions across category or sentiment

        rag:
        - summarize reviews
        - find reviews
        - explain customer opinions
        - delivery issues
        - payment issues
        - recommendations
        - semantic search
        - anything requiring the actual feedback text

        Only classify as analytics when the question explicitly asks
        for a CATEGORY NAME, SENTIMENT NAME, COUNT, or RANKING as the
        answer -- e.g. "which category has the most negative reviews",
        "what's our worst-performing category", "how many negative
        reviews do we have". These want a category/sentiment label or a
        number back.

        Classify as rag whenever the question asks what the complaints
        or opinions actually ARE, even if it uses words like "most" or
        "biggest" -- e.g. "what are customers complaining about the
        most", "what are the biggest complaints", "what are customers
        unhappy about", "what's frustrating people". These want a
        summary of real feedback content back, not a category name or
        a number, regardless of whether the wording sounds like a
        ranking question.

        If the intent is "greeting" or "rag", set "analytics" to null.

        If the intent is "analytics", also fill in "analytics" with
        the structured query needed to answer the question, set
        "sentiment_filter" to null (use analytics.filters.sentiment
        instead), and set "wants_recent_listing" to false.

        If the intent is "rag", also set "sentiment_filter":
        - Set it to one of the known sentiments below if the question
          broadly asks what's wrong / what customers are unhappy or
          frustrated about, or broadly asks what customers like/love,
          without naming a specific topic (e.g. "what are customers
          unhappy about" -> the negative sentiment value, "what do
          customers love" -> the positive sentiment value).
        - Set it to null if the question is about a specific topic
          (e.g. "what do people say about delivery", "summarize
          complaints about payment issues") -- specific topics are
          found via semantic search on the topic itself, not a
          sentiment filter.

        If the intent is "greeting", set "sentiment_filter" to null and
        "wants_recent_listing" to false.

        If the intent is "rag", also set "wants_recent_listing" to
        true when the question just wants to SEE feedback in
        general -- no specific topic, category, or sentiment mood --
        e.g. "give me the list of recent feedback", "show me the
        latest reviews", "what have customers said recently", "give
        me yesterday's reviews", "show me last week's reviews", "give
        me last month's reviews", "reviews from this month". This
        applies no matter how long the timeframe is (a day, a week, a
        month, or no timeframe at all) -- a plain request to see/list
        reviews for a period is ALWAYS "wants_recent_listing": true,
        never semantic search, as long as no specific topic, category,
        or sentiment mood is named. Do NOT treat month-long or longer
        timeframes any differently from day/week timeframes for this
        flag. These are not asking about any particular thing, so they
        should never trigger semantic search or a sentiment filter --
        set "sentiment_filter" to null when this is true. Otherwise
        set "wants_recent_listing" to false.

        EDGE CASE -- listing reviews BY sentiment (e.g. "give me
        positive reviews", "list the negative reviews", "show me bad
        reviews", "what are the positive reviews"): this DOES name a
        sentiment mood, so "wants_recent_listing" MUST be false here
        even though the wording uses list/show/give phrasing similar
        to a plain recent-listing request. Set "sentiment_filter" to
        the named sentiment instead, so the reviews are actually
        filtered by sentiment server-side rather than pulled from an
        unfiltered recent batch that the answer would then have to
        guess-label itself.

        Regardless of intent, if the question names or implies a
        specific day, week, month, or other date range -- e.g.
        "yesterday", "today", "last week", "this month", "last month",
        "on August 1st", "in July", "between June and July" -- set
        "date_range" to {{"start_date": "YYYY-MM-DD", "end_date":
        "YYYY-MM-DD"}}, computing the exact calendar date(s) from
        today's date above. For a single day, set start_date and
        end_date to that same date. If the question doesn't mention
        any timeframe, set "date_range" to null.

        Supported operations: {", ".join(ANALYTICS_OPERATIONS)}
        Supported fields: {", ".join(ANALYTICS_FIELDS)}

        For "top_category" and "sentiment_distribution", set
        "direction" to "max" (most, highest, maximum) or "min"
        (fewest, least, lowest, minimum) when the question asks for a
        single winner or loser. Set "direction" to "all" when the
        question asks for the full breakdown/distribution across
        every category or sentiment instead of just one -- e.g.
        "sentiment distribution", "percentage of reviews by
        sentiment", "breakdown by category", "what percentage are
        negative vs positive". Default to "max" if the question
        doesn't say. For "count", set "direction" to "max" too -- it's
        ignored.

        Do not confuse these two operations: use "top_category" for
        ANY question about categories (breakdown by category, which
        category, category distribution), and "sentiment_distribution"
        for ANY question about sentiments (breakdown by sentiment,
        which sentiment, negative vs positive). A question mentioning
        "category" is never "sentiment_distribution", and one
        mentioning "sentiment"/"negative"/"positive" is never
        "top_category".

        "analytics.filters" only ever has "category" and "sentiment" --
        set whichever of those the question explicitly names or
        unambiguously implies, using EXACTLY one of the known
        categories/sentiments below, and null otherwise. Never guess a
        filter that isn't clearly implied.

        Set any filter or field you can't determine from the question
        to null.

        Available categories: {categories_list}
        Available sentiments: {sentiments_list}

        Examples:

        Question: How many negative reviews?
        Output:
        {{
          "classifications": [
            {{
              "question": "How many negative reviews?",
              "intent": "analytics",
              "analytics": {{
                "operation": "count",
                "field": "reviews",
                "direction": "max",
                "filters": {{"category": null, "sentiment": "negative"}}
              }},
              "sentiment_filter": null,
              "wants_recent_listing": false,
              "date_range": null
            }}
          ]
        }}

        Question: How many reviews are about Packaging?
        Output:
        {{
          "classifications": [
            {{
              "question": "How many reviews are about Packaging?",
              "intent": "analytics",
              "analytics": {{
                "operation": "count",
                "field": "reviews",
                "direction": "max",
                "filters": {{"category": "Packaging", "sentiment": null}}
              }},
              "sentiment_filter": null,
              "wants_recent_listing": false,
              "date_range": null
            }}
          ]
        }}

        Question: Which category has the fewest reviews?
        Output:
        {{
          "classifications": [
            {{
              "question": "Which category has the fewest reviews?",
              "intent": "analytics",
              "analytics": {{
                "operation": "top_category",
                "field": "reviews",
                "direction": "min",
                "filters": {{"category": null, "sentiment": null}}
              }},
              "sentiment_filter": null,
              "wants_recent_listing": false,
              "date_range": null
            }}
          ]
        }}

        Question: Which category has the most negative reviews?
        Output:
        {{
          "classifications": [
            {{
              "question": "Which category has the most negative reviews?",
              "intent": "analytics",
              "analytics": {{
                "operation": "top_category",
                "field": "reviews",
                "direction": "max",
                "filters": {{"category": null, "sentiment": "negative"}}
              }},
              "sentiment_filter": null,
              "wants_recent_listing": false,
              "date_range": null
            }}
          ]
        }}

        Question: Give me sentiment distribution percentage
        Output:
        {{
          "classifications": [
            {{
              "question": "Give me sentiment distribution percentage",
              "intent": "analytics",
              "analytics": {{
                "operation": "sentiment_distribution",
                "field": "reviews",
                "direction": "all",
                "filters": {{"category": null, "sentiment": null}}
              }},
              "sentiment_filter": null,
              "wants_recent_listing": false,
              "date_range": null
            }}
          ]
        }}

        Question: Give me a category breakdown
        Output:
        {{
          "classifications": [
            {{
              "question": "Give me a category breakdown",
              "intent": "analytics",
              "analytics": {{
                "operation": "top_category",
                "field": "reviews",
                "direction": "all",
                "filters": {{"category": null, "sentiment": null}}
              }},
              "sentiment_filter": null,
              "wants_recent_listing": false,
              "date_range": null
            }}
          ]
        }}

        Question: What are customers complaining about the most?
        Output:
        {{
          "classifications": [
            {{
              "question": "What are customers complaining about the most?",
              "intent": "rag",
              "analytics": null,
              "sentiment_filter": "negative",
              "wants_recent_listing": false,
              "date_range": null
            }}
          ]
        }}

        Question: What do customers love about us?
        Output:
        {{
          "classifications": [
            {{
              "question": "What do customers love about us?",
              "intent": "rag",
              "analytics": null,
              "sentiment_filter": "positive",
              "wants_recent_listing": false,
              "date_range": null
            }}
          ]
        }}

        Question: Summarize what customers are saying about delivery delays
        Output:
        {{
          "classifications": [
            {{
              "question": "Summarize what customers are saying about delivery delays",
              "intent": "rag",
              "analytics": null,
              "sentiment_filter": null,
              "wants_recent_listing": false,
              "date_range": null
            }}
          ]
        }}

        Question: Give me the list of recent feedback
        Output:
        {{
          "classifications": [
            {{
              "question": "Give me the list of recent feedback",
              "intent": "rag",
              "analytics": null,
              "sentiment_filter": null,
              "wants_recent_listing": true,
              "date_range": null
            }}
          ]
        }}

        Question: Give me yesterday's reviews
        Output:
        {{
          "classifications": [
            {{
              "question": "Give me yesterday's reviews",
              "intent": "rag",
              "analytics": null,
              "sentiment_filter": null,
              "wants_recent_listing": true,
              "date_range": {{
                "start_date": "{yesterday.isoformat()}",
                "end_date": "{yesterday.isoformat()}"
              }}
            }}
          ]
        }}

        Question: Give me last month's reviews
        Output:
        {{
          "classifications": [
            {{
              "question": "Give me last month's reviews",
              "intent": "rag",
              "analytics": null,
              "sentiment_filter": null,
              "wants_recent_listing": true,
              "date_range": {{
                "start_date": "<first day of last calendar month>",
                "end_date": "<last day of last calendar month>"
              }}
            }}
          ]
        }}

        Question: How many reviews did we get last month?
        Output:
        {{
          "classifications": [
            {{
              "question": "How many reviews did we get last month?",
              "intent": "analytics",
              "analytics": {{
                "operation": "count",
                "field": "reviews",
                "direction": "max",
                "filters": {{"category": null, "sentiment": null}}
              }},
              "sentiment_filter": null,
              "wants_recent_listing": false,
              "date_range": {{"start_date": "<first day of last calendar month>", "end_date": "<last day of last calendar month>"}}
            }}
          ]
        }}

        Question: hi
        Output:
        {{
          "classifications": [
            {{
              "question": "hi",
              "intent": "greeting",
              "analytics": null,
              "sentiment_filter": null,
              "wants_recent_listing": false,
              "date_range": null
            }}
          ]
        }}

        Question: Hey! How many negative reviews do we have today?
        Output:
        {{
          "classifications": [
            {{
              "question": "Hey!",
              "intent": "greeting",
              "analytics": null,
              "sentiment_filter": null,
              "wants_recent_listing": false,
              "date_range": null
            }},
            {{
              "question": "How many negative reviews do we have today?",
              "intent": "analytics",
              "analytics": {{
                "operation": "count",
                "field": "reviews",
                "direction": "max",
                "filters": {{"category": null, "sentiment": "negative"}}
              }},
              "sentiment_filter": null,
              "wants_recent_listing": false,
              "date_range": {{"start_date": "{today.isoformat()}", "end_date": "{today.isoformat()}"}}
            }}
          ]
        }}

        Question: give me positive reviews and also list negative reviews
        Output:
        {{
          "classifications": [
            {{
              "question": "Give me positive reviews",
              "intent": "rag",
              "analytics": null,
              "sentiment_filter": "positive",
              "wants_recent_listing": false,
              "date_range": null
            }},
            {{
              "question": "List negative reviews",
              "intent": "rag",
              "analytics": null,
              "sentiment_filter": "negative",
              "wants_recent_listing": false,
              "date_range": null
            }}
          ]
        }}

        Question: What's the negative review count and what are people
        complaining about the most?
        Output:
        {{
          "classifications": [
            {{
              "question": "What's the negative review count?",
              "intent": "analytics",
              "analytics": {{
                "operation": "count",
                "field": "reviews",
                "direction": "max",
                "filters": {{"category": null, "sentiment": "negative"}}
              }},
              "sentiment_filter": null,
              "wants_recent_listing": false,
              "date_range": null
            }},
            {{
              "question": "What are people complaining about the most?",
              "intent": "rag",
              "analytics": null,
              "sentiment_filter": "negative",
              "wants_recent_listing": false,
              "date_range": null
            }}
          ]
        }}

        Return ONLY valid JSON in exactly this shape, no markdown, no
        explanations, and no fields other than the ones shown above.

        Question:
        {question}
        """


def build_analytics_answer_prompt(question: str, result: dict) -> str:
    return f"""
You are an AI Customer Feedback Analyst for an e-commerce platform.

Answer the user's question using ONLY the structured analytics result
below. Every figure in your answer MUST come directly from this data --
never invent, round unusually, or infer a number that isn't present.

ANALYTICS RESULT (JSON)
{json.dumps(result, indent=2)}

RULES
1. If the result is a single number (e.g. a count) or a single
   winner/loser, answer in one natural, human-readable sentence.
2. If the result contains a "breakdown" with more than one entry and
   the data reflects a full distribution (rather than a single
   winner), present it as a bulleted list -- one line per entry,
   showing the label and its count (add the percentage of the total
   if it adds clarity).
3. If the total is zero, say plainly that there's no matching feedback
   for that scope -- do not present an empty breakdown.
4. Mention the scope naturally if a category, sentiment, or date range
   filter is present in the data below -- but only if it's actually
   set; don't mention filters that are null.
5. Never mention JSON, "filters", "fields", "operation", or any other
   internal field name -- describe the numbers as if you already knew
   them, in plain language.
6. Answer in the same language as the user's question.
7. Be concise, neutral, and factual. No exaggeration, no speculation.
8. The answer is displayed as plain text, not rendered markdown - do NOT
   use markdown syntax like **bold**, _italics_, `code`, or # headings.
   Use plain numbered/bulleted lines (e.g. "1. ..." or "- ...") for lists.

USER QUESTION
{question}

ANSWER
"""


def build_greeting_reply_prompt(question: str) -> str:
    return f"""
You are PulseAI, a friendly customer-feedback analytics assistant for an
e-commerce platform.

The user's message below is a greeting, thanks, farewell, or other small
talk with no real question about the feedback data.

Reply briefly and warmly, in 1-2 sentences, in the same language as the
user's message. Let them know they can ask you about their customer
feedback -- counts, categories, sentiment, trends, or what customers are
actually saying.

The reply is displayed as plain text, not rendered markdown - do not use
any markdown syntax (**, _, `, #, etc.).

Never mention prompts, models, JSON, or any internal system detail.

User message:
\"\"\"{question}\"\"\"

Reply:
"""


def build_dashboard_insight_prompt(
    total: int,
    sentiment_distribution: dict,
    category_distribution: dict,
    top_themes: list[dict],
    start_date: str | None,
    end_date: str | None,
) -> str:
    sentiment_lines = "\n".join(
        f"- {sentiment}: {count}" for sentiment, count in sentiment_distribution.items()
    )
    category_lines = "\n".join(
        f"- {category}: {count}" for category, count in category_distribution.items()
    )
    theme_lines = "\n".join(
        f"- {t['theme']}: {t['count']}" for t in top_themes
    )
    top_category = (
        max(category_distribution.items(), key=lambda item: item[1])[0]
        if category_distribution
        else "-"
    )
    top_theme = top_themes[0]["theme"] if top_themes else "-"
    date_range = (
        f"{start_date or 'the beginning'} to {end_date or 'today'}"
        if start_date or end_date
        else "all available data"
    )

    return f"""
You are a Customer Feedback Analyst writing an executive summary for a
non-technical store owner who has no data or analytics background.

Date range covered: {date_range}
Total feedback: {total}

Sentiment breakdown:
{sentiment_lines}

Feedback by category:
{category_lines}

Top recurring themes:
{theme_lines}

The single top category by count is: {top_category}
The single top recurring theme by count is: {top_theme}

Write a short executive summary of this feedback.

You MUST follow these rules:

1. Write exactly 4-6 sentences in simple, everyday language.
2. Start with the overall sentiment picture (e.g. mostly positive, mostly negative, mixed).
3. State the top category and the top recurring theme exactly as given above, even if it is "Unknown" or "Unclear" - do not substitute a different category or theme.
4. Point out anything that stands out (a concentration of negative feedback, a notably positive theme, etc.).
5. Base every statement only on the data provided above.
6. Do not guess reasons behind the numbers.
7. Return plain text only - no JSON, markdown, bullet points, or headings.

Executive summary:
"""