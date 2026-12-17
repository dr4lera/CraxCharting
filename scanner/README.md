# Hosted public-page scanner

The Python deployment runs `main.py` (or `bot.py`) with Pillow installed from `requirements.txt` for locker previews. It serves `/health`, `/status.json`, `/candidates.json` and the public locker preview routes on the panel's assigned port. No filesystem browsing, private holdings, credentials, or write endpoints are exposed. SQLite/WAL state persists in `state/`; preserve this directory on upgrades and backups.

The worker checks due sources every six hours, paces requests, checks robots rules, restricts hosts/redirects, stops on access blocks and preserves existing observations. It records stable URL identities, first-seen and first-sold-seen timestamps, price/status changes and scan outcomes. It never interprets seller-title “sold out” text or posting timestamps as proof of a transaction or sale date. Newly discovered sales are review candidates, never automatic verified prices.

Deployment: https://fwdww91qqb.apps.bot-hosting.cloud . As of 2026-12-12, Poshmark's configured known listing has completed a successful hosted check. This is one watched listing, not comprehensive marketplace coverage. Mercari direct HTTP is blocked with 403. Grailed and the Depop watchlist are described below; Whatnot remains disabled. An owner-provided CoreProxy connection is configured privately on the host, and its US exit was confirmed. Ordinary Chromium still receives a Mercari 403 challenge with this US proxy. Poshmark uses the working direct route. The optional browser probe uses no stealth, session-cookie export or CAPTCHA bypass. The existing device-based eBay task remains independent.

The website fetches candidates only for its designated reviewer and never displays backend failed-scan/status panels. Normal users cannot access the review desk. Public-source candidates themselves contain public listing information; the backend has no private user data. Actual approval remains enforced by Supabase, not the public collector.

Published locker previews use `GET /locker/<uuid>` and `GET /locker/<uuid>/sheet.jpg` on the same worker. Old unversioned, `v=1` and `v=2` links redirect to the current `v=4` share page. The preview reads only the anonymous `get_public_locker` snapshot and embeds one image of every shared figure card, then opens the existing `https://craxcharting.com/?locker=<uuid>` page in a browser. The JPEG uses the small catalog cutouts in `locker_thumbs/`; regenerate them with `python scripts/build_locker_thumbs.py` when catalog art changes. Its rank badge uses `rank_face.png`, rasterized from the site's `assets/crax-rank-face.svg`, and the same rank finishes as the browser collection image. Text uses the site's Lilita One and DM Sans fonts, bundled in `fonts/` with their OFL licenses. A `/photo/<index>` URL returns bytes only when that photo is present in the owner's public snapshot. The worker needs Pillow from `requirements.txt` installed at startup. The custom domain is `share.craxcharting.com`, with a DNS-only CNAME to the Bot-Hosting ingress.

Run tests with `PYTHONDONTWRITEBYTECODE=1 python3 scanner/test_scanner.py`. Run a single permitted scan with `python3 scanner/bot.py --once`. Internal status/errors stay in backend logs/status, not public price pages. Optional Playwright is for the hosted compatibility probe only and is not a dependency of the working HTTP collector.

Optional proxy configuration: set `CRAX_PROXY_URL` or create a private `scanner/.proxy.json` containing a `url` field. Use an HTTP(S) proxy URL and URL-encode credentials. This file is ignored by Git; restrict its permissions to the deployment owner. Never put credentials in source configuration or public feeds. A proxy does not guarantee marketplace access or complete sales coverage.

## Grailed and Depop

Grailed uses the website's intentionally public search-only configuration from its public HTML, then the public listing and sold-listing search indexes. No Grailed account, private session token, paid API subscription, or browser challenge is involved. Public keys are discovered at runtime rather than committed. Exact word matching disables typo/prefix expansion; results such as “Craxy” shorts, clothing, vintage tins and unrelated objects are excluded. Pagination is read up to the explicit coverage limit, with incomplete/error responses recorded internally rather than reported as an empty successful scan. Sold price and sold date must come from explicit transaction fields; the asking price or posting date is never substituted. Shipping is removed from shipping-inclusive sold prices only when its amount is known. All candidates still require the designated reviewer's approval.

Depop has six observed figure links saved as a scheduled watchlist. Product-page and robots requests currently receive 403s from both the direct host and the supplied US proxy; ordinary Chromium also receives 403. This is **not working automated Depop coverage**. Its disallowed search paths are not used by the collector. The saved watchlist retries on the normal six-hour interval, and user-submitted Depop sales can still use the existing review workflow. No blocked request becomes a sale or a public-site error panel.

Previously observed HTTP-source listings remain watched when they disappear from search results, so an active-to-sold transition can be detected. A per-scan item limit rotates the oldest checks first. State survives process restarts. Preserve `state/` when upgrading. Run all Python checks with `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s scanner -p 'test_*.py'`.

Public-search transport reference: [Algolia search API](https://www.algolia.com/doc/rest-api/search/search) and [search-only key guidance](https://www.algolia.com/doc/guides/security/api-keys). The adapter uses only the key labeled `publicSearchKey` in Grailed’s unauthenticated public page configuration.

### eBay production activation

`/ebay/account-deletion` answers the SHA-256 challenge using the exact HTTPS
endpoint and private verification token in `.ebay.json`. POST notifications enter
a private SQLite inbox with content deduplication and bounded request size. The
inbox is never exposed by HTTP. The server must be restarted after deployment.

Add `client_id` and `client_secret` to `.ebay.json` after the production keyset is
active. `ebay_oauth.py` requests application tokens with the client-credentials
grant and renews them before expiration. Secrets and tokens are never public
feed fields. Notification signatures are checked against eBay public keys with
an hour-long cache, following eBay's SHA-1 notification signing protocol. The
host needs the OpenSSL executable. Pending messages retry after OAuth/network
failures. Invalid signatures cannot cause deletion.

Current exports deliberately contain no seller/account identifiers. Verified
account-deletion payloads are securely removed, leaving only a hashed receipt;
no CraxCharting user collection is linked to an eBay account. If account-linked
storage is introduced, extend deletion processing before enabling that storage.
This endpoint does not grant sold-history API access; that remains separate
from Browse API application-token access. Account-scoped APIs also require a
separate user-consent authorization-code grant.

### Continuous Browse API refresh

The backend refreshes all seven Crax searches every 10 minutes with production
OAuth. Complete paginated snapshots are matched with the same conservative
catalog matcher and listing overrides used by the desktop importer. The public
`laptop-feed.json` overlays the newer API offers without altering any sold
records. Partial scans retain the previous complete snapshot. Listing removal,
quantity changes, and asking prices never produce a verified sale.

The standalone Mac app also checks Product Research hourly while enabled and
running, alongside the existing six-hour multi-marketplace schedule. The Mac
must be awake and signed in to eBay for that sold-data path. There is no AI usage.

Research records requiring a figure match now appear in the existing private
review desk. `/ebay/review` checks the caller's current Supabase reviewer role
on every request, stores only figure/condition decisions, and overlays those
decisions by stable sale ID. It cannot edit the source price or turn aggregates
into individual sales. Rejected records are excluded. Normal accounts cannot
write review decisions, and private collection purchase costs remain separate.
