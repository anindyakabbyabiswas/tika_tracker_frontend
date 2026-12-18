-- Ask Tika (FR-AST-01..04). Cache of verified answers, reused when the AI providers fail (NFR-AVL-01).
-- Keyed by a hash of the language, the redacted question and the knowledge-base version: a re-ingest
-- makes old entries unreachable. Answers about a person's own record are never cached.
create table if not exists tika.assistant_cache (
  key        text primary key,
  language   text not null,
  answer     text not null,
  citations  jsonb not null default '[]'::jsonb,
  kb_version text not null,
  created_at timestamptz not null default now()
);
alter table tika.assistant_cache enable row level security;
-- Who asked about whom is kept for hand-offs and emergency alerts; the log itself holds no names.
alter table tika.assistant_log add column if not exists account_id uuid references tika.account(id);
alter table tika.assistant_log add column if not exists subject_id uuid references tika.person(id);
