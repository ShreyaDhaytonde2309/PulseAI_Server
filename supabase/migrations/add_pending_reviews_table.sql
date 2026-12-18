create table if not exists pending_reviews (
  id bigint generated always as identity primary key,
  review_text text not null,
  created_at timestamptz not null default now(),
  claimed_at timestamptz
);

create index if not exists pending_reviews_unclaimed_idx
  on pending_reviews (id)
  where claimed_at is null;
