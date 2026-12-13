# Hosted public-page scanner

The Python deployment runs `main.py` (or `bot.py`) with no mandatory external dependencies. It serves only `/health`, `/status.json` and `/candidates.json` on the panel's assigned port. No filesystem browsing, private holdings, credentials, or write endpoints are exposed. SQLite/WAL state persists in `state/`; preserve this directory on upgrades and backups.

The worker checks due sources every six hours, paces requests, checks robots rules, restricts hosts/redirects, stops on access blocks and preserves existing observations. It records stable URL identities, first-seen and first-sold-seen timestamps, price/status changes and scan outcomes. It never interprets seller-title “sold out” text or posting timestamps as proof of a transaction or sale date. Newly discovered sales are review candidates, never automatic verified prices.

Deployment: https://fwdww91qqb.apps.bot-hosting.cloud . As of 2026-12-12, Poshmark's configured known listing has completed a successful hosted check. This is one watched listing, not comprehensive marketplace coverage. Mercari direct HTTP is blocked with 403; other unvalidated sources remain disabled. A separate ordinary Chromium probe is being tested; no proxies, stealth, session-cookie export or CAPTCHA bypass is used. The existing device-based eBay task remains independent.

The website fetches candidates only for its designated reviewer and never displays backend failed-scan/status panels. Normal users cannot access the review desk. Public-source candidates themselves contain public listing information; the backend has no private user data. Actual approval remains enforced by Supabase, not the public collector.

Run tests with `PYTHONDONTWRITEBYTECODE=1 python3 scanner/test_scanner.py`. Run a single permitted scan with `python3 scanner/bot.py --once`. Internal status/errors stay in backend logs/status, not public price pages. Optional Playwright is for the hosted compatibility probe only and is not a dependency of the working HTTP collector.
