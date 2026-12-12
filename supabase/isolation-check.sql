-- Disposable fixtures live only inside this transaction; no test account survives.
begin;
insert into auth.users(id,email) values('00000000-1111-4000-8000-000000000001','crax-isolation-a@example.com'),('00000000-1111-4000-8000-000000000002','crax-isolation-b@example.com');
set local role authenticated;
select set_config('request.jwt.claim.sub','00000000-1111-4000-8000-000000000001',true);
select public.add_box_item((select id from public.collection_boxes limit 1),'og-trax','sealed',2,150);
do $$begin if (select count(*) from public.collection_boxes)<>1 or (select count(*) from public.collection_box_items)<>1 then raise exception 'Account A own data failed';end if;begin insert into public.collection_boxes(user_id,name) values('00000000-1111-4000-8000-000000000002','Forbidden');raise exception 'Cross-account insert was allowed';exception when insufficient_privilege then null;end;end;$$;
select set_config('request.jwt.claim.sub','00000000-1111-4000-8000-000000000002',true);
do $$begin if (select count(*) from public.collection_boxes)<>1 or (select count(*) from public.collection_box_items)<>0 then raise exception 'Account B could read account A';end if;end;$$;
select public.add_box_item((select id from public.collection_boxes limit 1),'og-trax','sealed',1,900);
do $$begin if (select sum(cost*quantity) from public.collection_box_items)<>900 then raise exception 'Private costs crossed accounts';end if;end;$$;
select 'Private boxes, items and paid costs are isolated between accounts' as result;
rollback;
