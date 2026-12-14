# CraxCharting
Independent CRAX Toys price and collection tracker. Dependency-free static frontend for GitHub Pages, Supabase Auth + private collection storage, and scheduled normalized sales imports. 503 recorded sold-listing/research records are included with evidence URLs, including uncertain matches in a separate review queue. No fabricated prices or demo sales are included.

## Publish
1. Repository Settings → Pages → Source: **GitHub Actions**.
2. Run the **Deploy GitHub Pages** workflow. Expected address: https://dr4lera.github.io/CraxCharting/ (only live after successful deployment).

## Accounts and private lockers
The production Supabase project is connected with a public publishable key in `config.js`. Users sign up instantly with email/password, without verification emails, as requested. Custom SMTP is not configured and password-recovery emails are not offered.

Each account owns named collection boxes and their holdings. Database row-level security restricts profiles, boxes and items to `auth.uid()`. A composite foreign key prevents attaching another user's box. Public market files and private collection tables are separate; user-entered purchase costs never become market sales.

Users can create and rename boxes, delete empty boxes, add figures, edit quantities/costs, remove holdings, search/sort their locker, and export a JSON backup. Guest backups can be imported into new device-local boxes. Device-local collections remain separate from cloud accounts; signing in never silently uploads guest data.

`supabase/schema.sql` recreates the deployed schema. `supabase/isolation-check.sql` creates two disposable fixtures in a transaction, exercises private reads/writes and rolls back everything. It passed in the live SQL Editor. Anonymous REST requests to all three private tables were rejected (401); the live Auth settings report email signup enabled and auto-confirm enabled. A separate full signup smoke test was not run: automatic approval review rejected leaving persistent QA users. No QA auth accounts were created.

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

Market value = median of same-condition verified USD sales over the trailing 90 days. 1–2 sales = low confidence. Zero eligible sales uses the latest sold-price reference, including an unverified displayed amount if no accepted-offer-hidden flag exists, then a separately labeled user-provided MSRP fallback if available. Reference conditions/dates may differ. MSRP is not a resale estimate or chart point. Older history and unknown prices stay visible in the all-dates Sold history log. Charts show eligible individual sold prices. Collection totals separate resale estimates, MSRP fallback amounts and unpriced pieces; private purchase costs never enter the sales feed. Users can add holdings and enter their own purchase costs directly, without verification or an extra confirmation. These private portfolio inputs never become public sales evidence. Uncertain matches, hidden offers and unknown conditions are excluded from standard condition-specific values. Signed and unsigned sales are treated equally, with no signature premium.

## Catalog coverage
The index includes 53 canonical individual figures, with separate regular/chase and edition IDs. Sit n Smile V1 has Parker, Domino, Vice, Dodger, OG, Stack and Void, checked against the manufacturer box checklist. Full-size Blind Box V1 has Red, Pink, Green, Black, Gold and Inverted; these remain distinct from the sitting minis. Other historical identities retain review labels where evidence is incomplete. Hidden aliases preserve old collection IDs without duplicate public cards. This is a researched working catalog, not a certified complete manufacturer release list.

## Local preview and checks
Node 22+: `npm test`. Serve this folder with `python3 -m http.server 8000`, then visit http://localhost:8000 . `node --check app.js` checks syntax. Backend integration requires a configured Supabase project and is not tested by the local unit tests.

## Product photos
All 53 canonical individual figures have source photographs or original packaging artwork with evidence links. Catalog and detail pages use these source images directly; lockers use the existing display cutouts when available. The locker reuses 51 prepared transparent display cutouts after visual comparison with the source photos. Killa Chase and Fantasticrax Regular retain their source photographs because their prepared artwork was unsuitable. No new figure art was generated for this restoration. Seller images are not represented as official stock photos. Assets remain the property of their respective owners.

