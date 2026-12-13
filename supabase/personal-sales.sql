-- Private quantity-aware ledger. Repeated request IDs return the saved result.
begin;
create or replace function public.record_personal_sale(p_box uuid,p_toy text,p_condition text,p_signed boolean,p_quantity integer,p_price numeric,p_fees numeric,p_shipping numeric,p_date date,p_remove boolean,p_revision bigint,p_id uuid) returns jsonb language plpgsql security definer set search_path='' as $$
declare h public.collection_box_items%rowtype;v_data jsonb;v_revision bigint;v_sale jsonb;v_box_name text;
begin
 if auth.uid() is null then raise exception 'Sign in first';end if;
 perform pg_advisory_xact_lock(hashtextextended(auth.uid()::text,7));
 select data,revision into v_data,v_revision from public.collector_state where user_id=auth.uid() for update;
 if p_id is not null and exists(select 1 from jsonb_array_elements(coalesce(v_data->'sales','[]'::jsonb)) s where s->>'id'=p_id::text) then return jsonb_build_object('data',v_data,'revision',v_revision);end if;
 if p_revision is null or coalesce(v_revision,0)<>p_revision then raise exception 'Your collection tools changed. Reload before saving.';end if;
 if p_id is null or p_signed is null or p_remove is null or p_quantity is null or p_quantity not between 1 and 999 or p_price is null or p_price not between 0 and 1000000 or p_price<>round(p_price,2) or p_fees is null or p_fees not between 0 and 1000000 or p_fees<>round(p_fees,2) or p_shipping is null or p_shipping not between 0 and 1000000 or p_shipping<>round(p_shipping,2) or p_date is null or p_date>current_date or p_date<'2000-01-01' then raise exception 'Invalid sale amounts, quantity or date';end if;
 select * into h from public.collection_box_items where user_id=auth.uid() and box_id=p_box and toy_id=p_toy and condition=p_condition and signed=p_signed for update;
 if not found or h.quantity<p_quantity then raise exception 'Not enough pieces in this holding';end if;
 select name into v_box_name from public.collection_boxes where id=p_box and user_id=auth.uid();
 v_sale:=jsonb_build_object('id',p_id,'boxId',p_box,'boxName',v_box_name,'toyId',p_toy,'quantity',p_quantity,'price',p_price,'fees',p_fees,'shipping',p_shipping,'cost',h.cost,'at',p_date,'condition',p_condition,'signed',p_signed,'removed',p_remove,'net',p_price-p_fees-p_shipping,'profit',p_price-p_fees-p_shipping-h.cost*p_quantity);
 v_data:=jsonb_set(coalesce(v_data,'{}'::jsonb),'{sales}',coalesce(v_data->'sales','[]'::jsonb)||jsonb_build_array(v_sale));
 insert into public.collector_state(user_id,data,revision) values(auth.uid(),v_data,1) on conflict(user_id) do update set data=excluded.data,revision=collector_state.revision+1,updated_at=now() returning revision into v_revision;
 if p_remove then
 if h.quantity=p_quantity then delete from public.collection_box_items where user_id=auth.uid() and box_id=p_box and toy_id=p_toy and condition=p_condition and signed=p_signed;
 else update public.collection_box_items set quantity=quantity-p_quantity where user_id=auth.uid() and box_id=p_box and toy_id=p_toy and condition=p_condition and signed=p_signed;end if;
 end if;
 return jsonb_build_object('data',v_data,'revision',v_revision);
end;$$;
revoke all on function public.record_personal_sale(uuid,text,text,boolean,integer,numeric,numeric,numeric,date,boolean,bigint,uuid) from public,anon;
grant execute on function public.record_personal_sale(uuid,text,text,boolean,integer,numeric,numeric,numeric,date,boolean,bigint,uuid) to authenticated;
notify pgrst,'reload schema';
commit;
