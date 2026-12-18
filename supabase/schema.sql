create extension if not exists vector;

do $$ begin
  create type feedback_category_enum as enum (
    'Product Quality', 'Delivery & Shipping', 'Pricing & Value',
    'Customer Service', 'Returns & Refunds', 'Packaging',
    'Product Description Accuracy', 'App/Website Experience',
    'Authenticity/Counterfeit Concerns', 'General Praise/Complaint',
    'Unknown'
  );
exception
  when duplicate_object then null;
end $$;

do $$ begin
  create type sentiment_enum as enum ('positive', 'negative', 'neutral', 'unknown');
exception
  when duplicate_object then null;
end $$;

create table if not exists feedback (
  id bigint generated always as identity primary key,
  created_at timestamptz,
  feedback_category feedback_category_enum,
  sentiment sentiment_enum,
  review_text text,
  theme text
);

create index if not exists feedback_theme_idx on feedback (theme);

create table if not exists feedback_embeddings (
  feedback_id bigint primary key references feedback(id) on delete cascade,
  embedding vector(1536)
);


create or replace function match_feedback (
  query_embedding vector(1536),
  match_count int,
  filter_categories text[] default null,
  filter_sentiments text[] default null,
  filter_themes text[] default null,
  filter_start timestamptz default null,
  filter_end timestamptz default null
)
returns table (
    id bigint,
    review_text text,
    feedback_category feedback_category_enum,
    sentiment sentiment_enum,
    theme text,
    similarity float
)
language sql stable
as $$
  select f.id, f.review_text,
         f.feedback_category::feedback_category_enum,
         f.sentiment::sentiment_enum,
         f.theme,
         1 - (fe.embedding <=> query_embedding) as similarity
  from feedback_embeddings fe
  join feedback f on f.id = fe.feedback_id
  where (filter_categories is null or f.feedback_category::text = any(filter_categories))
    and (filter_sentiments is null or f.sentiment::text = any(filter_sentiments))
    and (filter_themes is null or f.theme = any(filter_themes))
    and (filter_start is null or f.created_at >= filter_start)
    and (filter_end is null or f.created_at < filter_end)
  order by fe.embedding <=> query_embedding
  limit match_count;
$$;
