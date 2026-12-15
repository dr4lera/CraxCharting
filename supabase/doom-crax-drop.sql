-- Add the announced regular figure to community reports and correction requests.
insert into crax_private.report_catalog(toy_id) values ('doom-crax-regular') on conflict do nothing;
