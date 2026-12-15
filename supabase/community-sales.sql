-- Community reports: existing DIE account is the sole reviewer.
-- Independent from private collection tables. No email or display-name authorization.
begin;
create schema if not exists crax_private;
revoke all on schema crax_private from public,anon,authenticated;
create table if not exists crax_private.sale_reviewer(user_id uuid primary key references auth.users(id));
insert into crax_private.sale_reviewer values ('f2b53729-7f9b-4447-beea-4fa6c0feb193') on conflict do nothing;
create table if not exists crax_private.report_catalog(toy_id text primary key);
insert into crax_private.report_catalog values ('doom-crax-regular'),('sit-n-smile-vol2-bundle'),('sit-n-smile-vol-2-single-box'),('sns2-cool-gray'),('sns2-colombia'),('sns2-candy'),('sns2-cane'),('sns2-fett'),('sns2-inverted'),('sns2-silver'),('spidey-crax'),('symbioticrax'),('spooky-crax-face'),('og-trax'),('world-cup-crax'),('spyda-trax'),('spyda-noir'),('vice-city-crax'),('killer-crax'),('killer-crax-chase'),('sns1-parker'),('sns1-domino'),('sns1-vice'),('sns1-dodger'),('sns1-og'),('sns1-stack'),('sns1-void'),('og-crax-first'),('spidey-crax-second'),('supercrax-regular'),('supercrax-chase'),('fantasticrax-regular'),('fantasticrax-chase'),('plumber-crax-regular'),('plumber-crax-chase'),('plumber-trax-regular'),('plumber-trax-chase'),('world-cup-crax-gold'),('og-trax-chase'),('spyda-trax-noir-chase'),('spooky-crax-bloody'),('vice-city-crax-chase'),('lucky-gold-crax'),('vegas-crax-2025'),('vegas-crax-2026'),('vegas-crax-2026-chase'),('blindbox1-inverted'),('blindbox1-gold'),('jumbo-crax-og-1000%'),('blindbox1-pink'),('blindbox1-green'),('blindbox1-black'),('crax-og-plush'),('crax-flower-pillow'),('blindbox1-red'),('dcon-la-blue'),('dcon-la-sunset'),('sns1-sealed-single'),('sns1-sealed-case'),('blindbox1-full-set'),('black-spyda-crax-chase'),('sns1-full-seven-set') on conflict do nothing;
create or replace function public.is_sale_reviewer() returns boolean language sql stable security definer set search_path='' as $$
select exists(select 1 from crax_private.sale_reviewer where user_id=auth.uid()); $$;
revoke all on function public.is_sale_reviewer() from public,anon;
grant execute on function public.is_sale_reviewer() to authenticated;
create table if not exists public.sale_reports(
 id uuid primary key default gen_random_uuid(), user_id uuid not null references auth.users(id),
 toy_id text not null references crax_private.report_catalog(toy_id), marketplace text not null check(marketplace in ('eBay','Mercari','Depop','Whatnot','Poshmark','Grailed','Other')),
 condition text not null check(condition in ('sealed','complete','loose','unknown')),
 price numeric(12,2) not null check(price>0 and price<=1000000), sold_at date not null,
 source_url text not null check(length(source_url)<=2000), signed boolean not null default false,
 notes text not null default '' check(length(notes)<=1000),
 status text not null default 'pending' check(status in ('pending','approved','rejected')),
 review_note text not null default '' check(length(review_note)<=1000),
 created_at timestamptz not null default now(), reviewed_at timestamptz,
 unique(marketplace,source_url)
);
create table if not exists crax_private.sale_review_audit(id bigint generated always as identity primary key,report_id uuid not null references public.sale_reports(id),reviewer_id uuid not null,old_status text not null,new_status text not null,note text not null,created_at timestamptz not null default now());
alter table public.sale_reports enable row level security;
revoke all on public.sale_reports from public,anon,authenticated;
grant select on public.sale_reports to authenticated;
drop policy if exists report_read on public.sale_reports;
create policy report_read on public.sale_reports for select to authenticated using(user_id=auth.uid() or public.is_sale_reviewer());
create or replace function public.submit_sale_report(p_report jsonb) returns uuid language plpgsql security definer set search_path='' as $$
declare v_id uuid; v_url text:=btrim(p_report->>'source_url'); v_market text:=p_report->>'marketplace'; v_host text; v_price numeric; v_date date;
begin
 if auth.uid() is null then raise exception 'Sign in to report a sale'; end if;
 perform pg_advisory_xact_lock(hashtextextended(auth.uid()::text,1));
 if (select count(*) from public.sale_reports where user_id=auth.uid() and created_at>now()-interval '1 day')>=20 then raise exception 'Daily report limit reached (20)'; end if;
 if v_url is null or v_url !~ '^https://[A-Za-z0-9.-]+(/[^[:space:]<>]*)?$' or length(v_url)>2000 then raise exception 'Use an HTTPS listing link without query parameters'; end if;
 v_host:=lower(split_part(substring(v_url from 9),'/',1));
 if v_host !~ '^[a-z0-9][a-z0-9.-]*\.[a-z]{2,}$' or v_host ~ '(^|\.)(localhost|local|internal|test|invalid)$' then raise exception 'Use a public marketplace listing link'; end if;
 if v_market<>'Other' and not (case v_market
 when 'eBay' then v_host in ('ebay.com','www.ebay.com','ebay.co.uk','www.ebay.co.uk','ebay.ca','www.ebay.ca')
 when 'Mercari' then v_host in ('mercari.com','www.mercari.com')
 when 'Depop' then v_host in ('depop.com','www.depop.com')
 when 'Whatnot' then v_host in ('whatnot.com','www.whatnot.com')
 when 'Poshmark' then v_host in ('poshmark.com','www.poshmark.com')
 when 'Grailed' then v_host in ('grailed.com','www.grailed.com') else false end) then raise exception 'Listing domain must match the selected app'; end if;
 v_url:=split_part(split_part(v_url,'?',1),'#',1);
 if v_market='eBay' then
  if v_url !~ '/itm/([^/]+/)?[0-9]{9,15}/?$' then raise exception 'Use an eBay item listing link'; end if;
  v_url:='https://www.ebay.com/itm/'||substring(v_url from '([0-9]{9,15})/?$');
 end if;
 v_price:=(p_report->>'price')::numeric; v_date:=(p_report->>'sold_at')::date;
 if v_price is null or v_price<=0 or v_price>1000000 or v_price<>round(v_price,2) then raise exception 'Enter a positive USD price with at most two decimal places'; end if;
 if v_date is null or v_date>current_date or v_date<'2000-01-01' then raise exception 'Enter a valid past sold date'; end if;
 insert into public.sale_reports(user_id,toy_id,marketplace,condition,price,sold_at,source_url,signed,notes)
 values(auth.uid(),p_report->>'toy_id',v_market,p_report->>'condition',v_price,v_date,v_url,coalesce((p_report->>'signed')::boolean,false),coalesce(p_report->>'notes','')) returning id into v_id;
 return v_id;
