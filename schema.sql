-- New dedicated project only. Review grants and use a migration workflow.
create extension if not exists vector with schema extensions;
create table if not exists public.historical_tickets (
  source_ticket_id text primary key, title text not null, description text not null,
  category text, subcategory text, priority text, original_priority text,
  applications jsonb, status text, root_cause text, resolution_steps jsonb,
  submitted_at text, embedding_text text, embedding extensions.vector(768),
  embedding_model text, embedding_dimensions integer
);
create table if not exists public.live_tickets (
  request_id uuid primary key, title text not null, description text not null,
  status text not null check(status in ('processing','clarification_required','awaiting_review','in_progress','failed','resolved')),
  created_at timestamptz not null, updated_at timestamptz not null,
  category text, subcategory text, priority text, classification_confidence double precision,
  issue_summary text, possible_root_cause text, resolution_mode text,
  recommended_resolution jsonb, historical_matches jsonb, citations jsonb,
  mandatory_human_review boolean, analyst_approval_required boolean,
  processing_time_seconds double precision, recommended_at timestamptz,
  analysis_result jsonb, feedback text check(feedback in ('Helpful','Incorrect','Unresolved')),
  actual_resolution text, resolved_at timestamptz
);
alter table public.historical_tickets enable row level security;
alter table public.live_tickets enable row level security;
revoke all on public.historical_tickets, public.live_tickets from anon, authenticated;
grant select, insert, update on public.historical_tickets, public.live_tickets to service_role;
create or replace function public.match_historical_tickets(query_embedding extensions.vector(768), match_count integer default 5)
returns table(source_ticket_id text,title text,description text,category text,subcategory text,
priority text,root_cause text,resolution_steps jsonb,similarity double precision)
language sql stable security invoker set search_path=public,extensions,pg_catalog
as $$
  select h.source_ticket_id,h.title,h.description,h.category,h.subcategory,h.priority,
         h.root_cause,h.resolution_steps,1-(h.embedding <=> query_embedding) as similarity
  from public.historical_tickets h
  where h.embedding is not null and lower(h.status) in ('resolved','closed')
  order by h.embedding <=> query_embedding
  limit greatest(1,least(match_count,5))
$$;
revoke execute on function public.match_historical_tickets(extensions.vector,integer) from public,anon,authenticated;
grant execute on function public.match_historical_tickets(extensions.vector,integer) to service_role;
