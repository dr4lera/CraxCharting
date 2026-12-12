# CraxCharting
Independent CRAX Toys price and collection tracker. Dependency-free static frontend for GitHub Pages, Supabase Auth + private collection storage, and scheduled normalized sales imports. 469 recorded sold-listing/research records are included with evidence URLs, including uncertain matches in a separate review queue. No fabricated prices or demo sales are included.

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
- `condition`: `sealed`, `complete` (opened, with packaging/accessories), `loose`, or `unknown` when packaging has not been established.
- `price`: actual accepted sold price as a positive number, excluding shipping/tax, or `null` when unverified; `currency`: `USD`.
- `shipping`: nonnegative number or `null` if unknown.
- `soldAt`: ISO timestamp; `url`: HTTPS ebay.com/itm/... evidence link.
- `verified`: true means sold status was observed; `exactPrice`: true only for a confirmed amount. Otherwise use false and price null. `priceStatus: hidden_offer` cannot be an exact price. Never substitute an asking price for an accepted offer.

Matching needs review: do not assign a multi-toy lot to one figure, confuse editions, or treat a crossed-out asking price as the accepted offer. The importer validates structure, not the authenticity of a provider's claim. A trusted adapter/review process must verify sales before setting those flags.

Market value = median of same-condition verified USD sales over the trailing 90 days. 1–2 sales = low confidence. Zero eligible sales uses the latest sold-price reference, including an unverified displayed amount if no accepted-offer-hidden flag exists, then a separately labeled user-provided MSRP fallback if available. Reference conditions/dates may differ. MSRP is not a resale estimate or chart point. Older history and unknown prices stay visible in the all-dates Sold history log. Charts show eligible individual sold prices. Collection totals separate resale estimates, MSRP fallback amounts and unpriced pieces; private purchase costs never enter the sales feed. Users can add holdings and enter their own purchase costs directly, without verification or an extra confirmation. These private portfolio inputs never become public sales evidence. Signed figures, uncertain matches, hidden offers and unknown conditions are excluded from standard condition-specific values.

## Catalog coverage
The current Shopify catalog exposes only two products. The OG TRAX sale at $279.99 on July 16, 2026 is historical; it does not generate a current 90-day value. Those products and seven named Volume 2 colorways are sourced from https://crax.store/products.json?limit=250 and the full-set product description, retrieved 2026-12-12. The working index includes three newly reported full-size Blind Box colors (Pink, Green, Black) and research records for unresolved figures, bundles and plush items. It is not a complete verified inventory. Archive names are preliminary discovery entries from public brand posts and marketplace results, not a complete verified list. Archive placeholders are text, not invented product photos. Verify and expand every historical drop/colorway/chase before advertising full coverage. Edit `data/catalog.json` to add stable IDs and source evidence. Do not reuse IDs after imports begin.

## Local preview and checks
Node 22+: `npm test`. Serve this folder with `python3 -m http.server 8000`, then visit http://localhost:8000 . `node --check app.js` checks syntax. Backend integration requires a configured Supabase project and is not tested by the local unit tests.

## Product photos
Seven Volume 2 figure images are cropped from official store renders. Spyda TRAX uses a photo recovered from the archived store product page. Each image has a `photoSource` and `photoType` in the catalog. 32 additional figures use visually reviewed seller listing photographs, labeled with their evidence links; these are not official stock images. Remaining figures are explicitly marked photo pending. These assets remain the property of their respective owners. No AI-generated replacement toys are used.

## Historical capture, 2026-12-12
Signed-in Safari searches for `crax toys` and `crax` yielded 141 distinct sold-result listings. Nine unrelated products were rejected; 132 relevant listings were normalized and merged with prior historical evidence, producing 142 records. This does not establish full coverage: ordinary sold search covers roughly 90 days, query matching can miss listings, and older/removed sales need additional sources. Seller Hub was enabled with user approval and Product Research accessed. Some listing IDs may represent relists or repeated units; a sold listing is not guaranteed to be a settled transaction. Records preserve item/date identity and do not invent individual transactions for multi-quantity listings.

The importer accepts a same-origin paginated normalized HTTPS feed (`next` URL), or a reviewed local JSON feed with `node scripts/refresh.mjs --file path.json`. It validates the entire backfill before saving and retains older records. No automatic eBay data adapter is connected yet.

## Product Research backfill
All 11 pages (515 rows) of the signed-in `crax` query for December 13, 2023 through December 12, 2026 were read through Safari. After further filtering, 445 toy-related rows were saved in `data/research.json`. 118 existing sold-search records gained actual Research prices; 327 additional normalized Research records were added, producing 469 combined records. Multi-unit rows preserve reported average/count and do not invent individual sale dates or prices. Evidence links for older rows open Product Research and require eBay sign-in. Research keywords may miss titles without Crax, and variant matching remains incomplete. This is not all eBay transactions or a complete catalog. Red, Pink, Green, Black, Gold and Inverted now have separate preliminary full-size Blind Box entries. LA DCON discovery entries are explicitly awaiting catalog verification.

## Recurring collection on this device
The active Codex heartbeat `refresh-craxcharting-ebay-sales` checks signed-in Safari Product Research every six hours with overlapping 90-day windows, paginates every results page, and backfills three years on the initial run and monthly. Find it in Scheduled on this device. It requires this Mac/Codex to be running and Safari to remain signed in. This is a scheduled browser workflow, not an always-on hosted eBay API. Blocked or incomplete captures preserve the existing data.

`scripts/import-research-capture.mjs capture.json --dry-run` validates a visible Research capture before import. Replaying the 445-row historical capture adds zero duplicate records. Unrecognized titles enter a review queue, and multi-unit rows stay aggregates. The updater tests changes, commits/pushes to GitHub, and verifies deployment. The hosted GitHub feed workflow remains disabled until a sold-data feed is configured separately.