## Historical capture, 2026-12-12
Signed-in Safari searches for `crax toys` and `crax` yielded 141 distinct sold-result listings. Nine unrelated products were rejected; 132 relevant listings were normalized and merged with prior historical evidence, producing 142 records. This does not establish full coverage: ordinary sold search covers roughly 90 days, query matching can miss listings, and older/removed sales need additional sources. Seller Hub was enabled with user approval and Product Research accessed. Some listing IDs may represent relists or repeated units; a sold listing is not guaranteed to be a settled transaction. Records preserve item/date identity and do not invent individual transactions for multi-quantity listings.

The importer accepts a same-origin paginated normalized HTTPS feed (`next` URL), or a reviewed local JSON feed with `node scripts/refresh.mjs --file path.json`. It validates the entire backfill before saving and retains older records. No automatic eBay data adapter is connected yet.

## Product Research backfill
All 11 pages (515 rows) of the signed-in `crax` query for December 13, 2023 through December 12, 2026 were read through Safari. After further filtering, 445 toy-related rows were saved in `data/research.json`. 118 existing sold-search records gained actual Research prices; 327 additional normalized Research records were added, producing 469 combined records. Multi-unit rows preserve reported average/count and do not invent individual sale dates or prices. Evidence links for older rows open Product Research and require eBay sign-in. Research keywords may miss titles without Crax, and variant matching remains incomplete. This is not all eBay transactions or a complete catalog. Red, Pink, Green, Black, Gold and Inverted now have separate preliminary full-size Blind Box entries. LA DCON discovery entries are explicitly awaiting catalog verification.

## Recurring collection on this device
The active Codex heartbeat `refresh-craxcharting-ebay-sales` checks signed-in Safari Product Research every six hours with overlapping 90-day windows, paginates every results page, and backfills three years on the initial run and monthly. Find it in Scheduled on this device. It requires this Mac/Codex to be running and Safari to remain signed in. This is a scheduled browser workflow, not an always-on hosted eBay API. Blocked or incomplete captures preserve the existing data.

`scripts/import-research-capture.mjs capture.json --dry-run` validates a visible Research capture before import. Replaying the 445-row historical capture adds zero duplicate records. Unrecognized titles enter a review queue, and multi-unit rows stay aggregates. The updater tests changes, commits/pushes to GitHub, and verifies deployment. The hosted GitHub feed workflow remains disabled until a sold-data feed is configured separately.

## Locker presentation and active shopping
The locker uses portrait figure cards with owned quantity, condition, named box, value basis, cost and gain/loss. Locker artwork uses existing transparent display cutouts where reviewed, with source-photo fallbacks. Original source photographs remain on figure detail pages. Missing or disputed images are not replaced with invented release photos. Legacy duplicate release names remain as hidden aliases so existing collection IDs continue to work.

`data/listings.json` contains the complete latest captured ordinary active-search scan after filtering and deduplication. Each figure shows up to three matched Buy It Now offers, sorted by item plus known shipping total; unknown shipping sorts last. With no matches it shows **Unavailable in latest scan**, not a claim that none exist anywhere. Asking prices never enter public sold-price medians. `scripts/import-active.py` imports UI-saved SSR pages only after every page is captured; eBay client-side pagination requires reloading before saving each page's source. Reviewed item-specific corrections are stored in `data/listing-overrides.json`.

The unobtrusive footer support link points to the user-provided https://pay.rockstvr.net .

## Published app and signature tracking
Both Pages workflows use `npm run build`, which follows browser imports so collection and listing modules are included. The build test verifies imported modules and all catalog photo files in the actual publish artifact. The monochrome interface uses Lilita One headings and a CRAX-inspired outline drawn as SVG; source figure photographs remain unchanged and are shared across catalog, detail and locker cards.

Each account has a private Portfolio tab (`#portfolio`) alongside its collection locker (`#locker`), with costs, gain/loss, value by box and separate sales/reference/MSRP totals. Signature status is a private holding attribute; signed and unsigned copies have separate quantities and costs. It can be set on add or edit. No signature premium is estimated, and signed market records are treated the same as unsigned sales with no premium, per the owner’s final pricing policy. `supabase/signed-holdings-migration.sql` was applied successfully to production without deleting holdings.

