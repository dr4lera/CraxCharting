# CraxScanner for this Mac

A native menu-bar app launches a standalone Python/Playwright worker. It has **no AI client, model API key, Codex command, or agent invocation**. The bundled Node executable is used only to run the existing deterministic eBay Research validator/importer. The app can keep scanning when Codex is closed.

Installed location: `~/Applications/CraxScanner.app`.
Sign-in job: `~/Library/LaunchAgents/net.rockstvr.CraxScanner.plist`.
Private app data: `~/Library/Application Support/CraxScanner/`.

Default daily scan times are **00:15, 06:15, 12:15 and 18:15 America/New_York**. Change them with the app's Schedule button. On sign-in or waking after missed checks, the worker coalesces missed times into one run. No app can scan while the laptop is powered off; browser scans need an unlocked interactive desktop. The app opens its dedicated browser briefly, and stops at access challenges.

The app now uses normal Safari Apple Events for its own public-page scanner window. macOS requires one-time permission for CraxScanner to control Safari. It reads page text and source; it never injects JavaScript or changes Safari's JavaScript security settings. Existing Safari sign-in is reused without copying cookies or exporting session data. The helper restricts reads to public marketplace/product/search and Product Research paths in the app's own window. It refuses checkout, messages, account pages and other domains. If the user adds tabs to that window, cleanup leaves it open instead of closing their work. Chromium remains an optional independent test backend; it can still be blocked on search pages even when product pages are readable.

Mercari/Depop discoveries become review candidates in the existing designated reviewer's desk. They cannot change market prices before approval. eBay Research captures run through the hardened importer: new exact known sales can update the site, aggregates remain aggregates, unknown variants remain excluded/review-labeled, and changed rolling-window counts cannot duplicate old sales. Laptop exports are validated/deduplicated again by the website. Private collection prices are never read.

Uploads use the existing bot host over SFTP with a pinned server fingerprint. The existing password is stored in login Keychain; no credential is bundled or committed. The server exposes only the uploaded public sale/candidate file, never app logs, browser profile, credentials or collection data. Local scan failures preserve previous successful observations. A 404/410 item is not interpreted as a sold item.

The app's JSON state and captures are persistent and survive sign-in/restart. Scan now runs manually even if the automatic schedule is paused. Pause/resume affects the schedule; Quit stops the app until reopened or next sign-in. To disable login startup, boot out the user LaunchAgent and move its plist aside. Keep app state if reinstalling. No system power settings are changed.

Build source: `core.py`, `service.py`, `CraxScanner.swift`, `build.py`, `defaults.json`. Python environment: bundled portable CPython 3.13.11, Playwright 1.66.0, Paramiko 5.1.0. Browser: official Playwright Chromium. This build bundles its own runtime for this Apple Silicon Mac. It does not depend on Codex, the system Python, or Xcode to run.

Safari requests now run in the persistent native app process through a private local file bridge. Python never launches separate Safari permission helpers during scheduled scans. macOS stores approval for the app; a real app restart and a second page read were verified without another prompt. Do not rebuild or replace the native executable for routine Python worker updates. An OS permission reset or a materially changed signed app may require approval again.

Sold Research recognizes eBay’s explicit empty-result message. A failed search no longer discards other fully paginated captures. Status records completed queries, new records and skipped duplicates. Date ranges end at the observation time, including today’s sales. The private `scan-ebay.flag` requests sold-history recovery without rerunning other providers.
