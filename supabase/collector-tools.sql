-- Private collector tools and explicit, revocable public snapshots.
begin;
create table if not exists public.collector_state(user_id uuid primary key references auth.users(id) on delete cascade,data jsonb not null default '{}'::jsonb check(jsonb_typeof(data)='object' and octet_length(data::text)<=6000000),revision bigint not null default 1,updated_at timestamptz not null default now());
alter table public.collector_state enable row level security;
revoke all on public.collector_state from public,anon,authenticated;
grant select on public.collector_state to authenticated;
drop policy if exists collector_state_own_read on public.collector_state;
create policy collector_state_own_read on public.collector_state for select to authenticated using(user_id=auth.uid());
create or replace function public.save_collector_state(p_data jsonb,p_revision bigint) returns bigint language plpgsql security definer set search_path='' as $$
declare v_revision bigint;
begin
 if auth.uid() is null then raise exception 'Sign in first';end if;
 if p_data is null or jsonb_typeof(p_data)<>'object' or octet_length(p_data::text)>6000000 then raise exception 'Collector data exceeds the 6 MB limit';end if;
 perform pg_advisory_xact_lock(hashtextextended(auth.uid()::text,7));
 select revision into v_revision from public.collector_state where user_id=auth.uid();
 if p_revision is null or coalesce(v_revision,0)<>p_revision then raise exception 'Your collection tools changed on another device. Reload before saving.';end if;
 insert into public.collector_state(user_id,data,revision) values(auth.uid(),p_data,1) on conflict(user_id) do update set data=excluded.data,revision=collector_state.revision+1,updated_at=now() returning revision into v_revision;
 return v_revision;
end;$$;
revoke all on function public.save_collector_state(jsonb,bigint) from public,anon;
grant execute on function public.save_collector_state(jsonb,bigint) to authenticated;
create table if not exists crax_private.public_lockers(id uuid primary key default gen_random_uuid(),user_id uuid not null unique references auth.users(id) on delete cascade,payload jsonb not null,updated_at timestamptz not null default now());
alter table crax_private.public_lockers enable row level security;
create or replace function public.publish_collector_locker(p_name text,p_boxes uuid[],p_show_value boolean default false,p_show_costs boolean default false,p_show_photos boolean default false,p_show_wishlist boolean default false) returns uuid language plpgsql security definer set search_path='' as $$
declare v_id uuid;v_items jsonb;v_data jsonb;
begin
 if auth.uid() is null then raise exception 'Sign in first';end if;
 if p_name is null or p_boxes is null or length(trim(p_name)) not between 1 and 60 or cardinality(p_boxes) not between 1 and 100 then raise exception 'Choose a name and at least one box';end if;
 if exists(select 1 from unnest(p_boxes) b where not exists(select 1 from public.collection_boxes c where c.id=b and c.user_id=auth.uid())) then raise exception 'Choose only your own boxes';end if;
 select data into v_data from public.collector_state where user_id=auth.uid();
 select coalesce(jsonb_agg(jsonb_build_object('toyId',h.toy_id,'condition',h.condition,'quantity',h.quantity,'signed',h.signed,'box',b.name,'openToTrade',coalesce(v_data->'details'->(h.box_id::text||'|'||h.toy_id||'|'||h.condition||'|'||h.signed::text)->'openToTrade','false'::jsonb)) || case when p_show_costs then jsonb_build_object('cost',h.cost) else '{}'::jsonb end || case when p_show_photos and coalesce(v_data->'details'->(h.box_id::text||'|'||h.toy_id||'|'||h.condition||'|'||h.signed::text)->>'photo','') ~ '^data:image/(png|jpeg|webp);base64,[A-Za-z0-9+/=]+$' then jsonb_build_object('photo',v_data->'details'->(h.box_id::text||'|'||h.toy_id||'|'||h.condition||'|'||h.signed::text)->>'photo') else '{}'::jsonb end),'[]'::jsonb) into v_items from public.collection_box_items h join public.collection_boxes b on b.id=h.box_id and b.user_id=h.user_id where h.user_id=auth.uid() and h.box_id=any(p_boxes);
 insert into crax_private.public_lockers(user_id,payload) values(auth.uid(),jsonb_build_object('name',trim(p_name),'showValue',p_show_value,'showCosts',p_show_costs,'items',v_items,'wishlist',case when p_show_wishlist then (select coalesce(jsonb_agg(jsonb_build_object('toyId',w->>'toyId')),'[]'::jsonb) from jsonb_array_elements(coalesce(v_data->'wishlist','[]'::jsonb)) w) else '[]'::jsonb end)) on conflict(user_id) do update set payload=excluded.payload,updated_at=now() returning id into v_id;
 return v_id;