## Expanded history audit, December 12, 2026
The 515-row, 11-page broad query was checked again with no condition filter. Additional complete three-year queries for craxtoys, supercrax, fantasticrax, spideycrax, symbioticrax and spookycrax produced 95 rows before cross-query deduplication. Thirty-four distinct new records were imported, for 503 total. Unrelated vintage products, food, apparel, sports cards and tools were excluded.

All 75 previously flagged sales were reviewed: 19 matches were resolved using source photos, explicit variant names or release chronology. The 56 retained exclusions include bundles, presales, duplicate candidates and unresolved editions. Reasons are recorded in data/sale-reviews.json; they are not silently promoted into prices. LA Sunset /50 uses the $525 July 11 sold reference (title plus release chronology); Silver uses the $695 November 23 record. Charts open to all available history, and catalog cards show all-history sparklines. A figure without a recorded exact price gets no invented chart points.

Only red Spidey CRAX has first and second editions, per the owner’s clarification. All other individual figures are single-edition releases; volume, colorway, size and chase remain distinct identities.

## Locker save flow fix
The add form preserves signature, quantity, cost and box while changing condition or chart range. Successful saves open the selected locker box and clear the locker search so the new card is visible. Signed holdings display an explicit badge on the card image. Cloud sync failures now appear in the locker with a retry action instead of staying hidden in the market notice. Manual browser regression: set signed, qty 2, cost 40; change sealed to complete; save; verify card and badge; reload; edit quantity; verify signed state persists; remove disposable local test holding. Public pricing rules are unchanged.

Bloody Spooky Chase now uses the actual mask-holding figure photo, matching the owner’s reference; SymbiotiCRAX uses the actual resin figure photo. Their inaccurate prepared cutouts were removed.

The corrected Bloody Spooky Chase and SymbiotiCRAX images now have transparent backgrounds. Their poses and accessories are retained, including the bloody mask, and the SymbiotiCRAX card serial is blurred. These are used for catalog images and locker cards.

### Community sale reports

Apply `supabase/community-sales.sql` after the base schema. It binds review privileges to DIE's existing account UUID, not mutable profile names or unverified emails. Private report rows are visible only to their submitter and DIE. Only the submit RPC may create pending reports, and only the reviewer RPC may approve or reject them. Review decisions have a private audit trail. No collection permissions are broadened.

The Community sales tab accepts completed listing links from eBay, Mercari, Depop, Whatnot, Poshmark, Grailed and other HTTPS marketplaces. Reports require an exact catalog variant, USD price, sold date and condition. No screenshot upload is currently provided. Pending/rejected reports and private collection costs never affect values. Approved reports are loaded from Supabase on page load or Refresh reports, labeled by app and DIE review, and merged into charts/values. Existing eBay item links are deduplicated. Rejecting an approved report removes it from the next feed refresh. This community feed is separate from the static eBay importer, so scheduled eBay updates cannot overwrite it.

Mercari/Depop automated market-wide sales feeds are not connected. Depop's official Selling API requires partner access and exposes authorized shop operations; it is not an unrestricted market-wide sold-price feed. Community reports support these apps now. eBay collection continues through the existing scheduled workflow.

Validation: `node --test tests/*.test.js`; `supabase/community-isolation-check.sql` was run successfully against the live project on 2026-12-12, with every fixture rolled back. It checks non-reviewer isolation, blocked direct writes, DIE approval and anonymous approved-feed access. No persistent QA accounts were created.

### Collection ranks

Ranks are computed from each collector's own complete locker, across boxes, without changing market values or requiring ownership verification. The six ranks are Newbie (stone), Crax Owner (bronze, 1 figure), Crax Head (silver, 4 figures or 1 rare), Crax Collector (gold, 8 figures or 2 rare), Rare Crax (platinum, every indexed /50 and /150 figure plus Sit n Smile Silver), and Crax God (holographic crystal, every canonical indexed figure). A rare figure has a curated documented production run of 150 or fewer; Silver Sit n Smile is explicitly included. Production-run evidence is stored with catalog entries rather than inferred from live titles or blind-box pull odds. Unknown runs do not qualify automatically.

