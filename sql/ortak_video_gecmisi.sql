-- Supabase > SQL Editor içinde bir kez çalıştırın.
-- Başarılı kayıtlar silinmez; yarım kalan pending kayıtları yönetici inceler.
create table if not exists public.video_registry (
    video_id text primary key check (video_id ~ '^[A-Za-z0-9_-]{11}$'),
    source_url text not null,
    status text not null check (status in ('pending', 'success')),
    claimed_by uuid not null references auth.users(id),
    claimed_at timestamptz not null default now(),
    completed_at timestamptz,
    title text,
    resolution text,
    constraint success_has_date check (status <> 'success' or completed_at is not null)
);

create index if not exists video_registry_completed_idx
    on public.video_registry (completed_at desc) where status = 'success';

alter table public.video_registry enable row level security;
revoke all on public.video_registry from anon, authenticated;
grant select, insert, delete on public.video_registry to authenticated;
grant update (status, title, resolution, completed_at)
    on public.video_registry to authenticated;

drop policy if exists video_registry_team_read on public.video_registry;
create policy video_registry_team_read on public.video_registry
    for select to authenticated using (true);

drop policy if exists video_registry_claim on public.video_registry;
create policy video_registry_claim on public.video_registry
    for insert to authenticated
    with check (claimed_by = (select auth.uid()) and status = 'pending');

drop policy if exists video_registry_finish on public.video_registry;
create policy video_registry_finish on public.video_registry
    for update to authenticated
    using (claimed_by = (select auth.uid()) and status = 'pending')
    with check (claimed_by = (select auth.uid()) and status = 'success'
                and completed_at is not null);

drop policy if exists video_registry_release on public.video_registry;
create policy video_registry_release on public.video_registry
    for delete to authenticated
    using (claimed_by = (select auth.uid()) and status = 'pending');
