# Laptop browser collection

**Superseded for routine scans:** the owner requested zero AI usage. The Codex automation is now deleted; the standalone app described in [desktop/README.md](../desktop/README.md) runs scheduled Python/browser checks and starts at sign-in. The CUA workflow below is retained only as manual reference.

The former **Refresh CraxCharting marketplace sales** Codex automation ran every six hours. Its browser route uses normal Safari through CUA on this Mac; keep the Mac awake, online, and Codex running. This is a device fallback, not a standalone server daemon. No cookie/session export, private browser API extraction, proxy rotation, stealth modification, or challenge solving is needed.

## Source routing

- Mercari: use the visible search UI for `crax` and `craxtoys`, with Sold selected, then open each relevant item's own page. Safari access and an own-page `$240.00` / `Item sold` record were verified on December 12, 2026.
- Depop: use the visible search UI for `crax` and `craxtoys`, discover relevant figures, and revisit the six initial product URLs in `sources.json`. Safari access was verified. The first TRAX listing currently shows `$200.00`, `Buy now`, and `Add to bag`: it is active, despite the seller's separate “142 sold” total.
- eBay: retain the signed-in Product Research and active-offer workflow already in the automation. Use the Research importer with its duplicate guards.
- Grailed and Poshmark: their working hosted routes remain primary. If a hosted check later becomes blocked, use a normal browser fallback only after confirming its public listing UI is readable. New hosted candidates still require the designated reviewer's approval.
- Whatnot: remains unvalidated. Only enable a sale source after reading an item's own completed-sale status and a reliable sold amount. A public auction, live show, or asking price is not a completed sale.

## Browser run procedure

1. Check that no manual takeover is pending. Read `work/crax-browser-listings.json` and the existing marketplace feed before browsing. Check blocked-source browser routes before the longer eBay work so those updates are not starved.
2. Open temporary tabs, preserving the user's existing work. Use only public marketplace search/results and listing pages. Search `crax` and `craxtoys`, follow every available result page/load-more control, and save relevant listing URLs to the local ledger. Never report full coverage after a partial capture.
3. Revisit previously discovered active or unknown listings even when they disappear from search; this is how an active-to-sold transition is detected. Retain prior sold observations indefinitely. A missing page or failed read is unknown, not sold or removed.
4. Record per-source attempt and success separately. Keep each listing's platform identity, canonical URL, first-seen date, last confirmed observation, status, price, currency, and public evidence. Strip tracking parameters. Keep the first-seen date unchanged. Ambiguous identities remain held rather than becoming a second sale.
5. Only an item's own explicit Sold/Item sold UI establishes completion. Seller sales totals, title text saying sold out, crossed-out prices, recommendation cards, and disappearing active listings do not. Buy now/Add to cart/Add to bag establishes an active ask. Never substitute an active ask for an accepted sale price.
6. For confirmed, exactly matched new sales, follow `marketplace.js` and the existing owner-directed browser capture rules in the automation. Unknown sale dates remain null; first-found records stay at the bottom of history and outside dated charts and 90-day medians. Pending community submissions and hosted candidates retain their existing reviewer requirement.
7. Deduplicate against the saved platform identity and all existing feed URLs before adding anything. A repeated page, new query, new scan time, title edit, changed count, or changed average must not create a new transaction. Preserve variant decisions, signed-price rules, existing history, photos, and private portfolios.
8. Transfer captured JSON through documented CUA APIs. For large captures, use TextEdit's `paste(..., {format:'text'})`, rather than typing tens of thousands of characters, then save under `work/` and verify the resulting JSON. Never save account UI or credentials.
9. If data actually changes, run the relevant tests, inspect the diff, commit/push and verify Pages deployment. With no additions/upgrades or availability changes, preserve the public files and their timestamps. Failed scans stay in local/backend diagnostics, not the website.
10. Stop that source at a CAPTCHA, login requirement, rate limit, or access challenge. Continue independent readable sources. Notify the owner only for a meaningful result or required action; do not repeatedly announce an unchanged block.

The local ledger records public listing observations only. Collection costs and account/session data are never inputs to market prices. Device availability limits this fallback; it cannot guarantee every sale is captured while the laptop is asleep or offline.