Quantity counts toward the Head/Collector thresholds, while set completion requires distinct variants. Aliases resolve to the canonical figure; signed/unsigned or different-condition copies do not create new variants. Named sets with explicit gallery contents count those members. Unidentified sealed boxes/cases, plush and research-queue entries do not imply identified figure ownership. The rank guide lists missing variants and the current catalog scope. Badges reuse the page's face outline without lettering; crystal motion respects reduced-motion settings.

The public Community sales UI uses neutral reviewer wording and the button **Submit for review**. Regular accounts see only their own reports/statuses; the review desk and moderation controls remain conditional on the backend reviewer check. Reviewer authorization remains bound to the existing designated account UUID.

### Starter marketplace history

`data/marketplace-sales.json` stores separately curated public sold listings, leaving the eBay feed and validator unchanged. The initial two Mercari items were checked in their public pages on 2026-12-12: World Cup regular at $97.14 and Killa regular at $240, with photos matched to the variants. Only displayed item prices are recorded; separate buyer fees are excluded. Mercari's visible Posted dates are listing dates and are not used as sale dates.

Unknown sale dates remain null in the source file. First-found dates are shown explicitly as **Found … · sale date unknown**. These starter records stay below dated records in figure/global history even when the date/price sort changes. They never enter dated charts or 90-day medians, and dated evidence takes precedence for last-sale references. Setting a supported actual `soldAt` and `dateBasis: "sold"` moves the record into chronological history and charts. An approved community report providing a sale date for the same listing replaces its discovery-only record in the browser without double-counting. No new unattended marketplace collector or Python-host process has been enabled by this change.

### Hosted collector and private candidates

The Python host runs the standard-library worker in `scanner/` with persistent SQLite history and six-hour due checks. The validated Poshmark monitor currently watches one known public listing; this is not full Poshmark discovery. Mercari HTTP requests from the host receive 403. A standard Playwright Chromium compatibility probe is included to test a fully hosted browser route. Marketplace access blocks, failed checks and technical status are kept out of the public website; collector candidates are fetched only for the designated reviewer's desk. They require variant, price and sale-date review before submission/approval and do not change prices automatically. The public backend stores public listing observations only, never account sessions or collection data.

A browser-based Mercari fallback was also added to the existing six-hour device task. It remains dependent on Mac/Codex availability and does not substitute for fully hosted scanning. Existing eBay tracking stays independent. Further verified Mercari captures brought the separate marketplace starter feed to 12 records; discovery-only entries retain unknown sale dates and remain below dated history.

### Research replay protection

Repeated eBay Research checks are observations rather than new transactions. The importer uses a canonical eBay item URL when the visible capture supplies `listingUrl`; tracking parameters and title edits do not change that identity. Without an item ID, a previously recorded normalized title and last-sold day blocks another sale row when rolling-window quantity or average changes. Ambiguous changes are reported as `heldForReview`, rather than published as extra transactions. A single known item may gain a confirmed Research price in place without gaining a second record. Distinct known item IDs remain separate even when their titles, days and prices match.

A zero-change replay leaves the feed and archive unchanged, including their timestamps. The December 12 audit replayed 540 saved rows across seven query captures against the 503-record feed: zero additions, zero upgrades and an unchanged feed. Five additional regression cases cover unchanged future checks, changed rolling windows, tracked URL/title changes, distinct item identities and item/Research overlap. No market sale data was added during this audit.

The fresh 90-day `crax` audit captured all three available pages (129 rows). After excluding seven unrelated products, all 122 figure rows matched existing evidence; dry-run added zero sales and upgraded zero prices. The fresh capture was not imported, and the public sale files were unchanged.

### Standalone Mac scanner (no AI usage)