end; $$;
revoke all on function public.submit_sale_report(jsonb) from public,anon;
grant execute on function public.submit_sale_report(jsonb) to authenticated;
create or replace function public.review_sale_report(p_id uuid,p_status text,p_note text default '') returns void language plpgsql security definer set search_path='' as $$
declare v_old text;
begin
 if not public.is_sale_reviewer() then raise exception 'Only DIE can review reports' using errcode='42501'; end if;
 if p_status not in ('approved','rejected') or p_status is null or p_note is null or length(p_note)>1000 then raise exception 'Invalid review'; end if;
 select status into v_old from public.sale_reports where id=p_id for update;
 if not found then raise exception 'Report not found'; end if;
 update public.sale_reports set status=p_status,review_note=p_note,reviewed_at=now() where id=p_id;
 insert into crax_private.sale_review_audit(report_id,reviewer_id,old_status,new_status,note) values(p_id,auth.uid(),v_old,p_status,p_note);
end; $$;
revoke all on function public.review_sale_report(uuid,text,text) from public,anon;
grant execute on function public.review_sale_report(uuid,text,text) to authenticated;
create or replace function public.approved_sale_reports() returns table(id uuid,toy_id text,marketplace text,condition text,price numeric,sold_at date,source_url text,signed boolean,status text) language sql stable security definer set search_path='' as $$
 select id,toy_id,marketplace,condition,price,sold_at,source_url,signed,status from public.sale_reports where status='approved' order by sold_at,id; $$;
revoke all on function public.approved_sale_reports() from public;
grant execute on function public.approved_sale_reports() to anon,authenticated;
create index if not exists sale_reports_user_created on public.sale_reports(user_id,created_at);
create index if not exists sale_reports_status on public.sale_reports(status,created_at);
alter table crax_private.sale_reviewer enable row level security;
alter table crax_private.report_catalog enable row level security;
alter table crax_private.sale_review_audit enable row level security;
commit;
