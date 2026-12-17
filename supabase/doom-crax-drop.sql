-- Allow reports and corrections for both distinct Doom variants.
insert into crax_private.report_catalog(toy_id) values ('doom-crax-regular'),('doom-crax-chase') on conflict do nothing;