`desktop/` contains the native CraxScanner menu-bar app and its deterministic Python/browser worker. It is installed on the owner's Mac, starts at sign-in, and runs at 00:15, 06:15, 12:15 and 18:15 New York time. Its schedule can be edited in the app. The old Codex-based Crax refresh automation is deleted at the owner's request. The app invokes no model or Codex agent and does not require Codex to be open.

The dedicated ordinary browser successfully read public Mercari and Depop item pages on this Mac. New marketplace observations sync over pinned SFTP to the existing reviewer desk. The app uses its own normal Safari window with the existing Safari sign-in, after one-time macOS automation permission. Its Research captures use the existing duplicate-safe importer; completed active-offer scans refresh the cheapest-listing links separately. The public website reads a validated laptop export while preserving static history and approved community reports. App/browser state, logs and Keychain credentials are never public. Blocked reads preserve previous observations and remain off the site. No public sales were added merely to test installation. See [desktop/README.md](desktop/README.md) for controls, setup limits and data paths.

## Collector tools

`collector.js` contains the collection calculations and `collector-ui.js` adds the Collector tools workspace. Wishlist targets/deal matches, missing-figure silhouettes, a four-figure comparison, lots/trades with cash, observed portfolio history, quantity-aware personal sales, explicit public locker snapshots, PNG cards, release-source archive and catalog corrections are included. Private Details on locker cards stores a COA, acquisition date, packaging, condition notes, trade flag and resized photo for that box/figure/condition/signature group. Signed sales still count normally; no signature premium is added.

Apply `supabase/collector-tools.sql` after the existing account/community schemas. Private extras use owner-only RLS and revision-checked saves to reject stale cross-device writes. The rollback check in `supabase/collector-isolation-check.sql` verifies account isolation, exact public-field projection, unpublishing, stale-save rejection and admin-only corrections. It creates no lasting fixtures.

Public lockers are opt-in snapshots of selected boxes. Costs and owner photos need separate explicit switches. COA numbers, private notes, acquisition dates, email, account IDs and personal sales are never projected. Target prices are excluded from shared wishlists. Publish again to update a snapshot; Unpublish immediately revokes its public endpoint. Downloadable share cards always omit paid costs and include estimated values only when selected. Public sharing requires an account; guests can preview and export cards locally.

In-site wishlist alerts evaluate current Buy It Now prices with known shipping, while the page is open. They do not send emails or background push notifications. Timeline snapshots begin at first use and update on visits/data changes, not retroactively; net holding changes are separated from changes in market/reference estimates. Catalog release dates and run sizes remain unknown when undocumented. Corrections are private to the submitter and existing authorized reviewer; review does not silently modify the catalog or price guide.

Private personal sales use `supabase/personal-sales.sql`. A stable request ID makes retries idempotent; one transaction records proceeds/fees/shipping and removes only the selected quantity from the selected box/condition/signature group. The stored weighted acquisition cost is captured at sale time, so later collection edits do not rewrite realized profit. The rollback suite in `supabase/personal-sales-check.sql` checks partial and final quantity sales, signature-group isolation, rejection of overselling, retry safety and unchanged public reports.

### Search indexing

The Pages build generates a linked `/catalog/`, individual static
`/figures/<id>/` guides, canonical URLs, descriptive search/social metadata,
Product/Breadcrumb structured data and `/sitemap.xml`. Static historical tables
apply current public research reviews at deployment. If that feed is unavailable,
tables are omitted rather than publishing stale review decisions. Live collection
accounts, purchase costs, usernames and private portfolios are never exported.

Google Search Console setup: add the URL-prefix property
`https://dr4lera.github.io/CraxCharting/`, verify with Google's HTML file or meta
verification token, and submit `sitemap.xml`. Verification requires the owner's
Google account; technical SEO does not guarantee indexing or ranking. On this
project Pages URL, the generated `/CraxCharting/robots.txt` is informational:
crawlers consult the hostname-root `/robots.txt`, which is currently absent
(and therefore does not block crawling).
