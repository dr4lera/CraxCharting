# CraxCharting
Independent CRAX Toys price and collection tracker. Dependency-free static frontend for GitHub Pages, Supabase Auth + private collection storage, and scheduled normalized sales imports. One manually reviewed historical eBay sale is included with its evidence URL. No fabricated prices or demo sales are included.

## Publish
1. Repository Settings → Pages → Source: **GitHub Actions**.
2. Run the **Deploy GitHub Pages** workflow. Expected address: https://dr4lera.github.io/CraxCharting/ (only live after successful deployment).

## Accounts and saved collections
1. Create a free Supabase project at https://supabase.com/dashboard.
2. Run `supabase/schema.sql` in SQL Editor. It enables row-level security: users can read/write only their own profile and collection.
3. Authentication → URL Configuration: set Site URL to your Pages URL, add that URL to redirect allowlist. Enable email/password sign-in; configure email delivery for production use.
4. Put the project HTTPS URL and **anon public key** in `config.js`. Never use a service-role key. Commit and redeploy.
5. Create an account, confirm the email if required, then sign in. Sign in from a second device to check collection sync. Verify with two separate test accounts that neither sees the other's items.

Until configured, collections are stored on the current device only. A cloud account has a separate collection; signing in does not silently upload a guest collection. Export guest holdings before switching. Browser session tokens are stored locally; use trusted devices and sign out after use.

## Market data: required connection
The official eBay Marketplace Insights API is limited release: https://developer.ebay.com/develop/get-started/get-started-on-a-buying-application . This project does not pretend to have access. Obtain an approved sold-data source or licensed provider and normalize its output to the schema below. Confirm its permitted retention/display use. Provider integration is not included until a source is selected.

Set GitHub Actions repository secret `SOLD_FEED_URL` to the HTTPS endpoint returning `{ "sales": [...] }`. URLs containing credentials belong in that secret, never in browser code. Feed redirects are rejected. Set repository Actions variable `SALES_SYNC_ENABLED` to `true`, then run **Refresh verified sales**. The schedule stays disabled until you opt in after configuring a working feed. The job runs every six hours, preserves previous history, deduplicates by stable sale ID, validates records, and redeploys Pages. GitHub schedules are best effort; prices are not real-time or guaranteed constantly available. Missing credentials fail the job without overwriting data.

Each sale must contain:
- `id`: stable unique transaction ID, e.g. `ebay:<item-id>:<transaction-id>` (one item can sell repeatedly).
- `toyId`: exact ID from `data/catalog.json`; separate editions, chases and bundles.
- `condition`: `sealed`, `complete` (opened, with packaging/accessories), or `loose`.
- `price`: actual accepted sold price as a positive number, excluding shipping/tax; `currency`: `USD`.
- `shipping`: nonnegative number or `null` if unknown.
- `soldAt`: ISO timestamp; `url`: HTTPS ebay.com/itm/... evidence link.
- `verified`: true; `exactPrice`: true. Never send asking prices or unknown best-offer amounts.

Matching needs review: do not assign a multi-toy lot to one figure, confuse editions, or treat a crossed-out asking price as the accepted offer. The importer validates structure, not the authenticity of a provider's claim. A trusted adapter/review process must verify sales before setting those flags.

Market value = median of same-condition verified USD sales over the trailing 90 days. 1–2 sales = low confidence. Zero sales = unpriced. Older history stays visible under All time. Charts show individual sold prices. Collection totals exclude unpriced pieces and label their count; purchase costs are separate. Store retail prices never stand in for resale values.

## Catalog coverage
The current Shopify catalog exposes only two products. The OG TRAX sale at $279.99 on July 16, 2026 is historical; it does not generate a current 90-day value. Those products and seven named Volume 2 colorways are sourced from https://crax.store/products.json?limit=250 and the full-set product description, retrieved 2026-12-12. The working index has 50 individual figure records plus two current store products, not a complete verified inventory. Archive names are preliminary discovery entries from public brand posts and marketplace results, not a complete verified list. Archive placeholders are text, not invented product photos. Verify and expand every historical drop/colorway/chase before advertising full coverage. Edit `data/catalog.json` to add stable IDs and source evidence. Do not reuse IDs after imports begin.

## Local preview and checks
Node 22+: `npm test`. Serve this folder with `python3 -m http.server 8000`, then visit http://localhost:8000 . `node --check app.js` checks syntax. Backend integration requires a configured Supabase project and is not tested by the local unit tests.

## Product photos
Seven Volume 2 figure images are cropped from official store renders. Spyda TRAX uses a photo recovered from the archived store product page. Each image has a `photoSource` and `photoType` in the catalog. Other figures are explicitly marked photo pending. These assets remain the property of their respective owners. No AI-generated replacement toys are used.
