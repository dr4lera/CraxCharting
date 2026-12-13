-- No fixture survives this rollback-only test.
begin;
insert into auth.users(id,email) values('00000000-3333-4000-8000-000000000001','crax-sales-check@example.com');
set local role authenticated;
select set_config('request.jwt.claim.sub','00000000-3333-4000-8000-000000000001',true);
select public.add_box_item((select id from public.collection_boxes limit 1),'og-trax','sealed',3,80,false);
select public.add_box_item((select id from public.collection_boxes limit 1),'og-trax','sealed',2,100,true);
do $$declare b uuid;v jsonb;begin
 select id into b from public.collection_boxes limit 1;
 v:=public.record_personal_sale(b,'og-trax','sealed',false,1,200,20,10,current_date,true,0,'00000000-3333-4000-8000-000000000002');
 if (v->'data'->'sales'->0->>'profit')::numeric<>90 then raise exception 'Profit wrong';end if;
 if (select quantity from public.collection_box_items where signed=false)<>2 then raise exception 'Expected two unsigned copies remaining';end if;
 if (select quantity from public.collection_box_items where signed=true)<>2 then raise exception 'Signed copies changed';end if;
 v:=public.record_personal_sale(b,'og-trax','sealed',false,1,200,20,10,current_date,true,0,'00000000-3333-4000-8000-000000000002');
 if (select quantity from public.collection_box_items where signed=false)<>2 or jsonb_array_length(v->'data'->'sales')<>1 then raise exception 'Retry duplicated sale or removal';end if;
 begin perform public.record_personal_sale(b,'og-trax','sealed',false,3,200,0,0,current_date,true,1,'00000000-3333-4000-8000-000000000003');raise exception 'Overselling allowed';exception when raise_exception then if sqlerrm='Overselling allowed' then raise;end if;end;
 if (select quantity from public.collection_box_items where signed=false)<>2 then raise exception 'Failed sale changed holdings';end if;
 v:=public.record_personal_sale(b,'og-trax','sealed',false,2,400,40,20,current_date,true,1,'00000000-3333-4000-8000-000000000004');
 if exists(select 1 from public.collection_box_items where signed=false) or (select quantity from public.collection_box_items where signed=true)<>2 then raise exception 'Selling remaining copies removed wrong group';end if;
 if (v->'data'->'sales'->1->>'profit')::numeric<>180 then raise exception 'Multiple-copy profit wrong';end if;
 if exists(select 1 from public.sale_reports where user_id=auth.uid()) then raise exception 'Private sale entered public reports';end if;
end;$$;
reset role;
select 'PASS: partial quantity sales, signed-group isolation, full depletion, total profit, idempotent retries, oversell rejection; public prices unchanged' as result;
rollback;
