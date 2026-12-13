-- Every fixture and publication is rolled back. No permanent test users or sales.
begin;
insert into auth.users(id,email) values('00000000-2222-4000-8000-000000000001','crax-tools-a@example.com'),('00000000-2222-4000-8000-000000000002','crax-tools-b@example.com');
set local role authenticated;
select set_config('request.jwt.claim.sub','00000000-2222-4000-8000-000000000001',true);
select public.add_box_item((select id from public.collection_boxes limit 1),'og-trax','sealed',2,80,false);
select public.save_collector_state('{"version":1,"notes":"secret note","sales":[],"wishlist":[{"toyId":"sns2-silver","target":1}],"details":{}}',0);
do $$declare v_id uuid;v_payload jsonb;begin
 v_id:=public.publish_collector_locker('Rollback collector',array[(select id from public.collection_boxes limit 1)],false,false,false,true);
 v_payload:=public.get_public_locker(v_id);
 if v_payload::text like '%secret note%' or v_payload::text like '%cost%' and v_payload->'profile'->'items'->0 ? 'cost' or v_payload->'profile'->'wishlist'->0 ? 'target' then raise exception 'Private fields leaked';end if;
 if jsonb_array_length(v_payload->'profile'->'items')<>1 then raise exception 'Public selected boxes failed';end if;
 begin perform public.save_collector_state('{}',0);raise exception 'Stale save allowed';exception when raise_exception then if sqlerrm='Stale save allowed' then raise;end if;end;
 perform public.unpublish_collector_locker();if public.get_public_locker(v_id) is not null then raise exception 'Unpublished locker still public';end if;
end;$$;
select public.submit_catalog_correction('og-trax','Photo','Rollback photo correction test','');
select set_config('request.jwt.claim.sub','00000000-2222-4000-8000-000000000002',true);
do $$begin
 if exists(select 1 from public.collector_state) or exists(select 1 from public.catalog_corrections) then raise exception 'Cross-account private data leak';end if;
 if public.is_sale_reviewer() then raise exception 'Non-admin reviewer allowed';end if;
 begin perform public.review_catalog_correction('00000000-2222-4000-8000-000000000003','reviewed','');raise exception 'Unauthorized correction review allowed';exception when raise_exception then if sqlerrm='Unauthorized correction review allowed' then raise;end if;end;
end;$$;
set local role anon;
do $$begin
 begin perform 1 from public.collector_state;raise exception 'Anonymous private state access allowed';exception when insufficient_privilege then null;end;
 begin perform public.save_collector_state('{}',0);raise exception 'Anonymous private write allowed';exception when insufficient_privilege then null;end;
end;$$;
reset role;
select 'PASS: account isolation, explicit public fields, revocation, stale-save protection, private correction review' as result;
rollback;