end;$$;
create or replace function public.unpublish_collector_locker() returns void language sql security definer set search_path='' as $$delete from crax_private.public_lockers where user_id=auth.uid();$$;
create or replace function public.get_public_locker(p_id uuid) returns jsonb language sql stable security definer set search_path='' as $$select jsonb_build_object('id',id,'updatedAt',updated_at,'profile',payload) from crax_private.public_lockers where id=p_id;$$;
revoke all on function public.publish_collector_locker(text,uuid[],boolean,boolean,boolean,boolean),public.unpublish_collector_locker(),public.get_public_locker(uuid) from public,anon,authenticated;
grant execute on function public.publish_collector_locker(text,uuid[],boolean,boolean,boolean,boolean),public.unpublish_collector_locker() to authenticated;
grant execute on function public.get_public_locker(uuid) to anon,authenticated;
create table if not exists public.catalog_corrections(id uuid primary key default gen_random_uuid(),user_id uuid not null references auth.users(id),toy_id text not null references crax_private.report_catalog(toy_id),category text not null check(category in ('Photo','Variant','Sale match','Release details','Other')),note text not null check(length(trim(note)) between 10 and 2000),source_url text not null default '' check(length(source_url)<=2000 and (source_url='' or source_url ~ '^https://[^[:space:]<>]+$')),status text not null default 'pending' check(status in ('pending','reviewed','dismissed')),review_note text not null default '' check(length(review_note)<=1000),created_at timestamptz not null default now());
alter table public.catalog_corrections enable row level security;
revoke all on public.catalog_corrections from public,anon,authenticated;
grant select on public.catalog_corrections to authenticated;
drop policy if exists correction_read on public.catalog_corrections;
create policy correction_read on public.catalog_corrections for select to authenticated using(user_id=auth.uid() or public.is_sale_reviewer());
create or replace function public.submit_catalog_correction(p_toy text,p_category text,p_note text,p_url text default '') returns uuid language plpgsql security definer set search_path='' as $$
declare v_id uuid;begin
 if auth.uid() is null then raise exception 'Sign in first';end if;
 perform pg_advisory_xact_lock(hashtextextended(auth.uid()::text,8));
 if (select count(*) from public.catalog_corrections where user_id=auth.uid() and created_at>now()-interval '1 day')>=20 then raise exception 'Daily correction limit reached';end if;
 insert into public.catalog_corrections(user_id,toy_id,category,note,source_url) values(auth.uid(),p_toy,p_category,trim(p_note),trim(p_url)) returning id into v_id;return v_id;
end;$$;
create or replace function public.review_catalog_correction(p_id uuid,p_status text,p_note text default '') returns void language plpgsql security definer set search_path='' as $$begin
 if not public.is_sale_reviewer() then raise exception 'Reviewer access required';end if;
 if p_status not in ('reviewed','dismissed') then raise exception 'Choose a valid review status';end if;
 update public.catalog_corrections set status=p_status,review_note=p_note where id=p_id;
end;$$;
revoke all on function public.submit_catalog_correction(text,text,text,text),public.review_catalog_correction(uuid,text,text) from public,anon,authenticated;
grant execute on function public.submit_catalog_correction(text,text,text,text),public.review_catalog_correction(uuid,text,text) to authenticated;
notify pgrst,'reload schema';
commit;
