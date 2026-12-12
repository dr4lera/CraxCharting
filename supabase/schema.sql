-- Run in Supabase SQL Editor. Uses Supabase Auth; never expose service-role credentials.
create table if not exists public.profiles (
 id uuid primary key references auth.users(id) on delete cascade,
 display_name text not null default '' check (length(display_name)<=60),
 created_at timestamptz not null default now()
);
create table if not exists public.collection_items (
 user_id uuid not null references auth.users(id) on delete cascade,
 toy_id text not null check (length(toy_id) between 1 and 160),
 condition text not null check (condition in ('sealed','complete','loose')),
 quantity integer not null check (quantity between 1 and 999),
 cost numeric(12,2) not null default 0 check (cost between 0 and 1000000),
 primary key(user_id,toy_id,condition)
);
alter table public.profiles enable row level security;
alter table public.collection_items enable row level security;
drop policy if exists "Own profile" on public.profiles;
create policy "Own profile" on public.profiles for all to authenticated using ((select auth.uid())=id) with check ((select auth.uid())=id);
drop policy if exists "Own collection" on public.collection_items;
create policy "Own collection" on public.collection_items for all to authenticated using ((select auth.uid())=user_id) with check ((select auth.uid())=user_id);
revoke all on public.profiles,public.collection_items from anon;
grant select,insert,update,delete on public.profiles,public.collection_items to authenticated;
create or replace function public.handle_new_collector() returns trigger language plpgsql security definer set search_path='' as $$
begin
 insert into public.profiles(id,display_name) values(new.id,left(coalesce(new.raw_user_meta_data->>'display_name',''),60));
 return new;
end;
$$;
revoke execute on function public.handle_new_collector() from public,anon,authenticated;
drop trigger if exists on_collector_signup on auth.users;
create trigger on_collector_signup after insert on auth.users for each row execute procedure public.handle_new_collector();

-- Atomic increment avoids lost updates when a collection is open on two devices.
create or replace function public.add_collection_item(p_toy_id text,p_condition text,p_quantity integer,p_cost numeric)
returns void language plpgsql security invoker set search_path='' as $$
begin
 if auth.uid() is null then raise exception 'Sign in first'; end if;
 if p_quantity is null or p_quantity<1 or p_quantity>999 or p_cost is null or p_cost<0 or p_cost>1000000 then raise exception 'Invalid quantity or cost'; end if;
 insert into public.collection_items as ci(user_id,toy_id,condition,quantity,cost)
 values(auth.uid(),p_toy_id,p_condition,p_quantity,p_cost)
 on conflict(user_id,toy_id,condition) do update
 set cost=(ci.cost*ci.quantity+excluded.cost*excluded.quantity)/(ci.quantity+excluded.quantity),
 quantity=ci.quantity+excluded.quantity;
end;
$$;
revoke execute on function public.add_collection_item(text,text,integer,numeric) from public,anon;
grant execute on function public.add_collection_item(text,text,integer,numeric) to authenticated;
