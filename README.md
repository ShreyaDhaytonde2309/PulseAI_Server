# PulseAI Server

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Supabase](https://img.shields.io/badge/Supabase-Postgres%20%2B%20pgvector-3ECF8E?logo=supabase&logoColor=white)
![OpenAI](https://img.shields.io/badge/OpenAI-gpt--4o--mini-412991?logo=openai&logoColor=white)
![uv](https://img.shields.io/badge/uv-package%20manager-DE5FE9)

API for **PulseAI**, a customer feedback analytics platform. Customers submit free-text reviews, an LLM sorts them into categories, sentiments and themes, and the results power a dashboard, a searchable explorer and a chatbot that can answer questions about the feedback in plain language.

The web client lives in [PulseAI_Client](https://github.com/ShreyaDhaytonde2309/PulseAI_Client).

## Contents

- [Overview](#overview)
- [Features](#features)
- [Architecture](#architecture)
- [How it works](#how-it-works)
- [Tech stack](#tech-stack)
- [Getting started](#getting-started)
- [Configuration](#configuration)
- [Background processing](#background-processing)
- [API reference](#api-reference)
- [Data model](#data-model)
- [Project structure](#project-structure)
- [Troubleshooting](#troubleshooting)
- [Contributing](#contributing)

## Overview

A growing pile of reviews is hard to read one by one. PulseAI turns it into answers:

1. A customer review is **submitted** and queued instantly.
2. A scheduled job **classifies** each review in batches: which topics it covers, how the customer feels about each one, and a short theme label.
3. Reviews are **embedded** so they can be searched by meaning, not just by keyword.
4. Teams explore the results through **dashboard statistics**, a **filterable feed** and a **chatbot** that mixes exact database counts with semantic search.

## Features

- **Queue first, classify later**: submitting a review never waits on an LLM call, and one batch call classifies up to 200 reviews, which keeps cost and latency low
- **Multi-topic classification**: a review that mentions both delivery and product quality becomes one row per category, each with its own sentiment and theme
- **11 fixed categories** and 4 sentiments, enforced by Postgres enums so the data stays consistent
- **Vector search** over review embeddings with pgvector, with optional category, sentiment, theme and date filters
- **Smart chatbot**: splits a multi-part question, routes each part to a greeting, an exact analytics query or semantic search, and resolves phrases like "last month" or "day before yesterday" into real dates
- **Dashboard summary** with distributions, top themes and an LLM-written executive summary that fails gracefully
- **Reliable background job**: reviews are claimed atomically, failed batches are released for retry, and logs rotate automatically
- **Multilingual**: reviews can be written in any language

## Architecture

```mermaid
flowchart TB
    Client["Web client<br/>(Next.js)"]

    subgraph API["FastAPI"]
        Feedback["/feedback<br/>submit, list, process"]
        Dashboard["/dashboard<br/>summary"]
        Chatbot["/chatbot<br/>ask"]
    end

    Cron["Cron job<br/>every N minutes"]
    DB[("Supabase Postgres<br/>pending_reviews, feedback,<br/>feedback_embeddings")]
    OpenAI["OpenAI<br/>classify, embed, chat"]

    Client --> Feedback
    Client --> Dashboard
    Client --> Chatbot
    Feedback --> DB
    Dashboard --> DB
    Dashboard --> OpenAI
    Chatbot --> DB
    Chatbot --> OpenAI
    Cron --> DB
    Cron --> OpenAI
```

## How it works

### From review to insight

```mermaid
flowchart LR
    A[Customer submits review] --> B[Saved in pending_reviews]
    B --> C{Cron job or manual trigger}
    C --> D[Claim all unclaimed reviews]
    D --> E[Split into batches of up to 200]
    E --> F[One LLM call classifies the batch]
    E --> G[One call embeds the batch]
    F --> H[Insert feedback rows]
    G --> I[Insert embeddings]
    H --> J[Delete from pending_reviews]
    I --> J
```

- **Classification** assigns every category that clearly applies, a sentiment judged separately for each category, and a 2 to 4 word theme. Greetings, gibberish and blank input become `Unknown`.
- **Failures are safe**: if a batch fails, its claim is released so the next run retries it, and the other batches are unaffected.
- **No pending reviews** means the job logs a no-op and makes zero LLM calls.

### Answering a chat question

```mermaid
flowchart LR
    Q[Question] --> R[Router splits it into sub-questions]
    R --> G[Greeting]
    R --> A[Analytics]
    R --> S[Semantic or recent listing]
    G --> W[Friendly reply]
    A --> X[Exact counts from the database, phrased by the model]
    S --> Y[20 most similar reviews, or the 10 most recent]
    Y --> Z[Answer from those reviews only]
    W --> O[Combined plain-text answer]
    X --> O
    Z --> O
```

- **Analytics** questions such as "how many negative reviews last week" or "which category has the most complaints" are computed with real queries, so numbers are never guessed.
- **Semantic** questions embed the question and call the `match_feedback` database function, then the model answers using only the retrieved reviews.
- **Dates** in the question are resolved against today's date and applied as an exact filter.

## Tech stack

| Area | Technology |
|---|---|
| Framework | FastAPI, Uvicorn |
| Database | Supabase (Postgres) with the `pgvector` extension |
| LLM | OpenAI `gpt-4o-mini` for classification, routing, answers and summaries |
| Embeddings | OpenAI `text-embedding-3-small` (1536 dimensions) |
| Data handling | pandas, Pydantic, pydantic-settings |
| Scheduling | python-crontab (OS-level cron) |
| Packaging | uv with `pyproject.toml` and `uv.lock` |

## Getting started

### Prerequisites

- Python 3.10 or newer (the repo pins 3.10 in `.python-version`)
- [uv](https://docs.astral.sh/uv/getting-started/installation/)
- A Supabase project
- An OpenAI API key

### 1. Install

```bash
git clone https://github.com/ShreyaDhaytonde2309/PulseAI_Server.git
cd PulseAI_Server
uv sync
```

### 2. Configure

```bash
cp .env.example .env
```

Fill in `SUPABASE_URL`, `SUPABASE_KEY` and `OPENAI_API_KEY`. See [Configuration](#configuration).

### 3. Set up the database

Open the Supabase SQL editor and run these files in order:

1. `supabase/schema.sql` enables `pgvector`, creates the enums and the `feedback` and `feedback_embeddings` tables, and adds the `match_feedback` search function.
2. `supabase/migrations/add_pending_reviews_table.sql` creates the queue table.

`supabase/migrations/add_unknown_to_sentiment_enum.sql` is only needed if your database was created before the `unknown` sentiment existed. Fresh installs already have it.

### 4. Run

```bash
uv run uvicorn app.main:app --reload
```

The API is at `http://localhost:8000`, and interactive docs are at `http://localhost:8000/docs`.

```bash
curl http://localhost:8000/
```

```json
{ "status": "ok" }
```

Then start the [client](https://github.com/ShreyaDhaytonde2309/PulseAI_Client) on `http://localhost:3000`. CORS in `app/main.py` allows that origin, so add yours there when deploying elsewhere.

### 5. Process reviews

Submitted reviews wait in the queue until the job runs. Trigger it once by hand, or install the schedule:

```bash
curl -X POST http://localhost:8000/feedback/process-pending
```

See [Background processing](#background-processing) for the scheduled job.

## Configuration

| Variable | Required | Default | Description |
|---|---|---|---|
| `SUPABASE_URL` | yes | | Supabase project URL |
| `SUPABASE_KEY` | yes | | Supabase service or anon key |
| `OPENAI_API_KEY` | yes | | Used for classification, embeddings, chat and summaries |
| `CRON_INTERVAL_MINUTES` | no | `60` | How often the scheduled job runs |
| `REVIEW_BATCH_SIZE` | no | `200` | Maximum reviews per classification and embedding call |

The app refuses to start if a required variable is missing. Use a server-side key and keep `.env` out of version control (it is already ignored).

## Background processing

An OS-level cron job runs `app.review_processor` on a schedule, so classification keeps working without a long-running worker.

```bash
uv run python -m app.cron_manager install
uv run python -m app.cron_manager install --interval-minutes 15
uv run python -m app.cron_manager status
uv run python -m app.cron_manager uninstall
```

| Command | What it does |
|---|---|
| `install` | Adds a crontab entry using `CRON_INTERVAL_MINUTES`, or the value from `--interval-minutes`. Safe to run again, it replaces the old entry |
| `status` | Shows the crontab entry and the last 20 log lines |
| `uninstall` | Removes the entry |

- The interval must be under 60 minutes, or a multiple of 60.
- Logs go to `cron.log`, rotated at 5 MB with 3 backups. `cron_stderr.log` only catches startup failures such as `uv` missing from the PATH.
- You can run one cycle yourself with `POST /feedback/process-pending` or `uv run python -m app.review_processor`.

## API reference

Interactive documentation is available at `/docs`. All request bodies are JSON.

| Method and path | Description |
|---|---|
| `GET /` | Health check |
| `POST /feedback/submit` | Queue a review |
| `POST /feedback/process-pending` | Run the processing job now |
| `GET /feedback/` | List classified feedback with filters and pagination |
| `GET /dashboard/summary` | Totals, distributions, top themes and an AI summary |
| `POST /chatbot/ask` | Ask a question about the feedback |

### Queue a review

```bash
curl -X POST http://localhost:8000/feedback/submit \
  -H "Content-Type: application/json" \
  -d '{"review_text":"The package arrived late and the box was damaged, but support replaced it quickly."}'
```

```json
{ "status": "queued", "id": 42 }
```

`review_text` can be up to 5000 characters. No LLM call happens here.

### Run the processing job

```bash
curl -X POST http://localhost:8000/feedback/process-pending
```

```json
{ "status": "done" }
```

### List feedback

```bash
curl "http://localhost:8000/feedback/?sentiment=negative&category=Delivery%20%26%20Shipping&page=1&page_size=20"
```

| Query parameter | Description |
|---|---|
| `category` | One of the 11 categories |
| `sentiment` | `positive`, `negative`, `neutral` or `unknown` |
| `theme` | Exact theme label |
| `search` | Case-insensitive text search in the review |
| `start_date`, `end_date` | Created-at range |
| `page`, `page_size` | Pagination, default page size 20 |

```json
{
  "items": [
    {
      "id": 108,
      "created_at": "2026-12-17T10:15:00+00:00",
      "review_text": "The package arrived late and the box was damaged, but support replaced it quickly.",
      "feedback_category": "Delivery & Shipping",
      "sentiment": "negative",
      "theme": "Late Delivery"
    }
  ],
  "total": 1,
  "page": 1,
  "page_size": 20,
  "total_pages": 1
}
```

A review with several topics appears once per category.

### Dashboard summary

```bash
curl "http://localhost:8000/dashboard/summary?start_date=2026-12-01&end_date=2026-12-18"
```

```json
{
  "start_date": "2026-12-01",
  "end_date": "2026-12-18",
  "total_feedback": 320,
  "sentiment_distribution": { "positive": 140, "negative": 120, "neutral": 55, "unknown": 5 },
  "category_distribution": { "Delivery & Shipping": 90, "Product Quality": 75 },
  "top_themes": [{ "theme": "Late Delivery", "count": 41 }],
  "insight": "Delivery delays drove most negative feedback this period...",
  "insight_error": null
}
```

Both dates are optional and inclusive. If the summary cannot be generated, the numbers are still returned and `insight_error` explains why.

### Ask the chatbot

```bash
curl -X POST http://localhost:8000/chatbot/ask \
  -H "Content-Type: application/json" \
  -d '{"question":"Which category got the most negative reviews last month?"}'
```

The response is plain text. `question` can be up to 1000 characters.

## Data model

| Table | Purpose |
|---|---|
| `pending_reviews` | Queue of raw reviews. `claimed_at` marks rows a running job has taken |
| `feedback` | One row per review and category: `feedback_category`, `sentiment`, `theme`, `review_text`, `created_at` |
| `feedback_embeddings` | One 1536-dimension vector per feedback row, removed automatically with it |

`match_feedback(query_embedding, match_count, ...)` returns the closest reviews by cosine distance, with optional filters for categories, sentiments, themes and a date range.

### Categories

| Category | Covers |
|---|---|
| Product Quality | Durability, defects, materials, performance |
| Delivery & Shipping | Late or damaged deliveries, wrong items, tracking |
| Pricing & Value | Price, discounts, value for money |
| Customer Service | Support responsiveness, seller communication |
| Returns & Refunds | Return process, refund delays, replacements |
| Packaging | Box condition, packaging quality, tampering |
| Product Description Accuracy | Size, color or spec mismatch with the listing |
| App/Website Experience | Checkout, search, UI bugs, payment failures |
| Authenticity/Counterfeit Concerns | Suspected fake products |
| General Praise/Complaint | Vague opinions with no specific topic |
| Unknown | Greetings, gibberish or blank input |

The same list lives in `app/enums.py`, `app/prompts.py` and `supabase/schema.sql`. Update all three together if the taxonomy changes.

## Project structure

```
app/
├── main.py              App setup, CORS, router registration
├── config.py            Settings loaded and validated from the environment
├── database.py          Supabase client
├── models.py            Request and result models
├── enums.py             Feedback categories and sentiments
├── constants.py         Default category for empty input
├── prompts.py           Prompt templates and the category taxonomy
├── llm.py               OpenAI calls: classify, embed, answer, summarize
├── review_processor.py  Batch job that classifies and embeds queued reviews
├── cron_manager.py      Installs and reports on the scheduled job
└── routes/
    ├── feedback.py      Submit, process, list
    ├── dashboard.py     Summary
    └── chatbot.py       Question router and answers
supabase/
├── schema.sql           Enums, tables, indexes and the similarity function
└── migrations/          Queue table and the unknown sentiment value
```

## Troubleshooting

| Problem | Fix |
|---|---|
| Startup fails with a validation error naming `SUPABASE_URL`, `SUPABASE_KEY` or `OPENAI_API_KEY` | Fill in the missing value in `.env` |
| Submitting works but the dashboard is empty | Reviews are only classified when the job runs. Call `POST /feedback/process-pending` or install the cron job |
| `relation "pending_reviews" does not exist` | Run `supabase/migrations/add_pending_reviews_table.sql` |
| `type "vector" does not exist` | Run `supabase/schema.sql`, which enables the `pgvector` extension |
| The chatbot says it does not have enough feedback data | Process pending reviews first, so embeddings exist |
| Browser shows a CORS error | Add your client origin to `allow_origins` in `app/main.py` |
| `cron_manager install` reports `uv binary not found` | Make sure `uv` is on the PATH of the shell you run it from |
| A scheduled run seems to do nothing | Check `uv run python -m app.cron_manager status`. A run with nothing queued logs a no-op |
| 422 response on submit or ask | The review is over 5000 characters, or the question is over 1000 |

## Contributing

Work happens on short-lived branches named `feature/<area>`, `fix/<topic>` or `docs/<topic>` and lands on `main` through pull requests. There is no automated test suite yet, so check changes by loading the app (`uv run python -c "import app.main"`) and trying the endpoints at `/docs`.
