begin;
alter table public.collection_box_items add column if not exists signed boolean not null default false;
alter table public.collection_box_items drop constraint collection_box_items_pkey;
alter table public.collection_box_items add primary key(box_id,toy_id,condition,signed);
drop function if exists public.add_box_item(uuid,text,text,integer,numeric);
create or replace function public.add_box_item(p_box_id uuid,p_toy_id text,p_condition text,p_quantity integer,p_cost numeric,p_signed boolean default false) returns void language plpgsql security invoker set search_path='' as $$begin if auth.uid() is null then raise exception 'Sign in first';end if;if p_quantity is null or p_quantity<1 or p_quantity>999 or p_cost is null or p_cost<0 or p_cost>1000000 then raise exception 'Invalid quantity or cost';end if;insert into public.collection_box_items as ci(box_id,user_id,toy_id,condition,quantity,cost,signed) values(p_box_id,auth.uid(),p_toy_id,p_condition,p_quantity,p_cost,p_signed) on conflict(box_id,toy_id,condition,signed) do update set cost=(ci.cost*ci.quantity+excluded.cost*excluded.quantity)/(ci.quantity+excluded.quantity),quantity=ci.quantity+excluded.quantity;end;$$;
revoke execute on function public.add_box_item(uuid,text,text,integer,numeric,boolean) from public,anon;
grant execute on function public.add_box_item(uuid,text,text,integer,numeric,boolean) to authenticated;
commit;
