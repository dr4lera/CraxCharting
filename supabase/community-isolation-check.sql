-- Run in SQL editor. All fixture data is rolled back; no test accounts are created.
begin;
set local role authenticated;
select set_config('request.jwt.claim.sub','f2b53729-7f9b-4447-beea-4fa6c0feb193',true);
select public.submit_sale_report('{"toy_id":"sns2-silver","marketplace":"Mercari","condition":"sealed","price":695,"sold_at":"2026-12-11","source_url":"https://www.mercari.com/us/item/crax-rollback-test/","signed":true}'::jsonb);
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000001',true);
do $$ begin
 if public.is_sale_reviewer() then raise exception 'Non-reviewer was authorized'; end if;
 if exists(select 1 from public.sale_reports where source_url like '%crax-rollback-test%') then raise exception 'Private report leaked'; end if;
 begin perform public.review_sale_report('00000000-0000-0000-0000-000000000001','approved','');raise exception 'Review allowed';exception when insufficient_privilege then null;end;
 begin update public.sale_reports set status='approved';raise exception 'Direct update allowed';exception when insufficient_privilege then null;end;
end $$;
select set_config('request.jwt.claim.sub','f2b53729-7f9b-4447-beea-4fa6c0feb193',true);
select public.review_sale_report(id,'approved','Rollback test') from public.sale_reports where source_url like '%crax-rollback-test%';
set local role anon;
do $$ begin
 if not exists(select 1 from public.approved_sale_reports() where source_url like '%crax-rollback-test%' and price=695 and signed) then raise exception 'Approved feed missing'; end if;
 begin perform 1 from public.sale_reports;raise exception 'Anonymous private access allowed';exception when insufficient_privilege then null;end;
end $$;
reset role;
select 'PASS: DIE-only review, private reports, approved public feed, direct writes blocked; all test data rolled back' as result;
rollback;
